"""运行时动态配置中心：把数据库里的 AI 供应商池与第三方密钥热缓存到内存。

设计原则
--------
1. 启动时从数据库加载到进程内快照（`load_runtime_config`），首次启动且表为空时
   自动把 `.env` 里的 OpenCode / DeepSeek 设为两张内置预设，实现零停机平滑升级。
2. 未加载 DB 的场景（如轻量单测）自动回退到 `app.config.config`（`.env`），零破坏性。
3. 后台修改供应商、切换主通道、开启「作者没 Token 啦」公告、或修改高德 / OAuth / 邮件
   密钥时，事务提交后立刻调用 `reload_runtime_config(db)` + `AgentFactory.reload()`，
   无需重启容器即刻生效。
4. 第三方集成密钥采用「DB 覆盖优先 → .env 兜底」策略；管理员可随时一键清除 DB 覆盖
   回到 .env 默认值，或在后台全量接管。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import config
from app.shared.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.shared.db.models import LlmProvider, SystemSetting
from app.shared.utils import log

DEFAULT_AI_PAUSED_MESSAGE = (
    "🫠 作者钱包见底、暂时没 Token 啦～等作者搬砖充完值再来陪你规划！"
    "你之前保存的行程、高德路书地图、分享与导出全都照常可用哦 🗺️✨"
)

SETTING_AI_PAUSED = "ai.paused"
SETTING_AI_PAUSED_MESSAGE = "ai.paused_message"


@dataclass(frozen=True)
class IntegrationFieldSpec:
    key: str
    group: str
    label: str
    is_secret: bool
    env_attr: str
    placeholder: str = ""
    hint: str = ""


# 全量第三方集成密钥注册表（白名单控制，防止任意垃圾 key 污染 system_settings）
INTEGRATION_SPECS: tuple[IntegrationFieldSpec, ...] = (
    # 高德地图
    IntegrationFieldSpec(
        key="amap.web_service_key",
        group="amap",
        label="Web 服务 Key",
        is_secret=True,
        env_attr="AMAP_WEB_SERVICE_KEY",
        placeholder="用于后端 POI 坐标与实景图补齐",
        hint="JS API Key 与安全密钥仍由前端镜像与 Nginx 运行时代理注入",
    ),
    # OAuth - LINUX DO
    IntegrationFieldSpec(
        key="oauth.linuxdo.client_id",
        group="oauth_linuxdo",
        label="Client ID",
        is_secret=False,
        env_attr="LINUXDO_CLIENT_ID",
        placeholder="LINUX DO Connect Client ID",
    ),
    IntegrationFieldSpec(
        key="oauth.linuxdo.client_secret",
        group="oauth_linuxdo",
        label="Client Secret",
        is_secret=True,
        env_attr="LINUXDO_CLIENT_SECRET",
        placeholder="LINUX DO Connect Client Secret",
    ),
    IntegrationFieldSpec(
        key="oauth.linuxdo.redirect_uri",
        group="oauth_linuxdo",
        label="回调地址（Redirect URI）",
        is_secret=False,
        env_attr="LINUXDO_REDIRECT_URI",
        placeholder="https://v.hiseven.cn/api/v1/auth/linuxdo/callback",
    ),
    # OAuth - GitHub
    IntegrationFieldSpec(
        key="oauth.github.client_id",
        group="oauth_github",
        label="Client ID",
        is_secret=False,
        env_attr="GITHUB_CLIENT_ID",
        placeholder="GitHub OAuth App Client ID",
    ),
    IntegrationFieldSpec(
        key="oauth.github.client_secret",
        group="oauth_github",
        label="Client Secret",
        is_secret=True,
        env_attr="GITHUB_CLIENT_SECRET",
        placeholder="GitHub OAuth App Client Secret",
    ),
    IntegrationFieldSpec(
        key="oauth.github.redirect_uri",
        group="oauth_github",
        label="回调地址（Redirect URI）",
        is_secret=False,
        env_attr="GITHUB_REDIRECT_URI",
        placeholder="https://v.hiseven.cn/api/v1/auth/github/callback",
    ),
    # OAuth - Google
    IntegrationFieldSpec(
        key="oauth.google.client_id",
        group="oauth_google",
        label="Client ID",
        is_secret=False,
        env_attr="GOOGLE_CLIENT_ID",
        placeholder="Google OAuth Client ID",
    ),
    IntegrationFieldSpec(
        key="oauth.google.client_secret",
        group="oauth_google",
        label="Client Secret",
        is_secret=True,
        env_attr="GOOGLE_CLIENT_SECRET",
        placeholder="Google OAuth Client Secret",
    ),
    IntegrationFieldSpec(
        key="oauth.google.redirect_uri",
        group="oauth_google",
        label="回调地址（Redirect URI）",
        is_secret=False,
        env_attr="GOOGLE_REDIRECT_URI",
        placeholder="https://v.hiseven.cn/api/v1/auth/google/callback",
    ),
    # OAuth 中转 Relay
    IntegrationFieldSpec(
        key="oauth.relay_url",
        group="oauth_relay",
        label="中转服务 URL",
        is_secret=False,
        env_attr="OAUTH_RELAY_URL",
        placeholder="留空则直连三方官网（如 https://relay.example.com）",
    ),
    IntegrationFieldSpec(
        key="oauth.relay_secret",
        group="oauth_relay",
        label="中转鉴权密钥",
        is_secret=True,
        env_attr="OAUTH_RELAY_SECRET",
        placeholder="对应 Worker 的 X-Relay-Secret",
    ),
    # 邮件发送（Resend / SMTP）
    IntegrationFieldSpec(
        key="mail.resend_api_key",
        group="mail",
        label="SMTP / Resend API Key",
        is_secret=True,
        env_attr="RESEND_API_KEY",
        placeholder="re_xxxxxxxx",
    ),
    IntegrationFieldSpec(
        key="mail.smtp_host",
        group="mail",
        label="SMTP 服务器",
        is_secret=False,
        env_attr="SMTP_HOST",
        placeholder="smtp.resend.com",
    ),
    IntegrationFieldSpec(
        key="mail.smtp_port",
        group="mail",
        label="SMTP 端口",
        is_secret=False,
        env_attr="SMTP_PORT",
        placeholder="587",
    ),
    IntegrationFieldSpec(
        key="mail.smtp_user",
        group="mail",
        label="SMTP 用户名",
        is_secret=False,
        env_attr="SMTP_USER",
        placeholder="resend",
    ),
    IntegrationFieldSpec(
        key="mail.from_name",
        group="mail",
        label="发件人名称",
        is_secret=False,
        env_attr="MAIL_FROM_NAME",
        placeholder="Voyage",
    ),
    IntegrationFieldSpec(
        key="mail.from_address",
        group="mail",
        label="发件人邮箱",
        is_secret=False,
        env_attr="MAIL_FROM_ADDRESS",
        placeholder="noreply@v.hiseven.cn",
    ),
)

INTEGRATION_SPEC_MAP: dict[str, IntegrationFieldSpec] = {
    spec.key: spec for spec in INTEGRATION_SPECS
}


@dataclass(frozen=True)
class ActiveLlmConfig:
    id: int | None
    slug: str
    name: str
    protocol: str
    base_url: str
    api_key: str
    default_model: str
    extra_headers: dict[str, str] = field(default_factory=dict)
    extra_body: dict[str, Any] = field(default_factory=dict)
    disable_reasoning: bool = False


def parse_json_dict(raw: str | None) -> dict[str, Any]:
    """把可选 JSON 文本安全解析为 dict；空串或非对象返回空字典。"""
    text = (raw or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


@dataclass
class RuntimeState:
    loaded_from_db: bool = False
    active_llm: ActiveLlmConfig | None = None
    ai_paused: bool = False
    ai_paused_message: str = DEFAULT_AI_PAUSED_MESSAGE
    db_settings: dict[str, str] = field(default_factory=dict)


_state = RuntimeState()


def _env_fallback_llm() -> ActiveLlmConfig:
    channel = config.LLM_CHANNEL.strip().lower()
    if channel == "deepseek":
        return ActiveLlmConfig(
            id=None,
            slug="deepseek",
            name="DeepSeek 官方",
            protocol="deepseek",
            base_url=config.DEEPSEEK_BASE_URL.strip(),
            api_key=config.DEEPSEEK_API_KEY.strip(),
            default_model=config.DEEPSEEK_LLM_MODEL_FLASH.strip(),
            disable_reasoning=config.LLM_DISABLE_REASONING,
        )
    return ActiveLlmConfig(
        id=None,
        slug="opencode",
        name="OpenCode Go",
        protocol="opencode",
        base_url=config.OPENCODE_GO_URL.strip(),
        api_key=config.OPENCODE_API_KEY.strip(),
        default_model=config.OPENCODE_LLM_MODEL.strip(),
        disable_reasoning=config.LLM_DISABLE_REASONING,
    )


def get_active_llm() -> ActiveLlmConfig | None:
    """获取当前生效的 AI 供应商配置；未加载 DB 时回退到 .env。"""
    if not _state.loaded_from_db:
        return _env_fallback_llm()
    return _state.active_llm


def requires_opencode_session() -> bool:
    """仅 opencode 协议自动注入 x-opencode-session 头，其余供应商一律不带。"""
    active = get_active_llm()
    return bool(active and active.protocol.strip().lower() == "opencode")


def get_ai_public_status() -> dict[str, Any]:
    """返回 AI 服务公开状态（供对话页与管理端顶部状态胶囊使用，不含任何密钥）。"""
    msg = (_state.ai_paused_message or "").strip() or DEFAULT_AI_PAUSED_MESSAGE
    active = get_active_llm()
    has_creds = bool(active and active.base_url.strip() and active.api_key.strip() and active.default_model.strip())

    if _state.ai_paused:
        return {
            "available": False,
            "paused": True,
            "reason": "paused",
            "message": msg,
            "default_message": DEFAULT_AI_PAUSED_MESSAGE,
            "active_provider_id": active.id if active else None,
            "active_provider_name": active.name if active else None,
            "active_model": active.default_model if active else None,
        }

    if not has_creds:
        return {
            "available": False,
            "paused": False,
            "reason": "no_provider",
            "message": msg,
            "default_message": DEFAULT_AI_PAUSED_MESSAGE,
            "active_provider_id": active.id if active else None,
            "active_provider_name": active.name if active else None,
            "active_model": active.default_model if active else None,
        }

    return {
        "available": True,
        "paused": False,
        "reason": "ok",
        "message": "",
        "default_message": DEFAULT_AI_PAUSED_MESSAGE,
        "active_provider_id": active.id if active else None,
        "active_provider_name": active.name if active else None,
        "active_model": active.default_model if active else None,
    }


def get_effective_setting(key: str, fallback: Any = "") -> str:
    """读取第三方集成配置：优先使用后台 DB 托管值，未登记时回退到 .env。"""
    if _state.loaded_from_db and key in _state.db_settings:
        return _state.db_settings[key]
    if fallback is None:
        return ""
    return str(fallback).strip()


def get_effective_int_setting(key: str, fallback: int) -> int:
    raw = get_effective_setting(key, str(fallback))
    try:
        return int(raw)
    except (TypeError, ValueError):
        return fallback


def describe_integration_fields() -> list[dict[str, Any]]:
    """按分组返回全部第三方集成字段的脱敏视图（供管理端渲染，绝不暴露敏感明文）。"""
    items: list[dict[str, Any]] = []
    for spec in INTEGRATION_SPECS:
        env_raw = getattr(config, spec.env_attr, "")
        env_val = "" if env_raw is None else str(env_raw).strip()
        in_db = _state.loaded_from_db and spec.key in _state.db_settings
        db_val = _state.db_settings.get(spec.key, "") if in_db else ""

        if in_db:
            effective = db_val
            source = "db" if effective else "cleared"
        elif env_val:
            effective = env_val
            source = "env"
        else:
            effective = ""
            source = "empty"

        items.append(
            {
                "key": spec.key,
                "group": spec.group,
                "label": spec.label,
                "is_secret": spec.is_secret,
                "has_value": bool(effective),
                "source": source,
                "masked_value": mask_secret(effective) if spec.is_secret else "",
                "plain_value": "" if spec.is_secret else effective,
                "placeholder": spec.placeholder,
                "hint": spec.hint,
            }
        )
    return items


async def ensure_builtin_providers(db: AsyncSession) -> bool:
    """当 llm_providers 为空时，自动播种 DeepSeek 与 OpenCode 两张内置预设。

    把当前 .env 里已填的 Key 加密导入，确保旧环境升级后零中断即可继续服务。
    返回是否发生了写入。
    """
    existing = (await db.execute(select(LlmProvider.id).limit(1))).scalar_one_or_none()
    if existing is not None:
        return False

    channel = config.LLM_CHANNEL.strip().lower()
    opencode_has_key = bool(config.OPENCODE_API_KEY.strip() and config.OPENCODE_GO_URL.strip())
    deepseek_has_key = bool(config.DEEPSEEK_API_KEY.strip())

    opencode_active = channel != "deepseek" and opencode_has_key
    deepseek_active = (channel == "deepseek" and deepseek_has_key) or (not opencode_active and deepseek_has_key)

    db.add_all(
        [
            LlmProvider(
                slug="opencode",
                name="OpenCode Go",
                protocol="opencode",
                base_url=config.OPENCODE_GO_URL.strip() or "https://opencode.ai/zen/go/v1",
                api_key_encrypted=encrypt_secret(config.OPENCODE_API_KEY),
                default_model=config.OPENCODE_LLM_MODEL.strip() or "deepseek-v4.1-flash",
                extra_models="deepseek-v4.1-flash,deepseek-v4-flash,deepseek-flash",
                disable_reasoning=config.LLM_DISABLE_REASONING,
                is_enabled=True,
                is_active=opencode_active,
                is_builtin=True,
                note="内置 OpenCode Go 网关（自动附带 x-opencode-session 会话头）",
            ),
            LlmProvider(
                slug="deepseek",
                name="DeepSeek 官方",
                protocol="deepseek",
                base_url=config.DEEPSEEK_BASE_URL.strip() or "https://api.deepseek.com",
                api_key_encrypted=encrypt_secret(config.DEEPSEEK_API_KEY),
                default_model=config.DEEPSEEK_LLM_MODEL_FLASH.strip() or "deepseek-chat",
                extra_models="deepseek-chat,deepseek-reasoner,deepseek-flash",
                disable_reasoning=config.LLM_DISABLE_REASONING,
                is_enabled=True,
                is_active=deepseek_active,
                is_builtin=True,
                note="内置 DeepSeek 官方 OpenAI 兼容接口",
            ),
        ]
    )
    await db.commit()
    return True


async def reload_runtime_config(db: AsyncSession) -> RuntimeState:
    """从数据库全量刷新内存快照（供启动与后台保存后调用）。"""
    providers = list(
        (
            await db.execute(
                select(LlmProvider).order_by(LlmProvider.is_active.desc(), LlmProvider.id.asc())
            )
        ).scalars()
    )

    active_row: LlmProvider | None = None
    for p in providers:
        if p.is_active and p.is_enabled:
            active_row = p
            break

    active_llm: ActiveLlmConfig | None = None
    if active_row is not None:
        raw_headers = parse_json_dict(active_row.extra_headers_json)
        extra_headers = {str(k): str(v) for k, v in raw_headers.items() if str(k).strip()}
        extra_body = parse_json_dict(active_row.extra_body_json)
        active_llm = ActiveLlmConfig(
            id=active_row.id,
            slug=active_row.slug,
            name=active_row.name,
            protocol=active_row.protocol,
            base_url=(active_row.base_url or "").strip(),
            api_key=decrypt_secret(active_row.api_key_encrypted),
            default_model=(active_row.default_model or "").strip(),
            extra_headers=extra_headers,
            extra_body=extra_body,
            disable_reasoning=bool(active_row.disable_reasoning),
        )

    rows = list((await db.execute(select(SystemSetting))).scalars())
    db_settings: dict[str, str] = {}
    ai_paused = False
    ai_paused_message = DEFAULT_AI_PAUSED_MESSAGE

    for row in rows:
        val = decrypt_secret(row.value) if row.is_secret else (row.value or "").strip()
        if row.key == SETTING_AI_PAUSED:
            ai_paused = val.lower() in {"1", "true", "yes", "on"}
        elif row.key == SETTING_AI_PAUSED_MESSAGE:
            ai_paused_message = val or DEFAULT_AI_PAUSED_MESSAGE
        else:
            db_settings[row.key] = val

    _state.loaded_from_db = True
    _state.active_llm = active_llm
    _state.ai_paused = ai_paused
    _state.ai_paused_message = ai_paused_message
    _state.db_settings = db_settings
    return _state


async def init_runtime_config() -> None:
    """应用启动钩子：自动播种默认供应商并预热运行时配置缓存。"""
    from app.shared.db import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            seeded = await ensure_builtin_providers(db)
            await reload_runtime_config(db)
            status = get_ai_public_status()
            log.info(
                f"[runtime_config] 已加载动态配置（seeded={seeded}，"
                f"provider={status['active_provider_name'] or '未启用'}，"
                f"available={status['available']}）"
            )
    except Exception as exc:  # noqa: BLE001
        log.warning(
            f"[runtime_config] 启动加载数据库配置失败，回退 .env 环境变量: {type(exc).__name__}: {exc}"
        )


def reset_runtime_config_for_tests() -> None:
    """仅供单元测试重置全局内存状态。"""
    _state.loaded_from_db = False
    _state.active_llm = None
    _state.ai_paused = False
    _state.ai_paused_message = DEFAULT_AI_PAUSED_MESSAGE
    _state.db_settings = {}
