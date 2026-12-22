"""LLM 工厂：按配置在 OpenCode Go 与 DeepSeek 官方之间切换（均为 OpenAI 兼容）。

设计要点
--------
- 全平台所有任务共用同一模型，按任务只区分温度；具体模型由 config.LLM_CHANNEL
  决定的通道默认模型给出（也可调用方显式覆盖）；
- 请求头（x-opencode-session / User-Agent）由 opencode.py 在请求发出时注入，
  这里只负责把共享的 httpx 客户端交给 ChatOpenAI；
- 不传 extra_body 的 enable_thinking：那是 DashScope 专有参数，本通道会拒绝。
"""
from enum import StrEnum
from typing import Literal

from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import config
from app.core.business import BusinessCode
from app.core.business.exception import AgentException
from app.shared.runtime_config import ActiveLlmConfig, get_active_llm, get_ai_public_status

from .opencode import build_http_client, build_sync_http_client
from .token import token_counter

# 全局共享的 httpx 客户端：复用连接池，并动态注入 OpenCode Go 必需的会话头。
# 同步客户端仅为满足 ChatOpenAI 的初始化校验（项目内不存在同步调用路径）。
_http_client = build_http_client()
_sync_http_client = build_sync_http_client()


def _resolve_channel() -> tuple[str, str, str]:
    """解析当前生效 AI 供应商的 (base_url, api_key, 默认模型)。

    优先读取后台数据库热配置的激活供应商；未加载数据库时自动回退 .env。
    """
    active = get_active_llm()
    if active is None:
        return "", "", ""
    return active.base_url, active.api_key, active.default_model


def ensure_ai_available() -> ActiveLlmConfig:
    """业务入口守卫：若管理员开启了「没 Token 暂停」或无可用密钥，返回 HTTP 503 + 业务码 40008。"""
    status = get_ai_public_status()
    if not status["available"]:
        raise AgentException(
            BusinessCode.AI_SERVICE_PAUSED,
            msg=status["message"] or BusinessCode.AI_SERVICE_PAUSED.message,
            http_status=503,
        )
    active = get_active_llm()
    assert active is not None
    return active


def get_llm_channel_info() -> dict:
    """返回当前 LLM 通道信息，供管理端健康检查展示（不发起真实调用）。"""
    status = get_ai_public_status()
    active = get_active_llm()
    return {
        "channel": active.slug if active else "none",
        "provider_name": active.name if active else "",
        "protocol": active.protocol if active else "",
        "base_url": active.base_url if active else "",
        "model": active.default_model if active else "",
        "configured": bool(status["available"]),
        "paused": bool(status["paused"]),
        "reason": status["reason"],
    }


class VoyageModel(StrEnum):
    """Voyage 平台支持的模型（OpenCode Go 通道）。"""

    # 全任务统一模型：速度快、成本低、月度额度高
    DEEPSEEK_V4_1_FLASH = "deepseek-v4.1-flash"
    # 同系列备选（仅用于对比/压测，默认路由不使用）
    DEEPSEEK_V4_FLASH = "deepseek-v4-flash"
    DEEPSEEK_FLASH = "deepseek-flash"


class TaskKind(StrEnum):
    """LLM 任务类型：决定温度（调用处仍可覆盖）。"""

    CHAT = "chat"        # 主 Agent：日常对话 / 行程规划
    FACT = "fact"        # 事实查询：票务 / 天气
    EXTRACT = "extract"  # 结构化提取
    TITLE = "title"      # 标题生成
    PLAN = "plan"        # 综合推荐生成


# 各任务默认温度：模型统一，故只需按任务调温度。
# 抽取类要稳定（低温），创作类要发散（高温）。
TASK_TEMPERATURES: dict[TaskKind, float] = {
    TaskKind.CHAT: 0.7,
    TaskKind.FACT: 0.2,
    TaskKind.EXTRACT: 0.1,
    TaskKind.TITLE: 0.3,
    TaskKind.PLAN: 0.6,
}

