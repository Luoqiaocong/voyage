"""统一三方 OAuth 登录测试：state 绑定校验、三平台建号/复用、账号合并规则、中转改写。"""
import asyncio
import os
import sys

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
sys.path.insert(0, ".")

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import config
from app.modules.auth import oauth
from app.shared.db.base import Base
from app.shared.db.models import User, UserIdentity


async def _make_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session = async_sessionmaker(engine, expire_on_commit=False)()
    return engine, session


def test_state_roundtrip_tamper_and_provider_binding():
    state = oauth._sign_state("github")
    assert oauth.verify_state("github", state)
    # 跨平台重放必须失败
    assert not oauth.verify_state("google", state)
    assert not oauth.verify_state("linuxdo", state)
    assert not oauth.verify_state("github", state[:-2] + "xx")
    assert not oauth.verify_state("github", "garbage")


def test_new_user_created_then_reused_via_user_identities():
    async def run():
        engine, db = await _make_session()
        try:
            profile = oauth.OAuthProfile(
                provider="linuxdo",
                uid="12345",
                username="voyager",
                email=None,
                email_verified=False,
            )
            u1 = await oauth.get_or_create_user(db, profile)
            assert u1.username == "voyager"
            assert u1.email == "linuxdo_12345@linuxdo.invalid"
            assert u1.avatar == "photographer.png"

            u2 = await oauth.get_or_create_user(db, profile)
            assert u2.id == u1.id

            identities = (await db.execute(select(UserIdentity))).scalars().all()
            assert len(identities) == 1
            assert identities[0].provider == "linuxdo"
            assert identities[0].provider_uid == "12345"
        finally:
            await db.close()
            await engine.dispose()

    asyncio.run(run())


def test_unverified_email_collision_not_merged():
    """LINUX DO（未验证邮箱）撞车已有本地邮箱时绝不自动合并，防冒领。"""
    async def run():
        engine, db = await _make_session()
        try:
            local = User(email="alice@example.com", username="alice", password="x")
            db.add(local)
            await db.commit()
            await db.refresh(local)

            u = await oauth.get_or_create_user(
                db,
                oauth.OAuthProfile(
                    provider="linuxdo",
                    uid="9",
                    username="ld_alice",
                    email="alice@example.com",
                    email_verified=False,
                ),
            )
            assert u.id != local.id
            assert u.email == "linuxdo_9@linuxdo.invalid"
        finally:
            await db.close()
            await engine.dispose()

    asyncio.run(run())


def test_verified_google_and_github_auto_merge_into_same_user():
    """已验证邮箱的 Google 和 GitHub 登录自动合并到同邮箱本地账号，并在 user_identities 留下多条绑定。"""
    async def run():
        engine, db = await _make_session()
        try:
            local = User(email="traveler@gmail.com", username="local_traveler", password="x")
            db.add(local)
            await db.commit()
            await db.refresh(local)

            u_google = await oauth.get_or_create_user(
                db,
                oauth.OAuthProfile(
                    provider="google",
                    uid="google-sub-001",
                    username="Traveler G",
                    email="Traveler@gmail.com",
                    email_verified=True,
                ),
            )
            assert u_google.id == local.id

            u_github = await oauth.get_or_create_user(
                db,
                oauth.OAuthProfile(
                    provider="github",
                    uid="88888",
                    username="traveler-gh",
                    email="traveler@gmail.com",
                    email_verified=True,
                ),
            )
            assert u_github.id == local.id

            identities = (
                await db.execute(select(UserIdentity).where(UserIdentity.user_id == local.id))
            ).scalars().all()
            assert {(i.provider, i.provider_uid) for i in identities} == {
                ("google", "google-sub-001"),
                ("github", "88888"),
            }
        finally:
            await db.close()
            await engine.dispose()

    asyncio.run(run())


def test_relay_url_rewrite_respects_whitelist():
    orig_url, orig_secret = config.OAUTH_RELAY_URL, config.OAUTH_RELAY_SECRET
    try:
        config.OAUTH_RELAY_URL = "https://oauth-relay.heiseven.top/"
        config.OAUTH_RELAY_SECRET = "s3cr3t"

        rewritten, hdrs = oauth._prepare_upstream(
            "https://oauth2.googleapis.com/token", {"Accept": "application/json"}
        )
        assert rewritten == "https://oauth-relay.heiseven.top/oauth2.googleapis.com/token"
        assert hdrs["X-Relay-Secret"] == "s3cr3t"
        assert hdrs["Accept"] == "application/json"

        # 非白名单域名不被改写、也不带密钥
        untouched, hdrs2 = oauth._prepare_upstream("https://evil.example.com/steal")
        assert untouched == "https://evil.example.com/steal"
        assert "X-Relay-Secret" not in hdrs2
    finally:
        config.OAUTH_RELAY_URL = orig_url
        config.OAUTH_RELAY_SECRET = orig_secret


def test_virtual_email_detection_and_user_info_schema():
    from app.modules.user.auth import is_real_email
    from app.modules.user.schemas import UserInfo

    assert not is_real_email("linuxdo_12345@linuxdo.invalid")
    assert not is_real_email("1tv1lw215s103905@privaterelay.linux.do")
    assert not is_real_email("12345+octocat@users.noreply.github.com")
    assert is_real_email("traveler@gmail.com")
    assert is_real_email("yue@hiseven.cn")

    # 响应模型读取 .invalid 占位邮箱不应触发 EmailStr ValidationError
    info = UserInfo(
        id=42,
        email="linuxdo_12345@linuxdo.invalid",
        username="voyager",
        has_real_email=False,
        oauth_providers=["linuxdo"],
    )
    dumped = info.model_dump()
    assert dumped["email"] == "linuxdo_12345@linuxdo.invalid"
    assert dumped["has_real_email"] is False
    assert dumped["oauth_providers"] == ["linuxdo"]


def test_login_schema_does_not_enforce_password_complexity():
    """登录接口不应校验密码复杂度（输错密码应统一报密码错误），而注册/重置必须校验。"""
    import pytest
    from pydantic import ValidationError
    from app.modules.user.schemas import LoginUserRequest, RegisterUserRequest, UserResetPasswordRequest

    # 短密码/纯小写登录入参应放行到 service 层去比对哈希
    req = LoginUserRequest(email="user@example.com", password="123")
    assert req.password == "123"

    # 注册与重置仍强制要求 >=8 位 + 大小写 + 数字
    with pytest.raises(ValidationError):
        RegisterUserRequest(email="user@example.com", password="password123", username="u1", code="123456")
    with pytest.raises(ValidationError):
        UserResetPasswordRequest(password="alllowercase", token="tok")
    ok_reg = RegisterUserRequest(email="user@example.com", password="Password123", username="u1", code="123456")
    assert ok_reg.password == "Password123"
