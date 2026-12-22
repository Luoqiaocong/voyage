"""把「通过 IP 识别到的访客所在城市」按请求上下文注入系统提示词（参考默认出发地）。

与 memory_context / date_context 保持同一套 ContextVar + @dynamic_prompt 幂等模式：
- 并发请求天然隔离，不会串用户；
- 仅作「缺省出发地」参考：用户在对话中指定了出发地、或长期记忆里已有常住城市时，
  一律以用户明确提供的为准。
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from langchain.agents.middleware import ModelRequest, dynamic_prompt
from langchain_core.messages import SystemMessage

_SECTION_TITLE = "## 访客参考位置"
_DEPARTURE_CITY_CTX: ContextVar[str] = ContextVar("voyage_departure_city", default="")


def get_departure_city() -> str:
    return _DEPARTURE_CITY_CTX.get()


@contextmanager
def use_departure_city(city: str | None) -> Iterator[None]:
    """在本次对话协程内设置 IP 识别的参考出发城市；退出时自动还原。"""
    token = _DEPARTURE_CITY_CTX.set((city or "").strip())
    try:
        yield
    finally:
        _DEPARTURE_CITY_CTX.reset(token)


def with_departure_city(base_text: str, city: str | None) -> str:
    """把参考出发城市段幂等追加到系统提示词末尾。"""
    text = base_text or ""
    marker = f"\n\n{_SECTION_TITLE}\n"
    if marker in text:
        text = text.split(marker, 1)[0]

    clean_city = (city or "").strip()
    if not clean_city:
        return text

    return (
        f"{text}\n\n"
        f"{_SECTION_TITLE}\n"
        f"系统根据当前网络位置估算访客所在城市约为「{clean_city}」。\n"
        f"仅当用户明确要求规划跨城出行或查询车票、且未提及出发地、长期记忆中也无常住城市时，"
        f"可直接以「{clean_city}」作为默认出发城市开展规划或查票，并在回复中自然说明"
        f"「默认按你当前所在的{clean_city}为你查询，如需更换出发地随时告诉我」。\n"
        f"若用户已指定出发地，或问题与出发地无关（如闲聊、单纯查某地天气、同城本地游玩），请忽略本行且不要提及。"
    )


@dynamic_prompt
def inject_departure_city(request: ModelRequest) -> SystemMessage:
    base = request.system_message
    base_text = ""
    if base is not None:
        content = base.content
        base_text = content if isinstance(content, str) else str(content)
    return SystemMessage(content=with_departure_city(base_text, get_departure_city()))
