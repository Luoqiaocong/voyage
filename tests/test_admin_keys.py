"""后台密钥管理、AI 供应商热切换与「没 Token 暂停公告」单元测试。"""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.ai.llm import ensure_ai_available
from app.core.business import BusinessCode
from app.core.business.exception import BaseBusinessException
from app.modules.admin.key_service import AdminKeyService
from app.modules.admin.schemas import (
    AiStatusUpdateRequest,
    IntegrationSettingsUpdateRequest,
    LlmProviderCreateRequest,
    LlmProviderUpdateRequest,
)
from app.shared.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.shared.db.base import Base
from app.shared.db.models import User
from app.shared.runtime_config import (
    get_active_llm,
    get_ai_public_status,
    get_effective_setting,
    requires_opencode_session,
    reset_runtime_config_for_tests,
)


@pytest_asyncio.fixture
async def db_session(tmp_path):
    db_file = tmp_path / "admin_keys.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with Session() as session:
            yield session
    finally:
        reset_runtime_config_for_tests()
        await engine.dispose()


def _make_super_admin() -> User:
    return User(
        id=1,
        email="root@voyage.local",
        username="root",
        password="hashed-password",
        role="super_admin",
        is_active=True,
    )


def test_crypto_roundtrip_and_mask():
    secret = "sk-live-1234567890abcdef"
    enc = encrypt_secret(secret)
    assert enc.startswith("enc:v1:")
    assert secret not in enc
    assert decrypt_secret(enc) == secret
    assert decrypt_secret("enc:v1:corrupted-token") == ""
    assert mask_secret(secret) == "sk-l••••cdef"
    assert mask_secret("short") == "••••"
    assert mask_secret("") == ""


@pytest.mark.asyncio
async def test_provider_lifecycle_extra_fields_and_opencode_header(db_session):
    svc = AdminKeyService(db_session)
    admin = _make_super_admin()

    # 1. 首次总览自动播种 DeepSeek 与 OpenCode 两张内置预设
    ov = await svc.overview(viewer_role="super_admin")
    assert ov["can_write"] is True
    slugs = {p["slug"] for p in ov["providers"]}
    assert {"opencode", "deepseek"}.issubset(slugs)

    # 2. 新增自定义 OpenAI 兼容供应商（含额外请求头与请求体字段）并立即激活
    created = await svc.create_provider(
        operator=admin,
        req=LlmProviderCreateRequest(
            name="OpenRouter 备用",
            protocol="openai_compatible",
            base_url="https://openrouter.ai/api/v1/",
            api_key="sk-or-v1-test-99998888",
            default_model="deepseek/deepseek-chat",
            extra_headers_json='{"HTTP-Referer": "https://v.hiseven.cn"}',
            extra_body_json='{"provider": {"sort": "throughput"}}',
            activate=True,
        ),
    )
    assert created["is_active"] is True
    assert created["api_key_masked"] == "sk-o••••8888"
    assert "sk-or-v1-test-99998888" not in str(created)

    # 非 OpenCode 协议绝不携带 x-opencode-session
    active = get_active_llm()
    assert active is not None
    assert active.name == "OpenRouter 备用"
    assert active.extra_headers == {"HTTP-Referer": "https://v.hiseven.cn"}
    assert active.extra_body == {"provider": {"sort": "throughput"}}
    assert requires_opencode_session() is False

    # 3. 切回 OpenCode 时自动恢复 x-opencode-session
    opencode_item = next(p for p in ov["providers"] if p["slug"] == "opencode")
    await svc.update_provider(
        operator=admin,
        provider_id=opencode_item["id"],
        req=LlmProviderUpdateRequest(api_key="oc_sk_live_test_11223344", is_enabled=True),
    )
    await svc.activate_provider(operator=admin, provider_id=opencode_item["id"])
    assert requires_opencode_session() is True

    # 4. 非法 JSON 额外字段会被参数校验拦截
    with pytest.raises(BaseBusinessException) as exc_info:
        await svc.update_provider(
            operator=admin,
            provider_id=created["id"],
            req=LlmProviderUpdateRequest(extra_headers_json="not-json"),
        )
    assert exc_info.value.code == BusinessCode.PARAM_INVALID.code

    # 5. 内置预设禁止删除；自定义供应商允许删除
    with pytest.raises(BaseBusinessException):
        await svc.delete_provider(operator=admin, provider_id=opencode_item["id"])
    deleted = await svc.delete_provider(operator=admin, provider_id=created["id"])
    assert deleted["deleted"] is True


