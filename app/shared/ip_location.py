"""基于高德 Web 服务 /v3/ip 的国内 IP 城市识别（零新增依赖 + 24h Redis 缓存）。

设计要点：
- 流量经腾讯云 EdgeOne / Caddy / Nginx 多层反代，按优先级从 EO-Connecting-IP、
  CF-Connecting-IP、X-Forwarded-For（取首个公网 IPv4）、X-Real-IP 提取真实来源；
- 高德 /v3/ip 仅支持国内 IPv4：内网、回环、IPv6 直接跳过，绝不浪费配额；
- 命中结果缓存 24 小时，海外/查无结果短缓存 1 小时，超时上限 2.5s 且静默降级为 None，
  绝不阻塞对话主链路；
- 复用 runtime_config 的高德 Web 服务 Key（后台加密托管优先 → .env 兜底）。
"""
from __future__ import annotations

import ipaddress
from typing import Any

import httpx
from fastapi import Request

from app.config import config
from app.shared.redis import redis_client
from app.shared.runtime_config import get_effective_setting
from app.shared.utils import log

AMAP_IP_URL = "https://restapi.amap.com/v3/ip"
CACHE_PREFIX = "iploc:v1:"
CACHE_TTL_HIT = 86400       # 24 小时
CACHE_TTL_MISS = 3600       # 1 小时
_MISS_SENTINEL = "__NONE__"


def _parse_public_ipv4(raw: str | None) -> str | None:
    """校验是否为合法公网 IPv4（高德 /v3/ip 仅支持 IPv4 且内网 IP 无意义）。"""
    text = (raw or "").strip()
    if not text:
        return None
    # 去掉偶发的方括号或端口（如 "1.2.3.4:12345"）
    if ":" in text and text.count(":") == 1 and "." in text:
        text = text.split(":", 1)[0].strip()
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        return None
    if not isinstance(addr, ipaddress.IPv4Address):
        return None
    if not addr.is_global:
        return None
    return str(addr)


def extract_client_ip(request: Request) -> str | None:
    """从代理头与连接信息中提取真实访客公网 IPv4。"""
    headers = request.headers
    # 1. CDN 专用单值头（腾讯云 EdgeOne / Cloudflare / Akamai）
    for header_name in ("eo-connecting-ip", "cf-connecting-ip", "true-client-ip"):
        ip = _parse_public_ipv4(headers.get(header_name))
        if ip:
            return ip

    # 2. X-Forwarded-For 链：从左到右找第一个公网 IPv4
    xff = headers.get("x-forwarded-for") or ""
    if xff:
        for part in xff.split(","):
            ip = _parse_public_ipv4(part)
            if ip:
                return ip

    # 3. X-Real-IP 与直连地址
    for candidate in (headers.get("x-real-ip"), request.client.host if request.client else None):
        ip = _parse_public_ipv4(candidate)
        if ip:
            return ip
    return None


def normalize_amap_city(raw_city: Any, raw_province: Any = None) -> str | None:
    """规整高德 /v3/ip 返回的城市名。

    高德对海外/未知 IP 会返回空数组 `[]` 而非字符串，必须做类型防御；
    去掉末尾「市 / 特别行政区」让提示词与快捷示例更自然（如「杭州市」→「杭州」）。
    """
    text = ""
    if isinstance(raw_city, str) and raw_city.strip():
        text = raw_city.strip()
    elif isinstance(raw_province, str) and raw_province.strip():
        # 部分直辖市/特别行政区偶发 city 为空数组、province 有值
        text = raw_province.strip()
    if not text:
        return None
    for suffix in ("特别行政区", "市"):
        if text.endswith(suffix) and len(text) > len(suffix) + 1:
            text = text[: -len(suffix)]
            break
    return text or None


async def _cache_get(key: str) -> str | None:
    try:
        r = redis_client.get_client()
        return await r.get(key)
    except Exception:
        return None


async def _cache_set(key: str, value: str, ttl: int) -> None:
    try:
        r = redis_client.get_client()
        await r.set(key, value, ex=ttl)
    except Exception:
        pass


async def resolve_city_by_ip(ip: str | None) -> str | None:
    """根据公网 IPv4 查询所在国内城市名；未配置高德 Key、海外 IP 或异常均返回 None。"""
    clean_ip = _parse_public_ipv4(ip)
    if not clean_ip:
        return None

    cache_key = f"{CACHE_PREFIX}{clean_ip}"
    cached = await _cache_get(cache_key)
    if cached is not None:
        return None if cached == _MISS_SENTINEL else cached

    key = get_effective_setting("amap.web_service_key", config.AMAP_WEB_SERVICE_KEY)
    if not key:
        return None

    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(AMAP_IP_URL, params={"key": key, "ip": clean_ip})
            resp.raise_for_status()
            data = resp.json()
        if str(data.get("status")) != "1":
            return None
        city = normalize_amap_city(data.get("city"), data.get("province"))
        if city:
            await _cache_set(cache_key, city, CACHE_TTL_HIT)
            return city
        await _cache_set(cache_key, _MISS_SENTINEL, CACHE_TTL_MISS)
        return None
    except Exception as exc:  # noqa: BLE001
        log.debug(f"[ip_location] 高德 IP 定位跳过 ip={clean_ip}: {type(exc).__name__}")
        return None
