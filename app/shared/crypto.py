"""管理端密钥对称加密与脱敏工具。

安全约定：
- 所有存入数据库的第三方 API Key / Client Secret 均使用 Fernet (AES-128-CBC + HMAC-SHA256)
  加密，密钥由应用已有 JWT_SECRET_KEY 与 HASH_SALT 经 SHA-256 派生，无需额外环境变量。
- 解密失败时 fail-closed 返回空串，避免明文回退或泄露异常堆栈。
- 对外接口与审计日志一律只返回 mask_secret() 脱敏掩码，绝不回传明文。
"""
from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import config
from app.shared.utils import log

_ENC_PREFIX = "enc:v1:"


@lru_cache(maxsize=4)
def _fernet_for(seed: str) -> Fernet:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _get_fernet() -> Fernet:
    seed = f"voyage-secret-vault:v1:{config.JWT_SECRET_KEY}:{config.HASH_SALT}"
    return _fernet_for(seed)


def encrypt_secret(plaintext: str | None) -> str:
    """加密敏感字符串；空串返回空串。"""
    text = (plaintext or "").strip()
    if not text:
        return ""
    if text.startswith(_ENC_PREFIX):
        return text
    token = _get_fernet().encrypt(text.encode("utf-8")).decode("ascii")
    return f"{_ENC_PREFIX}{token}"


def decrypt_secret(ciphertext: str | None) -> str:
    """解密敏感字符串；空串或密文损坏时安全返回空串。"""
    raw = (ciphertext or "").strip()
    if not raw:
        return ""
    if not raw.startswith(_ENC_PREFIX):
        # 兼容极少数手工写入的未加密历史值（仅限后端内部读取）
        return raw
    payload = raw[len(_ENC_PREFIX) :]
    try:
        return _get_fernet().decrypt(payload.encode("ascii")).decode("utf-8")
    except InvalidToken:
        log.warning("[crypto] 密钥解密失败（可能 JWT_SECRET_KEY 或 HASH_SALT 已变更）")
        return ""
    except Exception:
        log.warning("[crypto] 密钥解密异常")
        return ""


def mask_secret(plaintext: str | None) -> str:
    """把明文密钥脱敏成前 4 + •••• + 后 4；短串统一脱敏为 ••••。"""
    text = (plaintext or "").strip()
    if not text:
        return ""
    if len(text) <= 8:
        return "••••"
    return f"{text[:4]}••••{text[-4:]}"
