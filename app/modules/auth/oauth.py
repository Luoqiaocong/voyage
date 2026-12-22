"""统一第三方 OAuth 2.0 登录（LINUX DO / GitHub / Google）。

流程：
  1. GET /auth/{provider}/login
     生成绑定 provider 的签名 state，302 跳转至三方官方授权页（始终直连官方）。
  2. GET /auth/{provider}/callback
     校验 state、用 code 向三方换取 access_token 并拉取用户资料 → 按账号合并规则
     查询/合并/新建本地 User 与 UserIdentity → 签发 JWT 存入 Redis 一次性登录码（60s）→
     302 跳转回前端 /login?oauth_code=...，避免 JWT 落入浏览器历史和访问日志。
  3. POST /auth/oauth/exchange
     前端落地页用一次性登录码换取 access_token / refresh_token。

账号合并规则：
  - 优先按 (provider, provider_uid) 命中已有身份直接登录。
  - 若尚未绑定，仅当三方明确声明邮箱已验证（如 Google email_verified=true、
    GitHub /user/emails 中 verified=true）且邮箱命中本地已注册用户时自动合并；
    未验证邮箱（如 LINUX DO）绝不自动合并，邮箱冲突时落占位邮箱，防止冒领账号。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlencode, urlparse

import httpx
from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import RedirectResponse

from app.config import config
from app.modules.user.auth import get_hashed_id, hash_password_async, is_real_email
from app.shared.db import get_db
from app.shared.db.models import User, UserIdentity
from app.shared.redis import redis_client
from app.shared.runtime_config import get_effective_setting
from app.shared.utils import log

from .tokens import create_access_token, issue_refresh_token

ProviderName = Literal["linuxdo", "github", "google"]
SUPPORTED_PROVIDERS: tuple[ProviderName, ...] = ("linuxdo", "github", "google")

STATE_TTL = 600
EXCHANGE_TTL = 60
EXCHANGE_PREFIX = "oauth:exchange:"

# 仅允许通过 OAUTH_RELAY_URL 转发的白名单域名（与 Worker 白名单一致）
RELAY_ALLOWED_HOSTS = frozenset(
    {
        "connect.linux.do",
        "oauth2.googleapis.com",
        "openidconnect.googleapis.com",
        "github.com",
        "api.github.com",
    }
)


@dataclass(frozen=True)
class OAuthProfile:
    provider: ProviderName
    uid: str
    username: str
    email: str | None
    email_verified: bool


@dataclass(frozen=True)
class ProviderCreds:
    client_id: str
    client_secret: str
    redirect_uri: str


def _provider_creds(provider: ProviderName) -> ProviderCreds:
    if provider == "linuxdo":
        return ProviderCreds(
            client_id=get_effective_setting("oauth.linuxdo.client_id", config.LINUXDO_CLIENT_ID),
            client_secret=get_effective_setting("oauth.linuxdo.client_secret", config.LINUXDO_CLIENT_SECRET),
            redirect_uri=get_effective_setting("oauth.linuxdo.redirect_uri", config.LINUXDO_REDIRECT_URI),
        )
    if provider == "github":
        return ProviderCreds(
            client_id=get_effective_setting("oauth.github.client_id", config.GITHUB_CLIENT_ID),
            client_secret=get_effective_setting("oauth.github.client_secret", config.GITHUB_CLIENT_SECRET),
            redirect_uri=get_effective_setting("oauth.github.redirect_uri", config.GITHUB_REDIRECT_URI),
        )
    if provider == "google":
        return ProviderCreds(
            client_id=get_effective_setting("oauth.google.client_id", config.GOOGLE_CLIENT_ID),
            client_secret=get_effective_setting("oauth.google.client_secret", config.GOOGLE_CLIENT_SECRET),
            redirect_uri=get_effective_setting("oauth.google.redirect_uri", config.GOOGLE_REDIRECT_URI),
        )
    raise HTTPException(status_code=404, detail="不支持的第三方登录平台")


def is_configured(provider: ProviderName) -> bool:
    creds = _provider_creds(provider)
    return bool(creds.client_id and creds.client_secret and creds.redirect_uri)


def list_configured_providers() -> list[ProviderName]:
    return [p for p in SUPPORTED_PROVIDERS if is_configured(p)]


def _sign_state(provider: ProviderName) -> str:
    payload = f"{provider}.{secrets.token_urlsafe(16)}.{int(time.time()) + STATE_TTL}"
    sig = hmac.new(config.JWT_SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_state(provider: ProviderName, state: str) -> bool:
    try:
        state_provider, nonce, exp, sig = state.rsplit(".", 3)
        if state_provider != provider or not nonce:
            return False
        payload = f"{state_provider}.{nonce}.{exp}"
        expect = hmac.new(config.JWT_SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expect) and int(exp) > time.time()
    except Exception:
        return False


def _prepare_upstream(url: str, headers: dict[str, str] | None = None) -> tuple[str, dict[str, str]]:
    """若配置了 OAUTH_RELAY_URL，则把白名单内的三方换票/拉资料请求改写到中转域名。"""
    hdrs = dict(headers or {})
    relay = get_effective_setting("oauth.relay_url", config.OAUTH_RELAY_URL).rstrip("/")
    if not relay:
        return url, hdrs

    parsed = urlparse(url)
    if parsed.hostname not in RELAY_ALLOWED_HOSTS:
        return url, hdrs

    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    rewritten = f"{relay}/{parsed.hostname}{path}"
    relay_secret = get_effective_setting("oauth.relay_secret", config.OAUTH_RELAY_SECRET)
    if relay_secret:
        hdrs["X-Relay-Secret"] = relay_secret
    hdrs.setdefault("User-Agent", config.CLIENT_USER_AGENT)
    return rewritten, hdrs


def _error_redirect(message: str) -> RedirectResponse:
    base = config.SHARE_BASE_URL.rstrip("/")
    return RedirectResponse(f"{base}/login?{urlencode({'oauth_error': message})}", status_code=302)


def login_redirect(provider: ProviderName) -> RedirectResponse:
    if not is_configured(provider):
        raise HTTPException(status_code=503, detail=f"{provider} 登录尚未配置")

    creds = _provider_creds(provider)
    state = _sign_state(provider)

    if provider == "linuxdo":
        authorize_url = "https://connect.linux.do/oauth2/authorize"
        params = {
            "response_type": "code",
            "client_id": creds.client_id,
            "state": state,
            "redirect_uri": creds.redirect_uri,
        }
    elif provider == "github":
        authorize_url = "https://github.com/login/oauth/authorize"
        params = {
            "client_id": creds.client_id,
            "state": state,
            "redirect_uri": creds.redirect_uri,
            "scope": "read:user user:email",
        }
    elif provider == "google":
        authorize_url = "https://accounts.google.com/o/oauth2/v2/auth"
        params = {
            "response_type": "code",
            "client_id": creds.client_id,
            "state": state,
            "redirect_uri": creds.redirect_uri,
            "scope": "openid email profile",
            "prompt": "select_account",
        }
    else:
        raise HTTPException(status_code=404, detail="不支持的第三方登录平台")

    return RedirectResponse(f"{authorize_url}?{urlencode(params)}", status_code=302)


async def _fetch_linuxdo_profile(client: httpx.AsyncClient, creds: ProviderCreds, code: str) -> OAuthProfile:
    token_url, token_headers = _prepare_upstream("https://connect.linux.do/oauth2/token")
    resp = await client.post(
        token_url,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": creds.redirect_uri,
        },
        auth=(creds.client_id, creds.client_secret),
        headers=token_headers,
    )
    resp.raise_for_status()
    access_token = resp.json()["access_token"]

    user_url, user_headers = _prepare_upstream(
        "https://connect.linux.do/api/user",
        {"Authorization": f"Bearer {access_token}"},
    )
    uresp = await client.get(user_url, headers=user_headers)
    uresp.raise_for_status()
    data = uresp.json()

    uid = str(data.get("id") or data.get("sub") or "").strip()
    username = str(data.get("username") or data.get("name") or f"linuxdo_{uid}").strip()
    email = str(data.get("email") or "").strip() or None
    return OAuthProfile(
        provider="linuxdo",
        uid=uid,
        username=username,
        email=email,
        # LINUX DO Connect 未保证邮箱强校验，按约定不自动合并本地账号
        email_verified=False,
    )


async def _fetch_github_profile(client: httpx.AsyncClient, creds: ProviderCreds, code: str) -> OAuthProfile:
    token_url, token_headers = _prepare_upstream(
        "https://github.com/login/oauth/access_token",
        {"Accept": "application/json"},
    )
    resp = await client.post(
        token_url,
        data={
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "code": code,
            "redirect_uri": creds.redirect_uri,
        },
        headers=token_headers,
    )
    resp.raise_for_status()
    token_data = resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise ValueError(f"GitHub token exchange failed: {token_data.get('error', 'missing access_token')}")

    api_headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": config.CLIENT_USER_AGENT,
    }
    user_url, user_headers = _prepare_upstream("https://api.github.com/user", api_headers)
    uresp = await client.get(user_url, headers=user_headers)
    uresp.raise_for_status()
    data = uresp.json()

    uid = str(data.get("id") or "").strip()
    username = str(data.get("name") or data.get("login") or f"github_{uid}").strip()
    email = str(data.get("email") or "").strip() or None
    email_verified = False

    # GitHub 用户可能隐藏公开邮箱，需调用 /user/emails 获取已验证主邮箱
    try:
        emails_url, emails_headers = _prepare_upstream("https://api.github.com/user/emails", api_headers)
        eresp = await client.get(emails_url, headers=emails_headers)
        if eresp.status_code == 200:
            emails = eresp.json()
            if isinstance(emails, list):
                primary_verified = next(
                    (e for e in emails if isinstance(e, dict) and e.get("primary") and e.get("verified") and e.get("email")),
                    None,
                )
                any_verified = primary_verified or next(
                    (e for e in emails if isinstance(e, dict) and e.get("verified") and e.get("email")),
                    None,
                )
                if any_verified:
                    email = str(any_verified["email"]).strip()
                    email_verified = True
    except Exception as exc:
        log.warning(f"[oauth] github /user/emails lookup failed: {exc}")

    return OAuthProfile(
        provider="github",
        uid=uid,
        username=username,
        email=email,
        email_verified=email_verified,
    )


async def _fetch_google_profile(client: httpx.AsyncClient, creds: ProviderCreds, code: str) -> OAuthProfile:
    token_url, token_headers = _prepare_upstream("https://oauth2.googleapis.com/token")
    resp = await client.post(
        token_url,
        data={
            "grant_type": "authorization_code",
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "code": code,
            "redirect_uri": creds.redirect_uri,
        },
        headers=token_headers,
    )
    resp.raise_for_status()
    access_token = resp.json()["access_token"]

    user_url, user_headers = _prepare_upstream(
        "https://openidconnect.googleapis.com/v1/userinfo",
        {"Authorization": f"Bearer {access_token}"},
    )
    uresp = await client.get(user_url, headers=user_headers)
    uresp.raise_for_status()
    data = uresp.json()

    uid = str(data.get("sub") or "").strip()
    email = str(data.get("email") or "").strip() or None
    email_verified = data.get("email_verified") is True
    fallback_name = email.split("@")[0] if email and "@" in email else f"google_{uid[:8]}"
    username = str(data.get("name") or data.get("given_name") or fallback_name).strip()

    return OAuthProfile(
        provider="google",
        uid=uid,
        username=username,
        email=email,
        email_verified=email_verified,
    )


async def fetch_profile(provider: ProviderName, code: str) -> OAuthProfile:
    creds = _provider_creds(provider)
    async with httpx.AsyncClient(timeout=15) as client:
        if provider == "linuxdo":
            return await _fetch_linuxdo_profile(client, creds, code)
        if provider == "github":
            return await _fetch_github_profile(client, creds, code)
        if provider == "google":
            return await _fetch_google_profile(client, creds, code)
    raise HTTPException(status_code=404, detail="不支持的第三方登录平台")


def _placeholder_email(provider: ProviderName, uid: str) -> str:
    safe_uid = "".join(ch for ch in uid if ch.isalnum() or ch in ("_", "-"))
    candidate = f"{provider}_{safe_uid}@{provider}.invalid"
    if len(candidate) <= 255 and safe_uid:
        return candidate
    digest = hashlib.sha256(f"{provider}:{uid}".encode()).hexdigest()[:24]
    return f"{provider}_{digest}@{provider}.invalid"


async def get_or_create_user(db: AsyncSession, profile: OAuthProfile) -> User:
    if not profile.uid:
        raise HTTPException(status_code=502, detail="第三方用户信息缺少唯一标识")

    # 1. 优先按 (provider, provider_uid) 查找已绑定身份
    identity = (
        await db.execute(
            select(UserIdentity).where(
                UserIdentity.provider == profile.provider,
                UserIdentity.provider_uid == profile.uid,
            )
        )
    ).scalar_one_or_none()
    if identity:
        user = (await db.execute(select(User).where(User.id == identity.user_id))).scalar_one_or_none()
        if user:
            return user

    normalized_email = (profile.email or "").strip().lower()
    valid_email = normalized_email if ("@" in normalized_email and len(normalized_email) <= 255) else ""
    username = (profile.username or f"{profile.provider}_{profile.uid}")[:64]

    # 2. 双向已验证邮箱自动合并（本地注册经邮箱验证码校验；三方需显式 email_verified=True）
    existing_by_email: User | None = None
    if valid_email:
        existing_by_email = (
            await db.execute(select(User).where(func.lower(User.email) == valid_email))
        ).scalar_one_or_none()

    if existing_by_email and profile.email_verified and is_real_email(valid_email):
        db.add(
            UserIdentity(
                user_id=existing_by_email.id,
                provider=profile.provider,
                provider_uid=profile.uid,
                provider_email=valid_email,
                provider_username=username,
            )
        )
        await db.commit()
        return existing_by_email

    # 3. 建新用户（未验证邮箱撞车时落占位邮箱，绝不冒领本地账号）
    final_email = valid_email if (valid_email and not existing_by_email) else _placeholder_email(profile.provider, profile.uid)
    user = User(
        email=final_email,
        username=username,
        password=await hash_password_async(secrets.token_urlsafe(32)),
        # 前端头像按「CDN 前缀 + 文件名」拼接，三方新建用户统一使用站内默认头像避免破图
        avatar="photographer.png",
    )
    db.add(user)
    await db.flush()
    db.add(
        UserIdentity(
            user_id=user.id,
            provider=profile.provider,
            provider_uid=profile.uid,
            provider_email=valid_email or None,
            provider_username=username,
        )
    )
    await db.commit()
    await db.refresh(user)
    return user


async def callback(
    provider: ProviderName,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if not is_configured(provider):
        return _error_redirect("该第三方登录尚未启用")
    if error:
        return _error_redirect("已取消第三方登录授权")
    if not code or not state or not verify_state(provider, state):
        return _error_redirect("登录状态已失效，请重新尝试")

    try:
        profile = await fetch_profile(provider, code)
    except Exception as exc:
        log.warning(f"[oauth] {provider} callback exchange failed: {exc}")
        return _error_redirect("第三方授权校验失败，请稍后重试")

    user = await get_or_create_user(db, profile)
    if not user.is_active:
        return _error_redirect("账号已被停用，请联系管理员")

    tokens = {
        "access_token": create_access_token({"sub": get_hashed_id(user.id)}),
        "refresh_token": await issue_refresh_token(user.id),
        "token_type": "bearer",
    }
    one_time = secrets.token_urlsafe(32)
    client = redis_client.get_client()
    await client.set(
        f"{EXCHANGE_PREFIX}{hashlib.sha256(one_time.encode()).hexdigest()}",
        json.dumps(tokens),
        ex=EXCHANGE_TTL,
    )
    base = config.SHARE_BASE_URL.rstrip("/")
    return RedirectResponse(f"{base}/login?{urlencode({'oauth_code': one_time})}", status_code=302)


async def exchange(code: str) -> dict:
    if not code:
        raise HTTPException(status_code=400, detail="登录码无效或已过期")
    client = redis_client.get_client()
    key = f"{EXCHANGE_PREFIX}{hashlib.sha256(code.encode()).hexdigest()}"
    value = await client.get(key)
    if not value:
        raise HTTPException(status_code=400, detail="登录码无效或已过期")
    await client.delete(key)
    return json.loads(value)
