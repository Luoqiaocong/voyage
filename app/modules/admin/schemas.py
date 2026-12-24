"""管理端请求/响应模型。"""
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, field_serializer

from app.shared.utils import to_local_display


class AdminUserItem(BaseModel):
    """用户列表项。"""

    id: Annotated[int, Field(description="用户ID（管理端为便于排障直接返回真实 ID）")]
    email: Annotated[str, Field(description="邮箱")]
    username: Annotated[str | None, Field(description="昵称")] = None
    avatar: Annotated[str | None, Field(description="头像文件名")] = None
    # 三个角色：super_admin（超级管理员，可读写）/ admin（普通管理员，只读）/
    # user（普通用户）。前端据此显示不同底色并决定是否渲染操作按钮。
    role: Annotated[str, Field(description="角色：user / admin / super_admin")]
    is_active: Annotated[bool, Field(description="账号是否启用")]
    created_at: Annotated[datetime, Field(description="注册时间")]

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        """统一转成本地时区字符串再下发。

        原先这里声明为 Any 且没有序列化器，于是**原始 UTC 时间**直接落到
        前端 —— 用户看到的注册时间比实际早 8 小时，格式还是
        `2026-09-19T05:16:53.742467+00:00` 这种带微秒与时区偏移的串。

        会话 / 行程 / 分享 / 记忆四个模块的 schema 早就用了
        to_local_display()，唯独管理端漏了 —— 属于遗漏而非有意区别。
        """
        return to_local_display(v)

    model_config = {"from_attributes": True}


class AdminUserDetail(AdminUserItem):
    """用户详情：附带使用量统计。"""

    conversation_count: Annotated[int, Field(description="会话数")] = 0
    itinerary_count: Annotated[int, Field(description="行程数")] = 0


class AdminUserPage(BaseModel):
    """用户分页结果。"""

    total: Annotated[int, Field(description="符合条件的总数")]
    page: Annotated[int, Field(description="当前页码，从 1 开始")]
    page_size: Annotated[int, Field(description="每页条数")]
    items: Annotated[list[AdminUserItem], Field(description="当前页数据")]


class RoleUpdateRequest(BaseModel):
    """修改用户角色（仅超级管理员可调用）。"""

    role: Annotated[
        str,
        Field(description="目标角色：user（普通用户）/ admin（普通管理员，只读）/ super_admin（超级管理员）"),
    ]


class StatusUpdateRequest(BaseModel):
    """修改用户启用状态。"""

    is_active: Annotated[bool, Field(description="true=启用，false=禁用")]


class ModelUsageItem(BaseModel):
    """单模型用量。"""

    model: Annotated[str, Field(description="模型 ID")]
    input_tokens: Annotated[int, Field(description="输入 token")]
    output_tokens: Annotated[int, Field(description="输出 token")]
    total_tokens: Annotated[int, Field(description="总 token")]
    calls: Annotated[int, Field(description="调用次数")]


class CostEstimate(BaseModel):
    """成本估算结果（默认按人民币 CNY 计价）。"""

    estimated_cny: Annotated[float, Field(description="估算费用（人民币）")] = 0.0
    estimated_usd: Annotated[float, Field(description="估算费用折合美元（兼容字段）")] = 0.0
    currency: Annotated[str, Field(description="币种")] = "CNY"
    unpriced_models: Annotated[list[str], Field(description="未配置单价、未计入金额的模型")] = []


class DashboardSummary(BaseModel):
    """看板概览。"""

    today: Annotated[str, Field(description="统计日期（本地时区）")]
    today_tokens: Annotated[int, Field(description="今日消耗 token 总数")]
    today_calls: Annotated[int, Field(description="今日 LLM 调用次数")]
    new_users_today: Annotated[int, Field(description="今日新增用户")]
    active_users_today: Annotated[int, Field(description="今日活跃用户（产生过会话）")]
    total_users: Annotated[int, Field(description="累计用户")]
    total_conversations: Annotated[int, Field(description="累计会话")]
    total_itineraries: Annotated[int, Field(description="累计行程")]
    today_cost: Annotated[CostEstimate, Field(description="今日成本估算")]
    #: 昨日同口径数据，供指标卡展示「较昨日」涨跌。
    #: 放在概览里而不是让前端自己算：趋势接口只覆盖有限天数，
    #: 且卡片要的是「今日 vs 昨日」两个点，单独查更直接。
    yesterday_tokens: Annotated[int, Field(description="昨日消耗 token 总数")] = 0
    new_users_yesterday: Annotated[int, Field(description="昨日新增用户")] = 0


class HealthReport(BaseModel):
    """系统健康报告。"""

    redis_ok: Annotated[bool, Field(description="Redis 是否可用")]
    redis_detail: Annotated[str, Field(description="Redis 版本或错误信息")]
    database_ok: Annotated[bool, Field(description="数据库是否可用")]
    database_detail: Annotated[str, Field(description="数据库信息或错误信息")]
    llm_channel_configured: Annotated[bool, Field(description="LLM 通道配置是否完整")]
    llm_model: Annotated[str, Field(description="当前使用的模型")]
    llm_detail: Annotated[str, Field(description="通道说明（不实际发起调用以免消耗额度）")]


