import asyncio
from datetime import date as date_type, datetime, timedelta

from langchain.messages import HumanMessage
from langchain.tools import tool
from langgraph.errors import GraphRecursionError

from app.core.ai.agents.ticket import get_ticket_agent
from app.core.ai.agents.travel import get_travel_agent
from app.core.ai.agents.weather import get_weather_agent
from app.shared.utils import log

#: 子 Agent 单次运行的步数上限（langgraph super-step 计数）。
#:
#: 为什么必须显式设置：langchain 的 create_agent 默认把 recursion_limit
#: 设成 9_999（见 langchain/agents/factory.py），等于没有上限。真实事故里
#: 「珠海 → 澳门」查票的票务子 Agent 因此空转 274 轮，单次问答烧掉约
#: 1380 万 token。这里按各子 Agent 的正常工作量给上限：正常一轮查票约
#: 4-8 个 super-step，12 足够；天气更简单；travel 要做多次搜索/抓取，给宽些。
SUBAGENT_RECURSION_LIMITS = {
    "ticket": 16,
    "weather": 14,
    "travel": 18,
}

#: 子 Agent 单次调用的墙钟超时上限（秒）。
#: 步数上限防无限循环，超时上限防慢速外部 MCP 节点长期阻塞主 Agent 黑盒等待。
SUBAGENT_TIMEOUT_SECONDS = {
    "ticket": 25.0,
    "weather": 25.0,
    "travel": 35.0,
}

#: 12306 预售期天数（含当天共 15 天，即 today + 0 .. today + 14）
PRESALE_MAX_DAYS_AHEAD = 14


def resolve_ticket_query_date(
    date_str: str, today: date_type | None = None
) -> tuple[str, bool, int]:
    """判断查票日期是否超出 12306 15 天预售期。

    超出时返回一个近期（2~8 天内）同星期几的参考日期，避免子 Agent
    去查尚未开售的空白日期反复重试直到撞步数上限。

    Returns:
        (实际查询日期 YYYY-MM-DD, 是否超出预售期, 距今天数)
    """
    try:
        target = date_type.fromisoformat(date_str)
    except ValueError:
        return date_str, False, 0

    base_today = today or datetime.now().date()  # noqa: DTZ005
    delta = (target - base_today).days
    if delta <= PRESALE_MAX_DAYS_AHEAD:
        return date_str, False, delta

    # 选今天后 2~8 天内与目标日期同星期几的一天作为常规时刻/票价参考
    ref_start = base_today + timedelta(days=2)
    weekday_offset = (target.weekday() - ref_start.weekday()) % 7
    ref_date = ref_start + timedelta(days=weekday_offset)
    return ref_date.isoformat(), True, delta


async def _invoke_subagent(agent, prompt: str, *, kind: str, fallback: str) -> str:
    """调用子 Agent，并用步数上限 + 总超时双重兜底。

    超过上限或超时时就地降级为友好文案，而不是继续上抛（上抛会被主 Agent
    重试整条链路，把一次失控放大成多次等待与开销）。
    """
    timeout_s = SUBAGENT_TIMEOUT_SECONDS[kind]
    try:
        response = await asyncio.wait_for(
            agent.ainvoke(
                {"messages": [HumanMessage(content=prompt)]},
                config={"recursion_limit": SUBAGENT_RECURSION_LIMITS[kind]},
            ),
            timeout=timeout_s,
        )
    except GraphRecursionError:
        log.warning(
            f"[{kind}] 子 Agent 超过步数上限 {SUBAGENT_RECURSION_LIMITS[kind]}，已终止"
        )
        return fallback
    except TimeoutError:
        log.warning(
            f"[{kind}] 子 Agent 超过耗时上限 {timeout_s:.0f}s，已终止降级"
        )
        return fallback
    return response["messages"][-1].content


@tool
async def get_today():
    """获取今天的确切日期与当前时间。

    **已不再作为工具暴露给模型**（已从 AGENT_TOOLS 与 tools/__init__ 的导出中移除）。
    当前日期改由 app/core/ai/date_context.py 的中间件直接注入系统提示词：
    日期是服务端每次调用都确切知道的常量，让模型为它跑一次完整的
    「决定调用 → 工具返回 → 组织语言」链路（实测约 3.2 秒）并不划算，
    界面上还会多出一条「获取当前日期」，用户看到会疑惑「这也要查」。

    保留此函数的原因：它仍是一个有用的纯函数（格式化本地日期），
    单独测试与「将来需要改回工具形式」都还用得上。

    返回：今天是 YYYY-MM-DD（星期X），当前时间 HH:MM
    """
    now = datetime.now()  # noqa: DTZ005 - 面向中国用户的本地时间即可
    weekday = "一二三四五六日"[now.weekday()]
    return f"今天是 {now.strftime('%Y-%m-%d')}（星期{weekday}），当前时间 {now.strftime('%H:%M')}"


