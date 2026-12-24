from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class VoyageConfig(BaseSettings):
    # ---------- LLM 通道选择 ----------
    # 可选 "opencode"（默认，OpenCode Go）/ "deepseek"（DeepSeek 官方，OpenAI 兼容）。
    # 该开关同时决定 get_llm() 使用的 base_url、api_key 与默认模型，
    # 使同一套业务代码可以在两个网关之间切换，无需改动调用方。
    LLM_CHANNEL: str = "opencode"

    # ---------- MCP 工具开关 ----------
    # DuckDuckGo 在国内服务器无法直连，开启后 travel 子 Agent 每次调搜索都会反复超时拖慢几十秒；
    # 默认关闭（保留国内可直连的酒店/美食 MCP），海外部署可设 ENABLE_DUCKDUCKGO_MCP=true 开启。
    ENABLE_DUCKDUCKGO_MCP: bool = False
    # AI_Go_Hotel_MCP 包含 12 个拆分细粒度工具，与一键式 hotel-recommend 高度重叠，
    # 易导致 travel 子 Agent 多轮调用触发 45s 超时；默认关闭，仅保留精简高速的酒店/美食工具。
    ENABLE_AIGO_HOTEL_MCP: bool = False

    # ---------- 思考模式开关 ----------
    # True = 所有任务关闭思考（reasoning_effort="none"）。
    # 关闭后模型不再产出 reasoning_content，首字延迟更低、也省 reasoning token；
    # 关闭思考是**全局强制**的，仍可被调用方显式传入的 reasoning_effort 覆盖。
    # 说明：EXTRACT（结构化提取）因强制 tool_choice 必须关闭思考，不受此开关影响。
    LLM_DISABLE_REASONING: bool = False

    # ---------- 模型配置 ----------
    # 全任务统一使用该模型（OpenCode Go 通道）：速度快、成本低、月度额度高
    OPENCODE_LLM_MODEL: str = "deepseek-v4.1-flash"

    # ---------- OpenCode Go（唯一 LLM 通道，OpenAI 兼容）----------
    # 注意：该网关强制要求每个请求携带 x-opencode-session 头，
    # 缺失会直接返回 400 MissingSessionID；CLIENT_USER_AGENT 用于自报客户端身份，
    # 避免被网关按通用 SDK 流量限流。
    #
    # 这里**没有多通道配置**：早先曾保留 DashScope / DeepSeek 官方 / 阿里云
    # 三组参数，但代码从未读取过它们（全项目零引用），其中两个还被声明为
    # 必填项 —— 结果是「不填这些用不到的密钥就无法启动」。
    # 已全部移除。若要恢复多通道或降级能力，需连同调用层一起实现，
    # 只加配置项没有意义。
    OPENCODE_GO_URL: str
    OPENCODE_API_KEY: str
    OPENCODE_DEFAULT_SESSION: str = "voyage-anonymous"
    CLIENT_USER_AGENT: str = "voyage-travel-assistant/1.0"
    APP_TIMEZONE: str = "Asia/Shanghai"

    # ---------- DeepSeek 官方通道（通过 LLM_CHANNEL=deepseek 启用）----------
    # 启用后 get_llm() 会读取这里的 base_url / api_key，并把默认模型切到
    # DEEPSEEK_LLM_MODEL_FLASH。未启用时这些配置不参与调用。
    # 为什么默认给空串而不是像原先那样声明为必填：
    # 必填项不填就无法启动，而默认通道并不使用它们 —— 等于用一把
    # 用不到的钥匙把门锁上。给空默认值后，未配置也能正常启动。
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    # 官方通道的模型名。注意与 OpenCode 通道的 deepseek-v4.1-flash 不是同一个
    # 模型，工具调用能力未必等价，切换前需要单独验证。
    DEEPSEEK_LLM_MODEL_FLASH: str = "deepseek-flash"
    DEEPSEEK_LLM_MODEL_PRO: str = "deepseek-v4-pro"

    # ---------- 管理端：模型单价（每百万 token）----------
    # 看板成本估算统一按人民币（CNY）输出。
    # 任意包含 "deepseek"（不区分大小写）的模型未命中精确单价表时，
    # 自动按 DeepSeek Flash 官方标准（高峰）价兜底：输入 2 元 / 百万，输出 8 元 / 百万
    # （空闲时段半价 ¥1/¥4，缓存命中更低；按标准价估算偏保守不低估）。
    DEEPSEEK_DEFAULT_PRICING_CNY: dict[str, float] = {
        "input": 2.0,
        "output": 8.0,
    }

    # 以人民币报价的精确模型单价（每百万 token，优先级高于美元表与兜底价）
    MODEL_PRICING_CNY: dict[str, dict[str, float]] = {}

    # 以美元报价的模型单价（每百万 token，估算时按 CNY_PER_USD 折算为人民币）
    MODEL_PRICING: dict[str, dict[str, float]] = {}

    # 人民币兑美元汇率：用于将 MODEL_PRICING 折算为人民币，以及保留 estimated_usd 兼容字段。
    CNY_PER_USD: float = 7.2

    # ---------- 管理端：用量落库与看板 ----------
    USAGE_FLUSH_INTERVAL_SECONDS: int = 60   # 后台把 Redis 增量落库的周期（秒）
    USAGE_DAYS_TREND_DEFAULT: int = 7        # 趋势图默认天数
    USAGE_DAYS_TREND_MAX: int = 90           # 趋势图允许的最大天数（防滥用）
    ADMIN_PAGE_SIZE_DEFAULT: int = 20        # 管理端分页默认每页条数
    ADMIN_PAGE_SIZE_MAX: int = 100           # 管理端分页每页上限

    # ---------- 行程分享 ----------
    # 生成完整分享链接时使用的对外基址（前端域名）。
    # 分享接口返回的 url 由它 + /share/{token} 拼成，便于前端直接复制。
    # 部署到服务器时务必改成实际可访问的地址，否则分享出去的链接点不开。
    SHARE_BASE_URL: str = "http://localhost:5173"

    # ---------- 第三方 OAuth 登录（可选，按需配置对应凭据即启用）----------
    LINUXDO_CLIENT_ID: str = ""
    LINUXDO_CLIENT_SECRET: str = ""
    LINUXDO_REDIRECT_URI: str = "https://v.hiseven.cn/api/v1/auth/linuxdo/callback"

    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_REDIRECT_URI: str = "https://v.hiseven.cn/api/v1/auth/github/callback"

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "https://v.hiseven.cn/api/v1/auth/google/callback"

    # 后端专用 OAuth 验票中转（例如自建 Cloudflare Worker 白名单接口）。
    # 仅用于服务器向三方换 token / 拉 userinfo，不影响浏览器直连官方授权页；留空则直连。
    OAUTH_RELAY_URL: str = ""
    OAUTH_RELAY_SECRET: str = ""

    # ---------- 高德地图（可选，未配置则 enrich-map 返回 503）----------
    # Web 服务 Key：后端调 POI 搜索，只放服务器 .env。
    AMAP_WEB_SERVICE_KEY: str = ""
    # JS API 安全密钥：由入口层 Caddy 的 /_AMapService/ 代理拼接
    # （见 deploy/Caddyfile），不进前端代码；此处仅登记变量名，
    # 实际值填在服务器 .env 供 Caddy 进程读取。
    AMAP_SECURITY_JS_CODE: str = ""

    # ---------- 跨域 ----------
    # 留空 = 允许所有来源（开发便利）。生产环境应显式列出前端域名。
    # 同源部署（nginx 把 /api 反代到后端）时无需配置此项。
    ALLOWED_ORIGINS: list[str] = []

    # ---------- JWT / 安全（密钥类必须由 .env / 环境变量提供，不设默认值）----------
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    HASH_SALT: str
    
    LOG_LEVEL: str = "INFO"
    LOG_TO_FILE: bool = False  # 是否输出到文件
    LOG_SAVE_PATH: str = "logs"  # 日志存放文件夹名
    
    RESEND_API_KEY: str
    MAIL_FROM_NAME:str  = "Voyage" 
    MAIL_FROM_ADDRESS:str = "noreply@v.hiseven.cn"

    # ---------- 邮件 SMTP（默认 Resend；切换供应商时只需改这几项）----------
    SMTP_HOST: str = "smtp.resend.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = "resend"
    
    # ---------- Redis ----------
    # 连接**只由 REDIS_URL 决定**（见 shared/redis/client.py 的 from_url）。
    #
    # 下面三项是早先按 host/port/db 分项配置时留下的，代码从未读取它们
    # （client.py 里对应的三行是注释掉的旧实现）。其中 REDIS_HOST 还被声明为
    # 必填 —— 又是一处「不填一把用不到的钥匙就无法启动」。
    #
    # 保留这三项是为了兼容既有 .env / docker-compose（那边仍在注入它们），
    # 但全部给默认值、不再必填。它们**不影响实际连接**：
    # 想换 Redis 实例请改 REDIS_URL。
    REDIS_URL: str
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 7

    # ---------- 数据库 ----------
    # 主用 PostgreSQL：postgresql+asyncpg://user:pwd@host:5432/dbname
    # 留空则回退到 SQLite（data/exports/app.db），便于本地开发与单元测试。
    # 部署时建议用环境变量注入，而不是写进 .env 文件。
    DATABASE_URL: str = ""
    # langgraph checkpointer 用的连接串（psycopg 驱动，非 asyncpg）。
    # 留空则由 DATABASE_URL 推导；两者驱动不同，故允许单独覆盖。
    CHECKPOINT_DATABASE_URL: str = ""
    

    model_config = SettingsConfigDict(
        env_file=ENV_PATH,
        env_file_encoding="utf-8",
        case_sensitive=False,
        # 忽略 .env / 环境变量里未声明的键。
        #
        # 必须显式设置：pydantic-settings v2 对 BaseSettings 的默认值是
        # **extra="forbid"**，也就是说 .env 里多出一个键就会抛
        # ValidationError 让整个应用起不来 —— 实测确认过。
        #
        # 为什么这是错的默认行为（对我们而言）：
        #   · 部署机上往往沿用旧版 .env，删掉/重命名配置项后旧键仍在，
        #     结果服务直接无法启动，而报错发生在配置加载阶段，
        #     排查成本高、表现还像「代码坏了」
        #   · 环境变量是共享空间，别的工具注入的变量也会被算作「多余输入」
        # 配置项改名或下线时，旧 .env 应当继续可用（多余键被忽略），
        # 而不是把服务锁死。
        extra="ignore",
    )


config = VoyageConfig()  # type: ignore

if __name__ == "__main__":
    print(config.model_dump_json(indent=2))