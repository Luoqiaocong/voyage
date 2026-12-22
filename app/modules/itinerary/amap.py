"""高德 POI 定位：把行程活动名称补齐为真实 GCJ-02 坐标并写回 JSONB 缓存。

设计要点：
- 绝不让大模型猜经纬度，坐标只来自高德 POI 搜索 v5。
- region=目的地 + city_limit=true 限定城市，再用「离城市中心超 80km 丢弃」
  兜底，防止跨省误定位把地图视野拉成全国缩略图。
- kind=rest 与泛词（随便逛逛/自由活动等）跳过，不浪费配额也不标错点。
- 已有坐标的活动直接跳过：补齐是一次性的，之后读库 0 调用。
- 未配置 AMAP_WEB_SERVICE_KEY 时抛 503，前端静默降级为无地图。
"""
from __future__ import annotations

import asyncio
import math
import re
from typing import Any, Awaitable, Callable

import httpx
from fastapi import HTTPException

from app.config import config
from app.shared.runtime_config import get_effective_setting

POI_SEARCH_URL = "https://restapi.amap.com/v5/place/text"
GEOCODE_URL = "https://restapi.amap.com/v3/geocode/geo"
MAX_DISTANCE_KM = 80.0
# 仅这三类活动展示高德实景图；交通/休整改由前端用语义符号卡片呈现，避免高铁贴景点图。
PHOTO_KINDS = frozenset({"attraction", "restaurant", "hotel"})
_SEARCH_ERROR = object()

# 泛词：不是具体地点，搜了也只会标到莫名其妙的地方。
_GENERIC_WORDS = (
    "随便逛", "自由活动", "老城区", "市区", "周边", "附近", "酒店休息",
    "回酒店", "午休", "休息", "待定", "未定", "自由行", "逛街",
)


def is_generic_name(name: str) -> bool:
    text = (name or "").strip()
    if len(text) < 2:
        return True
    return any(w in text for w in _GENERIC_WORDS)


def normalize_photo_url(raw: Any) -> str | None:
    """规范化高德实景图 URL：只接受 http(s)，统一升级 https 避免页面混合内容拦截。"""
    if not isinstance(raw, str):
        return None
    url = raw.strip()
    if url.startswith("http://"):
        return "https://" + url[len("http://"):]
    if url.startswith("https://"):
        return url
    return None


def extract_photo_url(poi: dict[str, Any]) -> str:
    """从高德 POI photos 字段挑第一张有效实景图；无图返回空串作为已查询标记。"""
    photos = poi.get("photos")
    if not isinstance(photos, list):
        return ""
    for item in photos:
        if not isinstance(item, dict):
            continue
        url = normalize_photo_url(item.get("url"))
        if url:
            return url
    return ""


def should_enrich(activity: dict[str, Any]) -> bool:
    """该活动是否需要高德补齐：缺坐标，或（景点/美食/住宿）尚未查过实景图。"""
    if activity.get("kind") == "rest":
        return False
    if is_generic_name(str(activity.get("name") or "")):
        return False
    missing_coords = activity.get("lng") is None or activity.get("lat") is None
    missing_photo = activity.get("kind") in PHOTO_KINDS and activity.get("photo_url") is None
    return missing_coords or missing_photo


