"""基于 Redis 的解耦流式对话中心（支持切页 / 刷新不打断 + 蓝绿多实例共享）。

设计原则：
  1. 后台独立执行：POST /conversations/{id}/messages 触发后台 asyncio.Task，
     使用独立的 AsyncSessionLocal，与 HTTP 连接生命周期完全解耦；
     客户端切页、刷新、断网都不会杀死正在跑的 LangGraph 生成。
  2. Redis 共享缓冲：所有流式事件（text / tool_call / tool_result / reasoning /
     title / error / done）顺序 RPUSH 到 Redis List `conv:events:{cid}`，
     运行元数据存于 Hash `conv:run:{cid}`（TTL 600s 自动清理）。
     任意订阅者（包括刷新后重连、或蓝绿切换后落到另一台实例的订阅者）
     都能从 index=0 回放已生成的片段并无缝接着流式消费。
  3. 显式停止：仅当用户主动点击「停止」调用 POST /conversations/{id}/cancel 时，
     才写 Redis 取消标记并取消本地 Task，避免误杀。
  4. 优雅排空：应用关闭前（lifespan）调用 drain() 等待在跑任务自然落库收尾。
"""
from __future__ import annotations

import asyncio
import json
import secrets
import time
from typing import AsyncGenerator

from app.core.ai.location_context import use_departure_city
from app.shared.db import AsyncSessionLocal
from app.shared.ip_location import resolve_city_by_ip
from app.shared.redis import redis_client
from app.shared.utils import log

from .gateway import ConversationGateway
from .repo import ConversationRepo
from .service import ConversationService

RUN_TTL_ACTIVE = 600
RUN_TTL_FINISHED = 30
CANCEL_TTL = 120
POLL_INTERVAL_SECONDS = 0.08
MAX_SUBSCRIBE_SECONDS = 620.0


def _run_key(cid: str) -> str:
    return f"conv:run:{cid}"


def _events_key(cid: str) -> str:
    return f"conv:events:{cid}"


def _cancel_key(cid: str) -> str:
    return f"conv:cancel:{cid}"


