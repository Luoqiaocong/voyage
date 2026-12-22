"""管理端密钥与 AI 供应商管理业务层。

注意：本模块同样不加 `from __future__ import annotations`，避免影响 FastAPI 依赖解析。
"""
import json
import re
import secrets
import time
from typing import Annotated, Any

import httpx
from fastapi import Depends
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import config
from app.core.ai.agent import AgentFactory
from app.core.business import BusinessCode
from app.core.business.exception import BaseBusinessException
from app.modules.user.constants import ROLE_SUPER_ADMIN
from app.shared import audit
from app.shared.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.shared.db import get_db
from app.shared.db.models import LlmProvider, SystemSetting, User, utc_now
from app.shared.runtime_config import (
    DEFAULT_AI_PAUSED_MESSAGE,
    INTEGRATION_SPEC_MAP,
    SETTING_AI_PAUSED,
    SETTING_AI_PAUSED_MESSAGE,
    describe_integration_fields,
    ensure_builtin_providers,
    get_ai_public_status,
    parse_json_dict,
    reload_runtime_config,
)
from app.shared.utils import TransactionMixin, to_local_display

from .schemas import (
    AiStatusUpdateRequest,
    IntegrationSettingsUpdateRequest,
    LlmProviderCreateRequest,
    LlmProviderUpdateRequest,
)

VALID_PROTOCOLS = frozenset({"opencode", "deepseek", "openai_compatible"})
_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def _normalize_slug(raw: str | None, name: str) -> str:
    base = (raw or "").strip().lower() or name.strip().lower()
    slug = _SLUG_RE.sub("-", base).strip("-_")
    if not slug:
        slug = f"provider-{secrets.token_hex(3)}"
    return slug[:60]


def _validate_json_dict_text(raw: str | None, field_label: str) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise BaseBusinessException(
            BusinessCode.PARAM_INVALID,
            msg=f"{field_label} 必须是合法 JSON 对象：{exc.msg}",
        ) from exc
    if not isinstance(parsed, dict):
        raise BaseBusinessException(
            BusinessCode.PARAM_INVALID,
            msg=f"{field_label} 必须是 JSON 对象（形如 {{\"key\": \"value\"}}）",
        )
    return json.dumps(parsed, ensure_ascii=False)


def _validate_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise BaseBusinessException(
            BusinessCode.PARAM_INVALID,
            msg="Base URL 必须以 http:// 或 https:// 开头",
        )
    return cleaned


def _serialize_provider(row: LlmProvider) -> dict[str, Any]:
    plain_key = decrypt_secret(row.api_key_encrypted)
    return {
        "id": row.id,
        "slug": row.slug,
        "name": row.name,
        "protocol": row.protocol,
        "base_url": row.base_url,
        "has_api_key": bool(plain_key),
        "api_key_masked": mask_secret(plain_key),
        "default_model": row.default_model,
        "extra_models": row.extra_models or "",
        "extra_headers_json": row.extra_headers_json or "",
        "extra_body_json": row.extra_body_json or "",
        "has_extra_fields": bool((row.extra_headers_json or "").strip() or (row.extra_body_json or "").strip()),
        "disable_reasoning": bool(row.disable_reasoning),
        "is_enabled": bool(row.is_enabled),
        "is_active": bool(row.is_active),
        "is_builtin": bool(row.is_builtin),
        "note": row.note or "",
        "updated_at": to_local_display(row.updated_at),
    }