def haversine_km(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_location(location: str) -> tuple[float, float] | None:
    """高德 location 字段格式 "lng,lat"。"""
    try:
        lng_s, lat_s = str(location).split(",", 1)
        return float(lng_s), float(lat_s)
    except (ValueError, AttributeError):
        return None


def pick_poi(pois: list[dict], center: tuple[float, float] | None) -> dict | None:
    """从 POI 结果里挑第一个坐标合法且离城市中心不超 80km 的，顺带提取实景图。"""
    for poi in pois or []:
        loc = parse_location(poi.get("location") or "")
        if loc is None:
            continue
        if center is not None and haversine_km(loc[0], loc[1], center[0], center[1]) > MAX_DISTANCE_KM:
            continue
        return {
            "lng": loc[0],
            "lat": loc[1],
            "address": (poi.get("address") or None) if isinstance(poi.get("address"), str) else None,
            "poi_id": poi.get("id") or None,
            "photo_url": extract_photo_url(poi),
        }
    return None


async def _get_json(client: httpx.AsyncClient, url: str, params: dict) -> dict:
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


async def fetch_city_center(
    client: httpx.AsyncClient, key: str, destination: str
) -> tuple[float, float] | None:
    """地理编码拿目的地城市中心，用于 80km 误定位过滤。失败返回 None（不过滤）。"""
    try:
        data = await _get_json(client, GEOCODE_URL, {"key": key, "address": destination})
        geocodes = data.get("geocodes") or []
        if geocodes:
            return parse_location(geocodes[0].get("location") or "")
    except Exception:
        return None
    return None


async def search_poi(
    client: httpx.AsyncClient, key: str, name: str, destination: str,
    center: tuple[float, float] | None,
) -> dict | None:
    data = await _get_json(client, POI_SEARCH_URL, {
        "key": key,
        "keywords": name,
        "region": destination,
        "city_limit": "true",
        "page_size": 5,
        "show_fields": "photos",
    })
    if str(data.get("status")) != "1":
        return None
    return pick_poi(data.get("pois") or [], center)


# 可注入的搜索函数签名，方便单元测试 mock，不真调高德。
SearchFn = Callable[[str, str], Awaitable[dict | None]]


async def enrich_plan(plan: dict[str, Any], search: SearchFn | None = None) -> tuple[dict, int]:
    """补齐 plan 里所有缺坐标的活动，返回 (新 plan, 补齐数量)。

    search 为 None 时用真实高德接口（需配置 AMAP_WEB_SERVICE_KEY）。
    不修改传入的 dict（深拷贝活动层级），调用方负责落库。
    """
    destination = str(plan.get("destination") or "").strip()
    targets: list[dict] = []

    def collect(act: Any) -> dict | None:
        if isinstance(act, dict) and should_enrich(act):
            copy = dict(act)
            targets.append(copy)
            return copy
        return dict(act) if isinstance(act, dict) else act

    new_plan = dict(plan)
    if isinstance(plan.get("accommodation"), dict):
        new_plan["accommodation"] = collect(plan["accommodation"])
    new_days = []
    for day in plan.get("daily_plans") or []:
        if not isinstance(day, dict):
            new_days.append(day)
            continue
        new_day = dict(day)
        new_day["activities"] = [collect(a) for a in day.get("activities") or []]
        new_days.append(new_day)
    new_plan["daily_plans"] = new_days

    if not targets:
        return new_plan, 0

    if search is None:
        key = get_effective_setting("amap.web_service_key", config.AMAP_WEB_SERVICE_KEY)
        if not key:
            raise HTTPException(status_code=503, detail="高德地图未配置")
        async with httpx.AsyncClient(timeout=10) as client:
            center = await fetch_city_center(client, key, destination)
            # 高德个人免费版 POI 搜索 QPS 上限为 3，限制并发并平滑节奏防 CUQPS_HAS_EXCEEDED_THE_LIMIT
            sem = asyncio.Semaphore(2)

            async def _search(name: str, dest: str) -> Any:
                async with sem:
                    try:
                        return await search_poi(client, key, name, dest, center)
                    except Exception:
                        return _SEARCH_ERROR
                    finally:
                        await asyncio.sleep(0.38)

            results = await asyncio.gather(
                *[_search(str(t.get("name") or ""), destination) for t in targets]
            )
    else:
        results = await asyncio.gather(
            *[search(str(t.get("name") or ""), destination) for t in targets]
        )

    filled = 0
    for target, result in zip(targets, results):
        if result is _SEARCH_ERROR:
            continue
        wants_photo = target.get("kind") in PHOTO_KINDS
        if isinstance(result, dict):
            changed = False
            for field in ("lng", "lat", "address", "poi_id"):
                if result.get(field) is not None and target.get(field) is None:
                    target[field] = result[field]
                    changed = True
            if wants_photo and target.get("photo_url") is None:
                target["photo_url"] = normalize_photo_url(result.get("photo_url")) or ""
                changed = True
            if changed:
                filled += 1
        elif result is None and wants_photo and target.get("photo_url") is None:
            # 高德明确查无匹配 POI：写空串落库，避免后续打开页面反复请求高德
            target["photo_url"] = ""
            filled += 1
    return new_plan, filled
