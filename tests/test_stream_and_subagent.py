"""子 Agent 步数/超时兜底与 Redis 解耦流式对话中心单元测试。"""
import asyncio
import json
import os
import sys

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
sys.path.insert(0, ".")

from app.core.ai.tools import travel_tools
from app.modules.conversation.stream_hub import ConversationStreamHub


class _FakePipeline:
    def __init__(self, store: "_FakeRedis"):
        self._store = store
        self._ops: list[tuple] = []

    def delete(self, key: str):
        self._ops.append(("delete", key))
        return self

    def hset(self, key: str, field_or_mapping=None, value=None, *, mapping=None):
        self._ops.append(("hset", key, field_or_mapping, value, mapping))
        return self

    def expire(self, key: str, ttl: int):
        self._ops.append(("expire", key, ttl))
        return self

    def rpush(self, key: str, val: str):
        self._ops.append(("rpush", key, val))
        return self

    async def execute(self):
        for op in self._ops:
            name = op[0]
            if name == "delete":
                await self._store.delete(op[1])
            elif name == "hset":
                await self._store.hset(op[1], op[2], op[3], mapping=op[4])
            elif name == "expire":
                await self._store.expire(op[1], op[2])
            elif name == "rpush":
                await self._store.rpush(op[1], op[2])
        self._ops.clear()
        return []


class _FakeRedis:
    """最小内存 Redis 替身：验证事件回放、断线续接与显式取消。"""

    def __init__(self):
        self.hashes: dict[str, dict[str, str]] = {}
        self.lists: dict[str, list[str]] = {}
        self.kv: dict[str, str] = {}

    def pipeline(self):
        return _FakePipeline(self)

    async def delete(self, key: str):
        self.hashes.pop(key, None)
        self.lists.pop(key, None)
        self.kv.pop(key, None)

    async def hset(self, key: str, field_or_mapping=None, value=None, *, mapping=None):
        h = self.hashes.setdefault(key, {})
        if mapping:
            h.update({str(k): str(v) for k, v in mapping.items()})
        elif isinstance(field_or_mapping, dict):
            h.update({str(k): str(v) for k, v in field_or_mapping.items()})
        elif field_or_mapping is not None:
            h[str(field_or_mapping)] = str(value)

    async def hgetall(self, key: str) -> dict[str, str]:
        return dict(self.hashes.get(key, {}))

    async def rpush(self, key: str, val: str):
        self.lists.setdefault(key, []).append(val)

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        items = self.lists.get(key, [])
        if end == -1:
            return items[start:]
        return items[start : end + 1]

    async def set(self, key: str, val: str, ex: int | None = None):
        self.kv[key] = val

    async def exists(self, key: str) -> int:
        return 1 if key in self.kv else 0

    async def expire(self, key: str, ttl: int):
        return True


def test_subagent_timeout_degrades_gracefully():
    """慢速子 Agent 超过超时上限时应优雅降级为 fallback 文案，不抛异常卡死。"""

    class _SlowAgent:
        async def ainvoke(self, *args, **kwargs):
            await asyncio.sleep(5)
            return {"messages": []}

    orig = travel_tools.SUBAGENT_TIMEOUT_SECONDS["travel"]
    travel_tools.SUBAGENT_TIMEOUT_SECONDS["travel"] = 0.05
    try:
        res = asyncio.run(
            travel_tools._invoke_subagent(
                _SlowAgent(),
                "杭州两日游",
                kind="travel",
                fallback="超时降级文案",
            )
        )
        assert res == "超时降级文案"
    finally:
        travel_tools.SUBAGENT_TIMEOUT_SECONDS["travel"] = orig


def test_travel_recursion_limit_is_bounded():
    assert travel_tools.SUBAGENT_RECURSION_LIMITS["travel"] <= 20
    assert travel_tools.SUBAGENT_TIMEOUT_SECONDS["travel"] <= 60