@tool
async def ticket_schedule(
    origin: str,
    destination: str,
    date: str,
    requirements: str,
) -> str:
    """查询火车票/车次：当用户明确要查出发地与目的地之间的车票、票价、车次、时刻、坐席余票时调用。

    仅在用户明确给出（或能自然推断出）出发地、目的地、日期时使用；缺任一关键信息时请先向用户追问，不要乱猜。

    参数:
        origin: 出发地（如 北京西）
        destination: 目的地（如 西安北）
        date: 出发日期，YYYY-MM-DD
        requirements: 额外约束，如时间段、坐席、排序
    """
    origin, destination, date = origin.strip(), destination.strip(), date.strip()
    if not (origin and destination and date):
        return "ERROR: origin/destination/date 均为必填，请重新调用并补全。"

    agent = await get_ticket_agent()
    query_date, beyond_presale, days_ahead = resolve_ticket_query_date(date)
    if beyond_presale:
        msg = (
            f"用户计划出发日期为 {date}（距今 {days_ahead} 天），已超出 12306 当前 15 天预售期，该日班次尚未开售。\n"
            f"请**不要**查询未开售日期 {date}，而是直接查询近期同星期几（{query_date}）"
            f"从 {origin} 到 {destination} 的车次作为常规时刻与票价参考。细化要求：{requirements}\n"
            f"回复开头必须明确注明：「{date} 尚未进入 12306 预售期（提前 15 天开售），"
            f"以下为近期同星期几（{query_date}）的常规参考班次与票价，具体以开售后为准」。"
        )
    else:
        msg = f"帮我查一下 {date} 从 {origin} 到 {destination} 的车票。细化要求：{requirements}"

    return await _invoke_subagent(
        agent,
        msg,
        kind="ticket",
        fallback="票务查询工具暂时超时或异常（并非该日无车次），请稍后再试或直接在 12306 核实。",
    )


@tool
async def weather_forecast(
    date_range: str,
    destination: str,
) -> str:
    """查询某地某段时间的天气，并给出穿衣与户外建议：当用户明确要查目的地天气、气温、是否适合出行时调用。

    仅在用户明确给出目的地和日期范围时使用；缺信息时先补问。若用户只是闲聊或问常识性天气知识，直接回答即可，不必调用。

    参数:
        date_range: 如 "2026-08-15 到 2026-08-16"
        destination: 如 "西安"
    """
    destination = destination.strip()
    if not destination or not date_range.strip():
        return "ERROR: destination 与 date_range 均为必填。"

    agent = await get_weather_agent()
    msg = f"帮我查一下 {destination} 在 {date_range} 的天气，并给出是否适合户外的建议。"
    return await _invoke_subagent(
        agent,
        msg,
        kind="weather",
        fallback="目的地天气暂时查不到，请稍后再试。",
    )


@tool
async def travel_recommend(
    destination: str,
    weather_summary: str,
    ticket_summary: str,
    hotel_budget: str,
    hotel_dates: str,
    extra_requirements: str,
    mode: str = "full",
) -> str:
    """综合推荐酒店、景点、美食：当用户要「一整套行程/完整攻略/住在哪吃啥玩啥」时才调用。

    这是在已拿到天气与车次信息之后做的综合推荐。若用户只问单个信息（比如只问景点、只问吃），
    不必硬凑整套，可直接基于已有信息回答。

    参数:
        destination: 目的地
        weather_summary: 天气工具返回摘要（尽量原文）
        ticket_summary: 票务工具返回摘要（含到站时间/车站），没有可填空字符串
        hotel_budget: 如 "500元以内"，没有预算信息传空
        hotel_dates: 如 "2026-08-14 入住 2026-08-16 退房"，没有传空
        extra_requirements: 如 "陕菜、商务型、靠近西安北站"，没有传空
        mode: "full"（完整攻略：酒店+景点+美食）或 "brief"（精简要点，用户只要快速建议时用）
    """
    destination = destination.strip()
    if not destination:
        return "ERROR: destination 必填。"

    agent = await get_travel_agent()

    msg = (
        f"目的地：{destination}\n"
        f"天气情况：{weather_summary or '（未提供）'}\n"
        f"车次信息：{ticket_summary or '（未提供）'}\n"
        f"酒店预算：{hotel_budget or '（未明确）'}\n"
        f"入住日期：{hotel_dates or '（未明确）'}\n"
        f"其他要求：{extra_requirements or '（无）'}\n"
        f"输出模式：{'full' if mode == 'full' else 'brief'}\n"
    )
    if mode == "brief":
        msg += "请只输出精简要点（每个维度 1-2 条，不要长篇幅、不要完整攻略框架），突出最推荐的可执行建议。"
    else:
        msg += "请结合以上信息，推荐景点、美食和酒店。"
    return await _invoke_subagent(
        agent,
        msg,
        kind="travel",
        fallback="暂无足够信息生成推荐，请稍后再试。",
    )