# 需要关闭「思考模式」的任务。
#
# 原因：
# - EXTRACT：强制 tool_choice，思考模式下会被上游拒绝（400）；
# - FACT / PLAN：车票、天气、酒店美食子 Agent 核心是调工具 + 整理结构化清单，
#   开启深度思考会让每轮工具调用多耗 8-15 秒，极易撞子 Agent 超时上限；
#   关闭思考后主 Agent（CHAT）仍保持完整思考质量，子 Agent 响应提速 2-3 倍。
TASK_REASONING_OFF: frozenset[TaskKind] = frozenset({
    TaskKind.EXTRACT,
    TaskKind.FACT,
    TaskKind.PLAN,
})


def get_task_llm(task: TaskKind, **overrides) -> BaseChatModel:
    """按任务类型获取 LLM：默认温度见 TASK_TEMPERATURES，可用关键字覆盖。"""
    params: dict = {"temperature": TASK_TEMPERATURES[task]}
    active = get_active_llm()
    provider_disable_reasoning = bool(active.disable_reasoning) if active else False
    # 关闭思考的三种情况：任务本身必须关闭（EXTRACT/FACT/PLAN）、全局开关打开、或供应商级开关打开；
    # overrides 最后合并，故调用方仍可显式传 reasoning_effort 覆盖。
    if task in TASK_REASONING_OFF or config.LLM_DISABLE_REASONING or provider_disable_reasoning:
        params["reasoning_effort"] = "none"
    params.update(overrides)
    return get_llm(**params)


def get_llm(
    model: str | VoyageModel | None = None,
    temperature: float = 1.0,
    api_key: str | None = None,
    base_url: str | None = None,
    model_provider: Literal["openai"] | None = None,
    reasoning_effort: str | None = None,
) -> BaseChatModel:
    """统一的 LLM 实例获取工厂函数。

    Args:
        model: 模型 ID；不传时取当前激活供应商的默认模型
        temperature: 采样温度
        api_key / base_url: 显式覆盖通道配置（默认按当前激活供应商解析）
        model_provider: 仅支持 OpenAI 兼容协议（/chat/completions）
        reasoning_effort: 传 "none" 关闭思考模式（强制工具调用场景需要）
    """
    active = get_active_llm()
    channel_base_url, channel_api_key, channel_model = _resolve_channel()

    model_name = str(model) if model is not None else (channel_model or "deepseek-chat")
    resolved_base_url = base_url or channel_base_url or "https://api.deepseek.com"
    # 停机/未配置密钥时给占位串避免启动阶段构造 ChatOpenAI 崩掉；真实对话前由 ensure_ai_available() 拦截
    resolved_api_key = api_key or channel_api_key or "voyage-unconfigured-placeholder"

    # 合并供应商自定义 extra_body 与 reasoning_effort="none"
    merged_extra_body: dict = {}
    if active and active.extra_body:
        merged_extra_body.update(active.extra_body)
    if reasoning_effort == "none":
        merged_extra_body["reasoning_effort"] = "none"

    init_kwargs: dict = {
        "model": model_name,
        "model_provider": model_provider or "openai",
        "api_key": resolved_api_key,
        "base_url": resolved_base_url,
        "temperature": temperature,
        "reasoning_effort": reasoning_effort,
        "extra_body": merged_extra_body or None,
        "callbacks": [token_counter],          # Token 用量统计回调
        "http_async_client": _http_client,
        "http_client": _sync_http_client,
        "http_socket_options": (),             # 禁用自带传输层，交由自定义客户端控制
    }
    if active and active.extra_headers:
        init_kwargs["default_headers"] = dict(active.extra_headers)

    return init_chat_model(**init_kwargs)


async def close_http_client() -> None:
    """释放共享 httpx 客户端（FastAPI 关闭钩子中调用）。"""
    if not _http_client.is_closed:
        await _http_client.aclose()
    if not _sync_http_client.is_closed:
        _sync_http_client.close()