@pytest.mark.asyncio
async def test_ai_paused_no_token_mode_and_guard(db_session):
    svc = AdminKeyService(db_session)
    admin = _make_super_admin()
    ov = await svc.overview(viewer_role="super_admin")
    opencode_item = next(p for p in ov["providers"] if p["slug"] == "opencode")
    await svc.update_provider(
        operator=admin,
        provider_id=opencode_item["id"],
        req=LlmProviderUpdateRequest(api_key="oc_sk_valid_key_9988", is_enabled=True),
    )
    await svc.activate_provider(operator=admin, provider_id=opencode_item["id"])

    # 正常在线
    assert get_ai_public_status()["available"] is True
    assert ensure_ai_available().slug == "opencode"

    # 开启「作者没 Token 啦」暂停公告模式
    custom_msg = "🫠 作者没钱买 Token 啦，先逛逛行程地图吧！"
    st = await svc.update_ai_status(
        operator=admin,
        req=AiStatusUpdateRequest(paused=True, message=custom_msg),
    )
    assert st["available"] is False
    assert st["paused"] is True
    assert st["message"] == custom_msg

    with pytest.raises(BaseBusinessException) as exc_info:
        ensure_ai_available()
    assert exc_info.value.code == BusinessCode.AI_SERVICE_PAUSED.code
    assert exc_info.value.msg == custom_msg
    assert exc_info.value.http_status == 503

    # 底层 HTTP 传输总闸：暂停期间即使绕过路由直接发起 LLM 请求也绝不放行
    import httpx
    from app.core.ai.opencode import OpenCodeAuth

    auth = OpenCodeAuth()
    req = httpx.Request("POST", "https://api.deepseek.com/chat/completions")
    with pytest.raises(BaseBusinessException) as transport_exc:
        next(auth.auth_flow(req))
    assert transport_exc.value.code == BusinessCode.AI_SERVICE_PAUSED.code
    assert transport_exc.value.http_status == 503

    # 恢复在线，但清空所有 Key 后应自动进入 no_provider 降级态
    await svc.update_ai_status(operator=admin, req=AiStatusUpdateRequest(paused=False))
    await svc.update_provider(
        operator=admin,
        provider_id=opencode_item["id"],
        req=LlmProviderUpdateRequest(clear_api_key=True),
    )
    st_empty = get_ai_public_status()
    assert st_empty["available"] is False
    assert st_empty["reason"] == "no_provider"
    assert st_empty["message"] == custom_msg


@pytest.mark.asyncio
async def test_third_party_integrations_encrypt_override_and_clear(db_session):
    svc = AdminKeyService(db_session)
    admin = _make_super_admin()
    await svc.overview(viewer_role="super_admin")

    # 保存高德 & OAuth 密钥，密文存储且不泄露明文
    items = await svc.update_integrations(
        operator=admin,
        req=IntegrationSettingsUpdateRequest(
            values={
                "amap.web_service_key": "amap_secret_key_123456",
                "oauth.github.client_id": "gh_client_public_id",
                "oauth.github.client_secret": "gh_secret_value_abcdef",
            }
        ),
    )
    amap_field = next(i for i in items if i["key"] == "amap.web_service_key")
    assert amap_field["source"] == "db"
    assert amap_field["masked_value"] == "amap••••3456"
    assert "amap_secret_key_123456" not in str(amap_field)
    assert get_effective_setting("amap.web_service_key", "") == "amap_secret_key_123456"

    # 敏感项传空串不覆盖原有密钥
    await svc.update_integrations(
        operator=admin,
        req=IntegrationSettingsUpdateRequest(
            values={
                "amap.web_service_key": "",
                "oauth.github.client_id": "gh_client_updated",
            }
        ),
    )
    assert get_effective_setting("amap.web_service_key", "") == "amap_secret_key_123456"
    assert get_effective_setting("oauth.github.client_id", "") == "gh_client_updated"

    # 清除 DB 覆盖后回退到 env 默认值
    await svc.update_integrations(
        operator=admin,
        req=IntegrationSettingsUpdateRequest(clear_keys=["amap.web_service_key"]),
    )
    assert get_effective_setting("amap.web_service_key", "fallback_env_key") == "fallback_env_key"