def test_ticket_presale_date_resolution():
    """15 天预售期内原样查询；超出 15 天自动映射到 2~8 天内同星期几参考日。"""
    from datetime import date

    today = date(2026, 12, 21)  # 周一

    # 第 15 天（含当天，delta=14）仍在预售期内
    q, beyond, delta = travel_tools.resolve_ticket_query_date("2027-01-04", today=today)
    assert (q, beyond, delta) == ("2027-01-04", False, 14)

    # 春节远期（2027-02-09 周二，delta=50）应映射到 2~8 天内最近的周二（2026-12-29）
    q2, beyond2, delta2 = travel_tools.resolve_ticket_query_date("2027-02-09", today=today)
    assert beyond2 is True
    assert delta2 == 50
    ref = date.fromisoformat(q2)
    assert 2 <= (ref - today).days <= 8
    assert ref.weekday() == date(2027, 2, 9).weekday()

    # 非标准日期格式不抛异常，原样返回
    q3, beyond3, _ = travel_tools.resolve_ticket_query_date("下周五", today=today)
    assert (q3, beyond3) == ("下周五", False)


def test_subagent_reasoning_off_and_aigo_disabled_by_default():
    from app.config import config
    from app.core.ai.llm import TASK_REASONING_OFF, TaskKind

    assert TaskKind.FACT in TASK_REASONING_OFF
    assert TaskKind.PLAN in TASK_REASONING_OFF
    assert TaskKind.CHAT not in TASK_REASONING_OFF
    assert config.ENABLE_AIGO_HOTEL_MCP is False


def test_weather_open_meteo_helpers_and_limits():
    from app.core.ai.agents.weather import _location_candidates, _wmo_text

    assert _wmo_text(0) == "晴"
    assert _wmo_text(61) == "小雨"
    assert _location_candidates("杭州市") == ["杭州市", "杭州"]
    assert travel_tools.SUBAGENT_RECURSION_LIMITS["weather"] >= 12
    assert travel_tools.SUBAGENT_RECURSION_LIMITS["ticket"] >= 14


def test_stream_hub_disconnect_does_not_abort_and_reconnect_replays():
    """订阅者断开（模拟切页/刷新）不影响后台完成，重新订阅可完整回放全部片段。"""
    import app.modules.conversation.stream_hub as hub_mod

    fake_redis = _FakeRedis()
    orig_get_client = hub_mod.redis_client.get_client
    hub_mod.redis_client.get_client = lambda: fake_redis

    class _FakeService:
        def __init__(self, **kwargs):
            pass

        async def send_message(self, message, cid, uid):
            yield {"type": "text", "content": "第一段"}
            await asyncio.sleep(0.12)
            yield {"type": "text", "content": "第二段"}
            yield {"type": "title", "content": "杭州周末游"}

    class _FakeSessionCtx:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *args):
            return False

    orig_service = hub_mod.ConversationService
    orig_session = hub_mod.AsyncSessionLocal
    orig_gateway = hub_mod.ConversationGateway
    orig_repo = hub_mod.ConversationRepo

    hub_mod.ConversationService = _FakeService
    hub_mod.AsyncSessionLocal = lambda: _FakeSessionCtx()
    hub_mod.ConversationGateway = lambda db: object()
    hub_mod.ConversationRepo = lambda db: object()

    async def run():
        hub = ConversationStreamHub()
        cid = "conv_demo_01"
        await hub.start_generation(cid, 1, "帮我规划杭州")

        # 第一个订阅者只收到第一段就断开（模拟用户刷新/切页）
        first_seen = []
        gen1 = hub.subscribe(cid)
        evt = await anext(gen1)
        first_seen.append(evt)
        await gen1.aclose()
        assert first_seen == [{"type": "text", "content": "第一段"}]

        # 后台任务仍在跑，新订阅者重连后应完整收到 第一段 + 第二段 + title + done
        replayed = []
        async for item in hub.subscribe(cid):
            replayed.append(item)

        texts = [e["content"] for e in replayed if e.get("type") == "text"]
        assert texts == ["第一段", "第二段"]
        assert any(e.get("type") == "title" and e.get("content") == "杭州周末游" for e in replayed)
        assert replayed[-1].get("type") == "done"

    try:
        asyncio.run(run())
    finally:
        hub_mod.redis_client.get_client = orig_get_client
        hub_mod.ConversationService = orig_service
        hub_mod.AsyncSessionLocal = orig_session
        hub_mod.ConversationGateway = orig_gateway
        hub_mod.ConversationRepo = orig_repo
