"""高德 IP 自动识别出发城市与动态提示词注入单元测试。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.ai.location_context import (
    get_departure_city,
    use_departure_city,
    with_departure_city,
)
from app.shared.ip_location import (
    _parse_public_ipv4,
    extract_client_ip,
    normalize_amap_city,
    resolve_city_by_ip,
)


def _fake_request(headers: dict[str, str], host: str = "127.0.0.1"):
    lowered = {k.lower(): v for k, v in headers.items()}
    return SimpleNamespace(headers=lowered, client=SimpleNamespace(host=host))


def test_extract_client_ip_priority_and_filters():
    # EdgeOne CDN 单值头优先
    req1 = _fake_request(
        {
            "EO-Connecting-IP": "114.247.50.2",
            "X-Forwarded-For": "10.0.0.1, 223.5.5.5",
        },
        host="172.18.0.5",
    )
    assert extract_client_ip(req1) == "114.247.50.2"

    # X-Forwarded-For 自动跳过内网/私有 IP，取第一个公网 IPv4
    req2 = _fake_request({"X-Forwarded-For": "192.168.1.2, 10.0.0.8, 120.24.16.88, 172.18.0.2"})
    assert extract_client_ip(req2) == "120.24.16.88"

    # 纯内网/回环/IPv6 返回 None（不白调高德）
    assert extract_client_ip(_fake_request({}, host="127.0.0.1")) is None
    assert extract_client_ip(_fake_request({"X-Forwarded-For": "172.18.0.3, ::1"})) is None
    assert _parse_public_ipv4("2001:4860:4860::8888") is None


def test_normalize_amap_city():
    assert normalize_amap_city("杭州市") == "杭州"
    assert normalize_amap_city("北京市") == "北京"
    assert normalize_amap_city("香港特别行政区") == "香港"
    # 高德对海外 IP 会返回空数组 []
    assert normalize_amap_city([], []) is None
    assert normalize_amap_city([], "北京市") == "北京"
    assert normalize_amap_city("") is None


def test_departure_city_prompt_context_and_idempotency():
    base = "你是 Voyage 旅行顾问。"
    assert with_departure_city(base, None) == base

    once = with_departure_city(base, "深圳")
    assert "访客参考位置" in once
    assert "深圳" in once
    # 幂等：重复追加不会出现两段
    twice = with_departure_city(once, "深圳")
    assert twice == once

    # ContextVar 自动还原
    assert get_departure_city() == ""
    with use_departure_city("杭州"):
        assert get_departure_city() == "杭州"
    assert get_departure_city() == ""


@pytest.mark.asyncio
async def test_resolve_city_by_ip_uses_cache_and_amap(monkeypatch):
    mem_cache: dict[str, str] = {}

    async def fake_get(k: str):
        return mem_cache.get(k)

    async def fake_set(k: str, v: str, ttl: int):
        mem_cache[k] = v

    calls = 0

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "1", "province": "浙江省", "city": "杭州市"}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            nonlocal calls
            calls += 1
            return FakeResp()

    monkeypatch.setattr("app.shared.ip_location._cache_get", fake_get)
    monkeypatch.setattr("app.shared.ip_location._cache_set", fake_set)
    monkeypatch.setattr("app.shared.ip_location.get_effective_setting", lambda k, fb="": "fake-amap-key")
    monkeypatch.setattr("app.shared.ip_location.httpx.AsyncClient", FakeClient)

    # 首次走高德并落 24h 缓存
    assert await resolve_city_by_ip("114.247.50.2") == "杭州"
    assert calls == 1
    # 第二次直接命中 Redis 缓存，0 高德调用
    assert await resolve_city_by_ip("114.247.50.2") == "杭州"
    assert calls == 1
    # 内网 IP 直接跳过
    assert await resolve_city_by_ip("127.0.0.1") is None
    assert calls == 1
