"""高德 POI 补齐单元测试：全程 mock，不真调高德。"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.modules.itinerary.amap import enrich_plan, haversine_km, pick_poi, should_enrich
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
             "lng": 116.397, "lat": 39.908},
        ],
    }],
    "tips": [],
}


def test_old_plan_without_coords_validates():
    plan = ItineraryPlan.model_validate(PLAN)
    assert plan.daily_plans[0].activities[0].lng is None


def test_should_enrich_skips():
    acts = PLAN["daily_plans"][0]["activities"]
    assert should_enrich(acts[0]) is True
    assert should_enrich(acts[1]) is False  # rest
    assert should_enrich(acts[2]) is False  # 泛词
    assert should_enrich(acts[3]) is False  # 已有坐标


def test_pick_poi_distance_filter():
    center = (116.407, 39.904)  # 北京
    far = [{"id": "x", "location": "121.47,31.23", "address": "上海某地"}]
    near = [{"id": "y", "location": "116.397,39.916", "address": "景山前街4号"}]
    assert pick_poi(far, center) is None
    got = pick_poi(far + near, center)
    assert got and got["poi_id"] == "y" and got["lng"] == 116.397
    assert haversine_km(116.407, 39.904, 121.47, 31.23) > 80


def test_enrich_plan_mock():
    calls = []

    async def fake_search(name, dest):
        calls.append((name, dest))
        return {"lng": 116.397, "lat": 39.916, "address": "景山前街4号", "poi_id": "B000A83UIN"}

    new_plan, filled = asyncio.run(enrich_plan(PLAN, search=fake_search))
    assert filled == 1
    assert calls == [("故宫博物院", "北京")]
    act = new_plan["daily_plans"][0]["activities"][0]
    assert act["lng"] == 116.397 and act["poi_id"] == "B000A83UIN"
    # 原 plan 不被修改
    assert "lng" not in PLAN["daily_plans"][0]["activities"][0]
    # 补齐后仍能过 schema 校验
    ItineraryPlan.model_validate(new_plan)


if __name__ == "__main__":
    test_old_plan_without_coords_validates()
    test_should_enrich_skips()
    test_pick_poi_distance_filter()
    test_enrich_plan_mock()
    print("amap enrich: 4 通过 / 0 失败")