class AuditLogItem(BaseModel):
    """审计日志项。"""

    id: Annotated[int, Field(description="主键")]
    operator_id: Annotated[int, Field(description="操作者用户ID")]
    operator_email: Annotated[str, Field(description="操作者邮箱")]
    action: Annotated[str, Field(description="动作标识")]
    target_type: Annotated[str, Field(description="目标类型")]
    target_id: Annotated[str, Field(description="目标标识")]
    detail: Annotated[str | None, Field(description="变更明细（JSON）")] = None
    ip: Annotated[str | None, Field(description="来源 IP")] = None
    created_at: Annotated[datetime, Field(description="操作时间")]

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        """同 AdminUserItem：转本地时区，避免展示 UTC 造成 8 小时偏差。"""
        return to_local_display(v)

    model_config = {"from_attributes": True}


class AuditLogPage(BaseModel):
    """审计日志分页结果。"""

    total: Annotated[int, Field(description="总数")]
    page: Annotated[int, Field(description="当前页码")]
    page_size: Annotated[int, Field(description="每页条数")]
    items: Annotated[list[AuditLogItem], Field(description="当前页数据")]


class ConversationStats(BaseModel):
    """会话洞察（仅聚合数据，不含任何用户内容）。"""

    total_conversations: Annotated[int, Field(description="会话总数")]
    total_messages: Annotated[int, Field(description="消息总数（会话消息数之和）")]
    avg_messages_per_conversation: Annotated[float, Field(description="平均每会话消息数")]
    top_active_users: Annotated[list[dict], Field(description="会话数最多的用户")]


# ==================== 密钥与 AI 配置管理 ====================
class LlmProviderCreateRequest(BaseModel):
    """新增 AI 供应商（支持 DeepSeek / OpenCode / 任意 OpenAI 兼容协议）。"""

    name: Annotated[str, Field(min_length=1, max_length=128, description="显示名称")]
    slug: Annotated[str | None, Field(default=None, max_length=64, description="唯一标识（留空自动生成）")] = None
    protocol: Annotated[
        str,
        Field(default="openai_compatible", description="协议类型：opencode / deepseek / openai_compatible"),
    ] = "openai_compatible"
    base_url: Annotated[str, Field(min_length=1, max_length=500, description="接口 Base URL")]
    api_key: Annotated[str, Field(default="", max_length=1000, description="API Key（加密落库）")] = ""
    default_model: Annotated[str, Field(min_length=1, max_length=128, description="默认模型 ID")]
    extra_models: Annotated[str | None, Field(default=None, max_length=2000, description="备选模型（逗号/换行分隔）")] = None
    extra_headers_json: Annotated[str | None, Field(default=None, max_length=4000, description="额外请求头 JSON 对象")] = None
    extra_body_json: Annotated[str | None, Field(default=None, max_length=4000, description="额外请求体字段 JSON 对象")] = None
    disable_reasoning: Annotated[bool, Field(default=False, description="是否强制关闭思考模式")] = False
    is_enabled: Annotated[bool, Field(default=True, description="是否启用")] = True
    activate: Annotated[bool, Field(default=False, description="创建后立即设为当前生效通道")] = False
    note: Annotated[str | None, Field(default=None, max_length=500, description="备注")] = None


class LlmProviderUpdateRequest(BaseModel):
    """编辑 AI 供应商；api_key 为 null 时保留原密文，clear_api_key=true 时清空。"""

    name: Annotated[str | None, Field(default=None, min_length=1, max_length=128)] = None
    protocol: Annotated[str | None, Field(default=None)] = None
    base_url: Annotated[str | None, Field(default=None, max_length=500)] = None
    api_key: Annotated[str | None, Field(default=None, max_length=1000)] = None
    clear_api_key: Annotated[bool, Field(default=False)] = False
    default_model: Annotated[str | None, Field(default=None, max_length=128)] = None
    extra_models: Annotated[str | None, Field(default=None, max_length=2000)] = None
    extra_headers_json: Annotated[str | None, Field(default=None, max_length=4000)] = None
    extra_body_json: Annotated[str | None, Field(default=None, max_length=4000)] = None
    disable_reasoning: Annotated[bool | None, Field(default=None)] = None
    is_enabled: Annotated[bool | None, Field(default=None)] = None
    note: Annotated[str | None, Field(default=None, max_length=500)] = None


class AiStatusUpdateRequest(BaseModel):
    """更新 AI 服务暂停开关与「没 Token」调侃公告文案。"""

    paused: Annotated[bool | None, Field(default=None, description="true=开启暂停公告模式")] = None
    message: Annotated[str | None, Field(default=None, max_length=500, description="对话页展示的调侃提示文案")] = None


class IntegrationSettingsUpdateRequest(BaseModel):
    """批量更新第三方集成密钥（高德 / OAuth / 邮件）。"""

    values: Annotated[
        dict[str, str],
        Field(default_factory=dict, description="key -> 新值；敏感项传空串表示不修改（清空请走 clear_keys）"),
    ] = Field(default_factory=dict)
    clear_keys: Annotated[
        list[str],
        Field(default_factory=list, description="需要删除数据库覆盖项的键名列表（恢复为 .env 兜底或空）"),
    ] = Field(default_factory=list)
