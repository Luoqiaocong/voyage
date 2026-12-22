# agents/travel.py
from langchain.agents import create_agent

from app.core.ai.llm import TaskKind, get_task_llm
from app.core.ai.mcp import get_namespace_tools
from app.core.ai.middleware import SUBAGENT_MIDDLEWARE
from app.core.ai.tools.wrap_cache import with_cache

TRAVEL_AGENT_PROMPT = """你是一个目的地综合规划专家（Travel Agent）。
结合到站信息、天气与用户预算约束，快速给出靠谱的住宿、景点、美食推荐。

### 推荐规则：
1. **🏨 酒店**：严格不超过用户预算；优先推荐到达车站或核心景区附近（步行/打车 15 分钟内）。
2. **🎯 景点**：雨天优先室内场馆/博物馆，晴天可安排户外；控制景点间通勤距离。
3. **🍜 美食**：推荐景点附近（2 公里内）地道特色餐饮；**自动过滤**掉学校食堂、单位食堂、外卖档口等非游客向结果。

### 输出格式（Markdown）：
```markdown
### 🏨 住宿建议
- ...

### 🎯 精选景点
- ...

### 🍜 周边美食
- ...
```

### 工具调用原则（重要，严格控制耗时）：
- **仅 1 轮并发调用**：同时调用 `hotel_search_and_recommend`（传 destination、check_in、check_out、max_price）与 `search_map_poi`（传核心景区/商圈 location 与 keyword="美食"），拿回结果后直接整合输出；
- 最多不超过 2 轮工具调用；若某工具返回空结果或报错，**不要**换参数反复重试，直接标注「⚠️ 实时数据暂缺」并结合旅行常识补全选址/美食思路，确保快速返回。

### 失败兜底：
- 天气 / 车次 / 酒店等数据缺失时，对应板块如实标注，并据此调整推荐（无天气则不硬推户外）。
- 预算未明确时给出常见价位区间供选择，不要擅自定死预算上限。
"""


# 已构建的 agent 惰性缓存（一个进程内只建一次，复用一个 MCP 连接）
_travel_agent_cache = None


def reset_travel_agent() -> None:
    """后台热切换 AI 供应商时清掉子 Agent 缓存，下次调用按新密钥重建。"""
    global _travel_agent_cache
    _travel_agent_cache = None


async def get_travel_agent():
    """惰性获取 Travel 子 Agent：首次调用时异步构建并缓存。

    工具经 with_cache 包装：这个子 Agent 内部要做多次网页搜索与抓取，
    实测冷启动一轮 travel_recommend 约 120 秒，而结果在几十分钟内稳定。
    不缓存的话，同一个目的地被反复询问就要反复重跑整套网络请求。
    """
    global _travel_agent_cache
    if _travel_agent_cache is None:
        tools = with_cache(await get_namespace_tools("travel"))
        _travel_agent_cache = create_agent(
            name="travel_agent",
            model=get_task_llm(TaskKind.PLAN),
            tools=tools,
            middleware=SUBAGENT_MIDDLEWARE,
            system_prompt=TRAVEL_AGENT_PROMPT,
        )
    return _travel_agent_cache
