"""高德 POI 补齐单元测试：全程 mock，不真调高德。"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.modules.itinerary.amap import (
    enrich_plan,
    extract_photo_url,
    haversine_km,
    normalize_photo_url,
    pick_poi,
    should_enrich,
)
from app.modules.itinerary.schemas import ItineraryPlan

PLAN = {
    "destination": "北京",
    "days": 1,
    "daily_plans": [{
        "day_no": 1, "theme": "故宫一日", "summary": "逛故宫",
        "activities": [
            {"time_slot": "morning", "kind": "attraction", "name": "故宫博物院",
             "description": "看太和殿", "duration_hours": 3, "cost": 60},
            {"time_slot": "afternoon", "kind": "rest", "name": "回酒店午休",
             "description": "休息", "duration_hours": 1, "cost": 0},
            {"time_slot": "evening", "kind": "restaurant", "name": "老城区随便逛逛",
             "description": "觅食", "duration_hours": 1, "cost": 50},
            {"time_slot": "evening", "kind": "attraction", "name": "天安门广场",
             "description": "看降旗", "duration_hours": 1, "cost": 0,
             "lng": 116.397, "lat": 39.908, "photo_url": ""},
            {"time_slot": "morning", "kind": "transport", "name": "北京南站",
             "description": "高铁抵达", "duration_hours": 1, "cost": 0,
             "lng": 116.379, "lat": 39.865},
        ],
    }],
    "tips": [],
}


def test_old_plan_without_coords_validates():
    plan = ItineraryPlan.model_validate(PLAN)
    assert plan.daily_plans[0].activities[0].lng is None
    assert plan.daily_plans[0].activities[0].photo_url is None


def test_should_enrich_skips():
    acts = PLAN["daily_plans"][0]["activities"]
    assert should_enrich(acts[0]) is True   # 缺坐标也缺图
    assert should_enrich(acts[1]) is False  # rest
    assert should_enrich(acts[2]) is False  # 泛词
    assert should_enrich(acts[3]) is False  # 已有坐标且 photo_url="" 已查过
    assert should_enrich(acts[4]) is False  # transport 已有坐标，不需要实景图
    # 老行程已有坐标但未查过实景图的景点，应触发一次补图
    old_with_coords_only = {
        "time_slot": "afternoon", "kind": "attraction", "name": "颐和园",
        "description": "逛园林", "lng": 116.275, "lat": 39.999,
    }
    assert should_enrich(old_with_coords_only) is True


def test_pick_poi_distance_and_photo():
    center = (116.407, 39.904)  # 北京
    far = [{"id": "x", "location": "121.47,31.23", "address": "上海某地"}]
    near = [{
        "id": "y",
        "location": "116.397,39.916",
        "address": "景山前街4号",
        "photos": [{"title": "午门", "url": "http://store.is.autonavi.com/showpic/abc123"}],
    }]
    assert pick_poi(far, center) is None
    got = pick_poi(far + near, center)
    assert got and got["poi_id"] == "y" and got["lng"] == 116.397
    assert got["photo_url"] == "https://store.is.autonavi.com/showpic/abc123"
    assert extract_photo_url({"photos": []}) == ""
    assert normalize_photo_url("javascript:alert(1)") is None
    assert haversine_km(116.407, 39.904, 121.47, 31.23) > 80


def test_enrich_plan_mock():
    calls = []

    async def fake_search(name, dest):
        calls.append((name, dest))
        return {
            "lng": 116.397,
            "lat": 39.916,
            "address": "景山前街4号",
            "poi_id": "B000A83UIN",
            "photo_url": "http://store.is.autonavi.com/showpic/gugong",
        }

    new_plan, filled = asyncio.run(enrich_plan(PLAN, search=fake_search))
    assert filled == 1
    assert calls == [("故宫博物院", "北京")]
    act = new_plan["daily_plans"][0]["activities"][0]
    assert act["lng"] == 116.397 and act["poi_id"] == "B000A83UIN"
    assert act["photo_url"] == "https://store.is.autonavi.com/showpic/gugong"
    # 原 plan 不被修改
    assert "lng" not in PLAN["daily_plans"][0]["activities"][0]
    # 补齐后仍能过 schema 校验
    ItineraryPlan.model_validate(new_plan)


def test_enrich_transport_no_photo_and_old_plan_backfill():
    plan = {
        "destination": "杭州",
        "days": 1,
        "daily_plans": [{
            "day_no": 1, "theme": "西湖", "summary": "逛西湖",
            "activities": [
                {"time_slot": "morning", "kind": "transport", "name": "杭州东站",
                 "description": "高铁到达", "duration_hours": 1, "cost": 65},
                {"time_slot": "afternoon", "kind": "attraction", "name": "西泠印社",
                 "description": "百年印社", "duration_hours": 1, "cost": 0,
                 "lng": 120.145, "lat": 30.251},
                {"time_slot": "evening", "kind": "restaurant", "name": "楼外楼",
                 "description": "杭帮菜", "duration_hours": 1.5, "cost": 120},
            ],
        }],
        "tips": [],
    }

    async def fake_search(name, dest):
        if name == "楼外楼":
            return None  # 模拟查无匹配 POI
        return {
            "lng": 120.213, "lat": 30.291, "address": "测试地址", "poi_id": "P1",
            "photo_url": "https://store.is.autonavi.com/showpic/xiling",
        }

    new_plan, filled = asyncio.run(enrich_plan(plan, search=fake_search))
    assert filled == 3
    acts = new_plan["daily_plans"][0]["activities"]
    # 交通只补坐标，不写实景图
    assert acts[0]["lng"] == 120.213 and acts[0].get("photo_url") is None
    # 老行程保留原有坐标，仅补齐实景图
    assert acts[1]["lng"] == 120.145 and acts[1]["photo_url"] == "https://store.is.autonavi.com/showpic/xiling"
    # 查无匹配 POI 的美食写空串防重复请求
    assert acts[2]["photo_url"] == ""
    # 第二次调用应全部跳过，0 补齐
    _, filled_again = asyncio.run(enrich_plan(new_plan, search=fake_search))
    assert filled_again == 0
    ItineraryPlan.model_validate(new_plan)


if __name__ == "__main__":
    test_old_plan_without_coords_validates()
    test_should_enrich_skips()
    test_pick_poi_distance_and_photo()
    test_enrich_plan_mock()
    test_enrich_transport_no_photo_and_old_plan_backfill()
    print("amap enrich: 5 通过 / 0 失败")
