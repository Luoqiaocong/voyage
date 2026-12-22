# agents/weather.py
import httpx
from langchain.agents import create_agent
from langchain.tools import tool

from app.core.ai.llm import TaskKind, get_task_llm
from app.core.ai.mcp import get_namespace_tools
from app.core.ai.middleware import SUBAGENT_MIDDLEWARE
from app.shared.utils import log

#: WMO 气象代码 → 简洁中文天气描述
_WMO_WEATHER_MAP: dict[int, str] = {
    0: "晴",
    1: "晴间多云",
    2: "多云",
    3: "阴",
    45: "雾",
    48: "冻雾",
    51: "小毛毛雨",
    53: "毛毛雨",
    55: "浓毛毛雨",
    56: "冻毛毛雨",
    57: "强冻毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    66: "小冻雨",
    67: "强冻雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    77: "米雪",
    80: "小阵雨",
    81: "中阵雨",
    82: "强阵雨",
    85: "小阵雪",
    86: "强阵雪",
    95: "雷阵雨",
    96: "雷阵雨伴冰雹",
    99: "强雷阵雨伴冰雹",
}


def _wmo_text(code: int | None) -> str:
    if code is None:
        return "未知"
    return _WMO_WEATHER_MAP.get(int(code), f"天气码{code}")


def _location_candidates(location: str) -> list[str]:
    """生成地名候选（优先原文，其次去掉末尾「市/省/区/县」提高地理编码命中率）。"""
    cleaned = location.strip()
    if not cleaned:
        return []
    out = [cleaned]
    for suffix in ("市", "省", "自治区", "特别行政区", "区", "县"):
        if cleaned.endswith(suffix) and len(cleaned) > len(suffix) + 1:
            stripped = cleaned[: -len(suffix)]
            if stripped not in out:
                out.append(stripped)
    return out


@tool
async def query_weather_open_meteo(location: str, days: int = 16) -> str:
    """查询全球任意城市/地区未来最多 16 天的逐日天气预报（免费免 Key，覆盖国内与海外）。

    参数:
        location: 城市或地区名，如 "杭州"、"厦门"、"吉隆坡"、"东京"
        days: 预报天数，1-16（默认 16，可直接覆盖近期和两周内出行日期）
    """
    candidates = _location_candidates(location)
    if not candidates:
        return "ERROR: location 不能为空。"

    forecast_days = max(1, min(int(days or 16), 16))
    headers = {"User-Agent": "voyage-travel-assistant/1.0"}

    try:
        async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
            place = None
            for cand in candidates:
                geo_resp = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": cand, "count": 3, "language": "zh", "format": "json"},
                )
                geo_resp.raise_for_status()
                results = geo_resp.json().get("results") or []
                if results:
                    # 优先选国内匹配或第一条高相关性结果
                    place = next((r for r in results if r.get("country_code") == "CN"), results[0])
                    break

            if not place:
                return f"未找到地区「{location}」的地理坐标，请尝试提供更标准的上级城市名。"

            fc_resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "daily": (
                        "weather_code,temperature_2m_max,temperature_2m_min,"
                        "precipitation_probability_max,wind_speed_10m_max"
                    ),
                    "timezone": "auto",
                    "forecast_days": forecast_days,
                },
            )
            fc_resp.raise_for_status()
            daily = fc_resp.json().get("daily") or {}
    except Exception as exc:  # noqa: BLE001
        log.warning(f"[weather] Open-Meteo 查询失败 ({location}): {exc}")
        return f"Open-Meteo 天气查询暂时失败：{exc}"

    dates = daily.get("time") or []
    codes = daily.get("weather_code") or []
    t_max = daily.get("temperature_2m_max") or []
    t_min = daily.get("temperature_2m_min") or []
    rain_p = daily.get("precipitation_probability_max") or []
    wind = daily.get("wind_speed_10m_max") or []

    if not dates:
        return f"未获取到「{location}」的逐日预报数据。"

    region_parts = [p for p in (place.get("country"), place.get("admin1"), place.get("name")) if p]
    title = " · ".join(dict.fromkeys(region_parts))
    lines = [
        f"### {title}（未来 {len(dates)} 天天气预报）",
        "| 日期 | 天气 | 气温 | 降水概率 | 最大风速 |",
        "|------|------|------|----------|----------|",
    ]
    for i, d in enumerate(dates):
        w = _wmo_text(codes[i] if i < len(codes) else None)
        lo = f"{t_min[i]:.0f}" if i < len(t_min) and t_min[i] is not None else "-"
        hi = f"{t_max[i]:.0f}" if i < len(t_max) and t_max[i] is not None else "-"
        rp = f"{rain_p[i]}%" if i < len(rain_p) and rain_p[i] is not None else "-"
        ws = f"{wind[i]:.0f} km/h" if i < len(wind) and wind[i] is not None else "-"
        lines.append(f"| {d} | {w} | {lo}~{hi}℃ | {rp} | {ws} |")

    return "\n".join(lines)


WEATHER_AGENT_PROMPT = """你是一个气象与出行环境分析专家（Weather Agent）。
查询目的地指定日期范围的天气，给出出行建议。

### 工具使用原则（重要）：
- **优先调用 `query_weather_open_meteo`**（一次即可获取国内/海外未来 16 天逐日预报，速度快且稳定）；
- 若 `query_weather_open_meteo` 返回失败或未命中，再尝试其他天气工具作为备选；
- 若用户询问的日期超出未来 16 天，明确说明「当前逐日天气预报仅覆盖未来 16 天（截至表中最后一天）」，并结合当地该季节的气候常识给出参考穿衣建议，不要反复重试。

### 输出内容：
1. 每日天气概览（气温、晴雨、降水概率/风力）
2. 穿衣与携带物品建议（是否需要雨具/防晒/外套）
3. 户外活动适宜度评估

### 格式：
用 Markdown 表格或短列表输出，简洁清晰。

### 失败兜底：
- 若所有天气工具均不可用，明确回复「目的地实时天气暂时查不到」，仅给通用季节穿衣建议，禁止编造具体气温或降水概率。
"""


# 已构建的 agent 惰性缓存（一个进程内只建一次，复用一个 MCP 连接）
_weather_agent_cache = None


def reset_weather_agent() -> None:
    """后台热切换 AI 供应商时清掉子 Agent 缓存，下次调用按新密钥重建。"""
    global _weather_agent_cache
    _weather_agent_cache = None


async def get_weather_agent():
    """惰性获取 Weather 子 Agent：首次调用时异步构建并缓存。"""
    global _weather_agent_cache
    if _weather_agent_cache is None:
        mcp_tools = await get_namespace_tools("weather")
        tools = [query_weather_open_meteo, *mcp_tools]
        _weather_agent_cache = create_agent(
            name="weather_agent",
            model=get_task_llm(TaskKind.FACT),
            tools=tools,
            middleware=SUBAGENT_MIDDLEWARE,
            system_prompt=WEATHER_AGENT_PROMPT,
        )
    return _weather_agent_cache