class ConversationStreamHub:
    """管理本进程内活跃的后台生成任务，并通过 Redis 对外暴露跨实例状态与事件流。"""

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}

    async def get_active_run(self, conversation_id: str) -> dict | None:
        """若该会话当前仍在生成中，返回其运行状态；否则返回 None。"""
        r = redis_client.get_client()
        raw = await r.hgetall(_run_key(conversation_id))
        if not raw:
            return None
        status = raw.get("status", "")
        if status != "running":
            return None
        return {
            "run_id": raw.get("run_id", ""),
            "status": status,
            "user_message": raw.get("user_message", ""),
        }

    async def start_generation(
        self,
        conversation_id: str,
        user_id: int,
        message: str,
        *,
        client_ip: str | None = None,
    ) -> str:
        """启动一次解耦的后台生成；若该会话已在运行中则直接复用当前 run_id（防并发重发）。"""
        r = redis_client.get_client()
        existing = await self.get_active_run(conversation_id)
        if existing:
            return existing["run_id"]

        run_id = secrets.token_hex(8)
        pipe = r.pipeline()
        pipe.delete(_events_key(conversation_id))
        pipe.delete(_cancel_key(conversation_id))
        pipe.hset(
            _run_key(conversation_id),
            mapping={
                "run_id": run_id,
                "status": "running",
                "user_message": message,
                "started_at": str(int(time.time())),
            },
        )
        pipe.expire(_run_key(conversation_id), RUN_TTL_ACTIVE)
        await pipe.execute()

        task = asyncio.create_task(
            self._run_background(conversation_id, user_id, message, run_id, client_ip=client_ip),
            name=f"conv-stream-{conversation_id}",
        )
        self._tasks[conversation_id] = task

        def _cleanup(t: asyncio.Task) -> None:
            if self._tasks.get(conversation_id) is t:
                self._tasks.pop(conversation_id, None)

        task.add_done_callback(_cleanup)
        return run_id

    async def _push_event(self, conversation_id: str, payload: dict) -> None:
        r = redis_client.get_client()
        ek = _events_key(conversation_id)
        await r.rpush(ek, json.dumps(payload, ensure_ascii=False))
        await r.expire(ek, RUN_TTL_ACTIVE)

    async def _finish_run(
        self, conversation_id: str, final_status: str, *, cancelled: bool = False
    ) -> None:
        r = redis_client.get_client()
        done_event: dict = {"type": "done"}
        if cancelled:
            done_event["cancelled"] = True
        ek = _events_key(conversation_id)
        rk = _run_key(conversation_id)
        pipe = r.pipeline()
        pipe.rpush(ek, json.dumps(done_event, ensure_ascii=False))
        pipe.expire(ek, RUN_TTL_FINISHED)
        pipe.hset(rk, "status", final_status)
        pipe.expire(rk, RUN_TTL_FINISHED)
        pipe.delete(_cancel_key(conversation_id))
        await pipe.execute()

    async def _run_background(
        self,
        conversation_id: str,
        user_id: int,
        message: str,
        run_id: str,
        *,
        client_ip: str | None = None,
    ) -> None:
        """独立后台协程：自建 DB 会话跑完生成、标题写入与记忆提炼。"""
        r = redis_client.get_client()
        try:
            departure_city = await resolve_city_by_ip(client_ip)
            with use_departure_city(departure_city):
                async with AsyncSessionLocal() as db:
                    service = ConversationService(
                        gateway=ConversationGateway(db=db),
                        repo=ConversationRepo(db=db),
                        db=db,
                    )
                    async for chunk in service.send_message(message, conversation_id, user_id):
                        # 跨实例取消检查（兼容蓝绿切换或任意节点收到 cancel）
                        if await r.exists(_cancel_key(conversation_id)):
                            raise asyncio.CancelledError()
                        await self._push_event(conversation_id, chunk)
            await self._finish_run(conversation_id, "done")
        except asyncio.CancelledError:
            log.info(f"[stream_hub] cancelled conv={conversation_id} run={run_id}")
            try:
                await self._finish_run(conversation_id, "cancelled", cancelled=True)
            except Exception as exc:
                log.warning(f"[stream_hub] finish cancelled failed: {exc}")
        except Exception as exc:
            log.error(f"[stream_hub] background run failed conv={conversation_id}: {exc}")
            try:
                await self._push_event(
                    conversation_id,
                    {"type": "error", "content": "AI 服务暂时不可用，请稍后重试"},
                )
                await self._finish_run(conversation_id, "error")
            except Exception as finish_exc:
                log.warning(f"[stream_hub] finish error failed: {finish_exc}")

    async def subscribe(
        self, conversation_id: str, start_index: int = 0
    ) -> AsyncGenerator[dict, None]:
        """订阅某会话的事件流：先回放已缓存片段，再实时消费直到 done。

        HTTP 客户端断开时仅本生成器退出，绝不取消后台生成任务。
        """
        r = redis_client.get_client()
        idx = max(0, start_index)
        deadline = time.monotonic() + MAX_SUBSCRIBE_SECONDS

        while time.monotonic() < deadline:
            raw_items = await r.lrange(_events_key(conversation_id), idx, -1)
            if raw_items:
                for raw in raw_items:
                    idx += 1
                    try:
                        evt = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    yield evt
                    if evt.get("type") == "done":
                        return
                continue

            # 当前没有新事件：检查运行状态，若已结束或不存在则退出
            run_info = await r.hgetall(_run_key(conversation_id))
            if not run_info or run_info.get("status") != "running":
                # 最后再扫一次，防竞态漏掉刚写入的尾巴事件
                tail = await r.lrange(_events_key(conversation_id), idx, -1)
                for raw in tail:
                    try:
                        evt = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    yield evt
                    if evt.get("type") == "done":
                        return
                yield {"type": "done"}
                return

            await asyncio.sleep(POLL_INTERVAL_SECONDS)

        yield {"type": "done"}

    async def cancel_generation(self, conversation_id: str) -> None:
        """用户主动点击「停止生成」时取消后台任务（本机直杀 + Redis 跨实例广播）。"""
        r = redis_client.get_client()
        await r.set(_cancel_key(conversation_id), "1", ex=CANCEL_TTL)
        task = self._tasks.get(conversation_id)
        if task and not task.done():
            task.cancel()

    async def drain(self, timeout: float = 55.0) -> None:
        """优雅停机（蓝绿切换排空）：等待本进程内在跑的后台生成自然完成。"""
        pending = [t for t in self._tasks.values() if not t.done()]
        if not pending:
            return
        log.info(f"[stream_hub] draining {len(pending)} active generation task(s) (timeout={timeout}s)...")
        done, still = await asyncio.wait(pending, timeout=timeout)
        if still:
            log.warning(f"[stream_hub] {len(still)} task(s) exceeded drain timeout, cancelling...")
            for t in still:
                t.cancel()
            await asyncio.gather(*still, return_exceptions=True)


stream_hub = ConversationStreamHub()
