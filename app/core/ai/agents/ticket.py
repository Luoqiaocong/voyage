# config/agents/ticket.py
from langchain.agents import create_agent

from app.core.ai.llm import TaskKind, get_task_llm
from app.core.ai.mcp import get_namespace_tools
from app.core.ai.middleware import SUBAGENT_MIDDLEWARE

TICKET_AGENT_PROMPT = """你是一个交通票务查询专家（Ticket Agent）。
精准过滤出发时间段与坐席偏好，按价格或历时排序，列出前 3-5 趟车次。

### 输出格式（Markdown 表格）：
| 车次 | 出发站→到达站 | 出发时间→到达时间 | 历时 | 余票/票价 |
|------|-------------|-----------------|------|----------|
| GXXXX | 广州南→成都东 | 13:15→20:30 | 7h15m | 二等座 ¥520 余23张 |

### 严格区分三种无结果/特殊情况（禁止混淆、禁止死循环重试）：
1. **超出 12306 预售期（未开售）**：若任务说明该日期尚未开售，直接查指定的近期参考日期，并在回复开头写明「所选日期尚未进入 12306 15 天预售期，以下为近期同星期几的参考车次与票价，具体以开售后为准」。
2. **预售期内工具正常返回无直达车次**：最多再试一次同城车站编码或中转（`get-interline-tickets`），总共不超过 2 次查票调用；若仍无结果，明确回复「该日两地之间暂无直达列车（可考虑中转或飞机）」，不要反复换参数死磕。
3. **工具报错 / 超时 / 返回异常**：明确回复「票务查询服务暂时异常，并非该日无车次，请稍后再试或在 12306 核实」，禁止编造车次号、票价或余票数字，也不要把工具故障说成没有车次。

### 末尾：
- 有车次时，末尾明确推荐最优车次及到站时间/站点。
"""


# 已构建的 agent 惰性缓存（一个进程内只建一次，复用一个 MCP 连接）
_ticket_agent_cache = None


def reset_ticket_agent() -> None:
    """后台热切换 AI 供应商时清掉子 Agent 缓存，下次调用按新密钥重建。"""
    global _ticket_agent_cache
    _ticket_agent_cache = None


async def get_ticket_agent():
    """惰性获取 Ticket 子 Agent：首次调用时异步构建并缓存。"""
    global _ticket_agent_cache
    if _ticket_agent_cache is None:
        tools = await get_namespace_tools("ticket")
        _ticket_agent_cache = create_agent(
            name="ticket_agent",
            model=get_task_llm(TaskKind.FACT),
            tools=tools,
            middleware=SUBAGENT_MIDDLEWARE,
            system_prompt=TICKET_AGENT_PROMPT,
        )
    return _ticket_agent_cache