class AdminKeyService(TransactionMixin):
    def __init__(self, db: Annotated[AsyncSession, Depends(get_db)]) -> None:
        self.db = db

    async def _sync_runtime(self, *, reload_agent: bool = False) -> None:
        await reload_runtime_config(self.db)
        if reload_agent:
            AgentFactory.reload()

    # ==================== 总览 ====================
    async def overview(self, *, viewer_role: str) -> dict[str, Any]:
        await ensure_builtin_providers(self.db)
        await reload_runtime_config(self.db)
        rows = list(
            (
                await self.db.execute(
                    select(LlmProvider).order_by(
                        LlmProvider.is_active.desc(),
                        LlmProvider.is_builtin.desc(),
                        LlmProvider.id.asc(),
                    )
                )
            ).scalars()
        )
        return {
            "can_write": viewer_role == ROLE_SUPER_ADMIN,
            "ai_status": get_ai_public_status(),
            "providers": [_serialize_provider(r) for r in rows],
            "integrations": describe_integration_fields(),
        }

    # ==================== AI 供应商 CRUD ====================
    async def create_provider(
        self,
        *,
        operator: User,
        req: LlmProviderCreateRequest,
        ip: str | None = None,
    ) -> dict[str, Any]:
        await ensure_builtin_providers(self.db)
        protocol = req.protocol.strip().lower()
        if protocol not in VALID_PROTOCOLS:
            raise BaseBusinessException(
                BusinessCode.PARAM_INVALID,
                msg=f"不支持的协议类型：{protocol}",
            )

        base_url = _validate_base_url(req.base_url)
        extra_headers_json = _validate_json_dict_text(req.extra_headers_json, "额外请求头")
        extra_body_json = _validate_json_dict_text(req.extra_body_json, "额外请求体参数")
        slug = _normalize_slug(req.slug, req.name)

        exists = (
            await self.db.execute(select(LlmProvider.id).where(LlmProvider.slug == slug))
        ).scalar_one_or_none()
        if exists is not None:
            slug = f"{slug[:52]}-{secrets.token_hex(3)}"

        should_activate = bool(req.activate and req.is_enabled and req.api_key.strip())

        async with self.transaction_scope():
            if should_activate:
                await self.db.execute(update(LlmProvider).values(is_active=False))
            row = LlmProvider(
                slug=slug,
                name=req.name.strip(),
                protocol=protocol,
                base_url=base_url,
                api_key_encrypted=encrypt_secret(req.api_key),
                default_model=req.default_model.strip(),
                extra_models=(req.extra_models or "").strip() or None,
                extra_headers_json=extra_headers_json,
                extra_body_json=extra_body_json,
                disable_reasoning=bool(req.disable_reasoning),
                is_enabled=bool(req.is_enabled),
                is_active=should_activate,
                is_builtin=False,
                note=(req.note or "").strip() or None,
            )
            self.db.add(row)
            await self.db.flush()

            await audit.record(
                self.db,
                operator_id=operator.id,
                operator_email=operator.email,
                action="llm.provider.create",
                target_type="llm_provider",
                target_id=row.id,
                detail={
                    "slug": row.slug,
                    "name": row.name,
                    "protocol": row.protocol,
                    "model": row.default_model,
                    "activated": should_activate,
                },
                ip=ip,
            )

        await self._sync_runtime(reload_agent=should_activate)
        return _serialize_provider(row)

    async def update_provider(
        self,
        *,
        operator: User,
        provider_id: int,
        req: LlmProviderUpdateRequest,
        ip: str | None = None,
    ) -> dict[str, Any]:
        row = (
            await self.db.execute(select(LlmProvider).where(LlmProvider.id == provider_id))
        ).scalar_one_or_none()
        if row is None:
            raise BaseBusinessException(BusinessCode.NOT_FOUND, msg="AI 供应商不存在")

        changed_fields: list[str] = []
        was_active = bool(row.is_active)

        async with self.transaction_scope():
            if req.name is not None:
                row.name = req.name.strip()
                changed_fields.append("name")
            if req.protocol is not None:
                protocol = req.protocol.strip().lower()
                if protocol not in VALID_PROTOCOLS:
                    raise BaseBusinessException(
                        BusinessCode.PARAM_INVALID,
                        msg=f"不支持的协议类型：{protocol}",
                    )
                row.protocol = protocol
                changed_fields.append("protocol")
            if req.base_url is not None:
                row.base_url = _validate_base_url(req.base_url)
                changed_fields.append("base_url")
            if req.clear_api_key:
                row.api_key_encrypted = ""
                row.is_active = False
                changed_fields.append("api_key(cleared)")
            elif req.api_key is not None and req.api_key.strip():
                row.api_key_encrypted = encrypt_secret(req.api_key)
                changed_fields.append("api_key(updated)")
            if req.default_model is not None:
                row.default_model = req.default_model.strip()
                changed_fields.append("default_model")
            if req.extra_models is not None:
                row.extra_models = req.extra_models.strip() or None
                changed_fields.append("extra_models")
            if req.extra_headers_json is not None:
                row.extra_headers_json = _validate_json_dict_text(req.extra_headers_json, "额外请求头")
                changed_fields.append("extra_headers")
            if req.extra_body_json is not None:
                row.extra_body_json = _validate_json_dict_text(req.extra_body_json, "额外请求体参数")
                changed_fields.append("extra_body")
            if req.disable_reasoning is not None:
                row.disable_reasoning = bool(req.disable_reasoning)
                changed_fields.append("disable_reasoning")
            if req.is_enabled is not None:
                row.is_enabled = bool(req.is_enabled)
                if not row.is_enabled:
                    row.is_active = False
                changed_fields.append("is_enabled")
            if req.note is not None:
                row.note = req.note.strip() or None
                changed_fields.append("note")
            row.updated_at = utc_now()

            await audit.record(
                self.db,
                operator_id=operator.id,
                operator_email=operator.email,
                action="llm.provider.update",
                target_type="llm_provider",
                target_id=row.id,
                detail={"slug": row.slug, "fields": changed_fields},
                ip=ip,
            )

        await self._sync_runtime(reload_agent=was_active or bool(row.is_active))
        return _serialize_provider(row)

    async def activate_provider(
        self,
        *,
        operator: User,
        provider_id: int,
        ip: str | None = None,
    ) -> dict[str, Any]:
        row = (
            await self.db.execute(select(LlmProvider).where(LlmProvider.id == provider_id))
        ).scalar_one_or_none()
        if row is None:
            raise BaseBusinessException(BusinessCode.NOT_FOUND, msg="AI 供应商不存在")
        if not row.is_enabled:
            raise BaseBusinessException(
                BusinessCode.PARAM_INVALID,
                msg="该供应商已禁用，请先启用后再设为当前使用",
            )
        plain_key = decrypt_secret(row.api_key_encrypted)
        if not plain_key or not (row.base_url or "").strip() or not (row.default_model or "").strip():
            raise BaseBusinessException(
                BusinessCode.PARAM_INVALID,
                msg="请先为该供应商补齐 Base URL、API Key 与默认模型",
            )

        async with self.transaction_scope():
            await self.db.execute(update(LlmProvider).values(is_active=False))
            row.is_active = True
            row.updated_at = utc_now()
            await audit.record(
                self.db,
                operator_id=operator.id,
                operator_email=operator.email,
                action="llm.provider.activate",
                target_type="llm_provider",
                target_id=row.id,
                detail={"slug": row.slug, "name": row.name, "model": row.default_model},
                ip=ip,
            )

        await self._sync_runtime(reload_agent=True)
        return _serialize_provider(row)

    async def delete_provider(
        self,
        *,
        operator: User,
        provider_id: int,
        ip: str | None = None,
    ) -> dict[str, Any]:
        row = (
            await self.db.execute(select(LlmProvider).where(LlmProvider.id == provider_id))
        ).scalar_one_or_none()
        if row is None:
            raise BaseBusinessException(BusinessCode.NOT_FOUND, msg="AI 供应商不存在")
        if row.is_builtin:
            raise BaseBusinessException(
                BusinessCode.PARAM_INVALID,
                msg="内置 DeepSeek / OpenCode 预设不可删除，可直接清空密钥或禁用",
            )

        was_active = bool(row.is_active)
        slug = row.slug
        name = row.name
        async with self.transaction_scope():
            await self.db.delete(row)
            await audit.record(
                self.db,
                operator_id=operator.id,
                operator_email=operator.email,
                action="llm.provider.delete",
                target_type="llm_provider",
                target_id=provider_id,
                detail={"slug": slug, "name": name},
                ip=ip,
            )

        await self._sync_runtime(reload_agent=was_active)
        return {"id": provider_id, "deleted": True}

    async def test_provider(self, *, provider_id: int) -> dict[str, Any]:
        """向目标供应商发起极轻量 chat/completions 探针，验证 Key 与模型是否连通。"""
        row = (
            await self.db.execute(select(LlmProvider).where(LlmProvider.id == provider_id))
        ).scalar_one_or_none()
        if row is None:
            raise BaseBusinessException(BusinessCode.NOT_FOUND, msg="AI 供应商不存在")

        api_key = decrypt_secret(row.api_key_encrypted)
        if not api_key:
            return {"ok": False, "latency_ms": 0, "model": row.default_model, "error": "尚未填写 API Key"}

        url = f"{row.base_url.rstrip('/')}/chat/completions"
        headers: dict[str, str] = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": config.CLIENT_USER_AGENT,
        }
        if row.protocol == "opencode":
            headers["x-opencode-session"] = f"voyage-probe-{secrets.token_hex(4)}"
        for k, v in parse_json_dict(row.extra_headers_json).items():
            if str(k).strip():
                headers[str(k).strip()] = str(v)

        payload: dict[str, Any] = {
            "model": row.default_model,
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 8,
            "temperature": 0,
        }
        for k, v in parse_json_dict(row.extra_body_json).items():
            payload[k] = v
        if row.disable_reasoning:
            payload.setdefault("reasoning_effort", "none")

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            if resp.status_code >= 400:
                snippet = resp.text.strip()[:220]
                return {
                    "ok": False,
                    "latency_ms": latency_ms,
                    "model": row.default_model,
                    "error": f"HTTP {resp.status_code}: {snippet or '请求被拒绝'}",
                }
            data = resp.json()
            choices = data.get("choices") or []
            msg = (choices[0].get("message") or {}) if choices else {}
            reply = str(msg.get("content") or msg.get("reasoning_content") or "OK").strip()[:60]
            return {
                "ok": True,
                "latency_ms": latency_ms,
                "model": data.get("model") or row.default_model,
                "reply_preview": reply,
                "error": "",
            }
        except Exception as exc:  # noqa: BLE001
            latency_ms = int((time.perf_counter() - t0) * 1000)
            return {
                "ok": False,
                "latency_ms": latency_ms,
                "model": row.default_model,
                "error": f"{type(exc).__name__}: {str(exc)[:180]}",
            }

    # ==================== AI 服务暂停开关（没 Token 公告模式） ====================
    async def update_ai_status(
        self,
        *,
        operator: User,
        req: AiStatusUpdateRequest,
        ip: str | None = None,
    ) -> dict[str, Any]:
        async with self.transaction_scope():
            if req.paused is not None:
                await self._upsert_setting(
                    key=SETTING_AI_PAUSED,
                    value="true" if req.paused else "false",
                    is_secret=False,
                    category="ai",
                )
            if req.message is not None:
                msg = req.message.strip() or DEFAULT_AI_PAUSED_MESSAGE
                await self._upsert_setting(
                    key=SETTING_AI_PAUSED_MESSAGE,
                    value=msg,
                    is_secret=False,
                    category="ai",
                )
            await audit.record(
                self.db,
                operator_id=operator.id,
                operator_email=operator.email,
                action="system.ai_status.update",
                target_type="system_setting",
                target_id="ai_status",
                detail={"paused": req.paused, "message_updated": req.message is not None},
                ip=ip,
            )

        await self._sync_runtime(reload_agent=False)
        return get_ai_public_status()

    # ==================== 第三方集成密钥全量托管 ====================
    async def update_integrations(
        self,
        *,
        operator: User,
        req: IntegrationSettingsUpdateRequest,
        ip: str | None = None,
    ) -> list[dict[str, Any]]:
        updated_keys: list[str] = []
        cleared_keys: list[str] = []

        # 白名单校验
        for k in list(req.values.keys()) + list(req.clear_keys):
            if k not in INTEGRATION_SPEC_MAP:
                raise BaseBusinessException(
                    BusinessCode.PARAM_INVALID,
                    msg=f"未知的配置项：{k}",
                )

        async with self.transaction_scope():
            for key in req.clear_keys:
                row = (
                    await self.db.execute(select(SystemSetting).where(SystemSetting.key == key))
                ).scalar_one_or_none()
                if row is not None:
                    await self.db.delete(row)
                    cleared_keys.append(key)

            for key, raw_val in req.values.items():
                if key in req.clear_keys:
                    continue
                spec = INTEGRATION_SPEC_MAP[key]
                cleaned = (raw_val or "").strip()
                # 敏感项留空视为「保留原密文」，避免编辑其他字段时意外清空密钥
                if spec.is_secret and not cleaned:
                    continue
                stored = encrypt_secret(cleaned) if spec.is_secret else cleaned
                await self._upsert_setting(
                    key=key,
                    value=stored,
                    is_secret=spec.is_secret,
                    category=spec.group,
                )
                updated_keys.append(key)

            if updated_keys or cleared_keys:
                await audit.record(
                    self.db,
                    operator_id=operator.id,
                    operator_email=operator.email,
                    action="system.integrations.update",
                    target_type="system_setting",
                    target_id="integrations",
                    detail={"updated_keys": updated_keys, "cleared_keys": cleared_keys},
                    ip=ip,
                )

        await self._sync_runtime(reload_agent=False)
        return describe_integration_fields()

    async def _upsert_setting(
        self,
        *,
        key: str,
        value: str,
        is_secret: bool,
        category: str,
    ) -> None:
        row = (
            await self.db.execute(select(SystemSetting).where(SystemSetting.key == key))
        ).scalar_one_or_none()
        if row is None:
            self.db.add(
                SystemSetting(
                    key=key,
                    value=value,
                    is_secret=is_secret,
                    category=category,
                    updated_at=utc_now(),
                )
            )
        else:
            row.value = value
            row.is_secret = is_secret
            row.category = category
            row.updated_at = utc_now()
        await self.db.flush()
