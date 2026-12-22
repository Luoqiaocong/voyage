<div align="center">

# 🌏 Voyage AI — 智能旅行规划平台

**说一句话，得到一份可执行、可核验、带互动地图路书与实景配图的旅行日程**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-v.hiseven.cn-2563eb?style=flat-square&logo=googlechrome&logoColor=white)](https://v.hiseven.cn)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3-42B883?style=flat-square&logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Docker](https://img.shields.io/badge/Docker-Blue--Green-2496ED?style=flat-square&logo=docker&logoColor=white)](./deploy/blue-green/README.md)

[🌐 在线体验](https://v.hiseven.cn) · [✨ 功能亮点](#-核心能力一览) · [🚀 快速部署](#-快速开始) · [🛠️ 后台与密钥中心](#%EF%B8%8F-管理后台与密钥中心)

</div>

---

## 📸 界面预览（线上真实截图）

### 首页实景 · 空气感半透明悬浮导航
![Voyage AI 首页实景](docs/screenshots/home-hero.png)

### 智能对话规划 · 实时车次比选与灵动岛导航
![Voyage AI 智能对话规划](docs/screenshots/chat.png)

### 互动地图路书 · 多日分色路线与一键导航
![Voyage AI 高德互动地图路书](docs/screenshots/itinerary-map.png)

### 结构化行程详情 · 真实 POI 实景图与三栏总览
![Voyage AI 行程详情与实景时间线](docs/screenshots/itinerary-timeline.png)

### 移动端自适应体验
<div align="center">
  <img src="docs/screenshots/mobile-home.png" alt="Voyage AI 手机端实景" width="320" />
</div>

---

## 📌 这是什么

Voyage AI 是一个**对话式多 Agent 智能旅行规划平台**。用自然语言描述想去哪、玩几天、预算多少，系统会自动调用真实数据工具核查车次、天气与目的地信息，最终生成一份**按天分时段排布、带高德互动地图路书、支持在线编辑与公开分享**的可执行行程。

与「通用聊天机器人」的区别在于四点：

- **数据是查来的，不是编的** —— 12306 实时车次票价、目的地天气与景点攻略全部实时工具查询，多方案横向比选。
- **结果能落到互动路书里** —— 对话方案可一键提取为结构化行程，自动补全高德 POI 坐标与实景图，按天着色生成互动地图路线，一键唤起导航。
- **它会越来越懂你** —— 基于 IP 自动识别参考出发城市，并结合透明可控的长期记忆沉淀你的出行习惯、常住地与节奏偏好。
- **生产级可运维** —— 内置数据库加密密钥库（免 SSH 改 `.env`）、AI 没 Token 温馨打烊硬熔断、蓝绿零中断发布与全端响应式体验。

---

## ✨ 核心能力一览

### 🗣️ 智能多 Agent 对话规划

- **流式输出 & 后台续接**：SSE 流式呈现 + 服务端后台任务托管，切页面或刷新不断线，返回自动续接进度。
- **透明执行时间线**：每一步工具调用（查车次、查天气、查攻略）状态与结果清晰可见，告别黑盒等待。
- **自动识别出发城市**：基于高德 `/v3/ip` + 24h Redis 缓存自动识别出发地，推荐更贴合本地的默认提问与出发方案（无需浏览器定位授权弹窗）。
- **舒适长文阅读交互**：向上翻阅方案时底部输入框自动收缩为迷你胶囊，对话页与行程页导航栏自动收起为「灵动岛」胶囊，释放最大阅读空间。
- **语音输入与上下文追问**：支持语音描述需求，根据当前对话动态推荐下一步快捷追问。

### 🗺️ 结构化行程 · 高德互动地图路书 · 实景配图

- **一键提取与完整编辑**：将多轮对话结果沉淀为按天/时段组织的结构化行程，支持在线增删改活动、交通、住宿、预算与提醒。
- **高德互动地图路书**：按天分配独立色系绘制路线轨迹与编号气泡，支持按天筛选联动、点击定位点、一键跳转高德导航；前端安全密钥走同源 Nginx 代理，不暴露明文密钥。
- **真实 POI 实景图 + 语义图标兜底**：自动拉取高德 POI 真实照片并升级 HTTPS，无图或加载失败时平滑降级为高颜值语义 Emoji 卡片（交通与休息时段保持清爽无误配）。
- **多格式导出 & 协作分享**：支持 **PDF（打印友好版）**、**Markdown**、**日历文件（`.ics`）** 导出；支持生成加密/免密公开分享链接，访客免登录即可查看完整行程与地图路书。

### 👤 账号体系与长期记忆

- **多元认证**：邮箱验证码注册/登录/找回密码 + **LINUX DO / GitHub / Google** 三方 OAuth 登录（首登支持无痛补绑真实邮箱与安全密码）。
- **透明可控的长期记忆**：AI 自动沉淀你的偏好与常住地，个人中心随时查看、编辑、停用或删除每一条记忆。

### 🌓 界面质感与全端响应式

- **空气感半透明悬浮导航栏**：首页钉在实景大图顶部自然随屏划走，对话页与行程页自动收起为顶部居中「灵动岛」胶囊，悬停/点击即刻展开。
- **真实拨动明暗主题开关**：浅色/深色双主题自由切换，滑块真实弹性平移。
- **手机端深度适配**：全面屏 `100dvh` + `viewport-fit=cover` 安全区适配、防 iOS 输入框自动放大、移动端抽屉一键直达「个人资料 / 管理台 / 主题切换」。

### 🛠️ 管理后台与密钥中心

融合 Shadcn/Linear 极简质感与 SoybeanAdmin 效率布局（可折叠分组侧栏、多页签栏、实时 AI 状态胶囊、一键刷新、移动端抽屉适配）：

| 模块 | 核心能力 |
|---|---|
| **控制台总览** | 欢迎横幅、核心 KPI（今日 Token 消耗、新增/活跃用户、累计会话与行程）、较昨日涨跌、增长与用量趋势图、系统健康状态（PostgreSQL / Redis / AI 通道） |
| **密钥与 AI 配置** | 数据库 **Fernet 加密密钥库**：在线增删改查任意 OpenAI 兼容协议供应商（内置 OpenCode / DeepSeek，支持可选自定义请求头与 Body）、一键连通性测试与热切换；支持**「没 Token 打烊模式」**（前后端硬熔断返回 HTTP 503，温馨公告提示且不影响已有行程与历史记录查看）；统一托管高德、OAuth 与发信密钥 |
| **运行指标** | 对话量、工具调用耗时与命中率、结构化提取通过率、近 7/30 天趋势对比 |
| **用户管理** | 成员检索、角色权限调整（超级管理员可读写 / 普通管理员只读）、账号启停、CSV 导出 |
| **会话洞察** | 活跃排行与 Token 用量排行（严格隐私边界，不展示任何对话内容与会话标题） |
| **审计日志** | 管理端写操作全链路事务留痕 |

---

## 🚀 快速开始

### 方式一：Docker 一键部署（推荐）

前置条件：已安装 Docker 与 Docker Compose。

```bash
git clone https://github.com/Luoqiaocong/voyage.git && cd voyage
cp .env.example .env
# 编辑 .env，填写下方必填项
docker compose up -d --build
```

启动后访问 `http://<服务器地址>/`（默认 80 端口，可通过 `WEB_PORT=8080` 修改）。

一条命令自动拉起四个容器，**只有 `web` 对外暴露端口，同源反代免跨域**：

| 服务 | 作用 |
|---|---|
| `web` | Vue 3 前端静态站点 + Nginx 反向代理（含高德安全密钥代理） |
| `backend` | FastAPI 应用服务（首次启动自动初始化） |
| `postgres` | PostgreSQL 18 业务数据、会话记录与加密密钥库持久化 |
| `redis` | 验证码、登录会话、限流、IP 定位与工具结果缓存 |

> 💡 **生产零中断更新**：仓库内置完整的蓝绿部署脚本（`deploy/blue-green/deploy.sh`），支持 `--web-only` 前端秒级热更新与后端蓝绿平滑切换，详见 [deploy/blue-green/README.md](deploy/blue-green/README.md)。

### 方式二：本地开发运行

前置条件：Python 3.12+、[uv](https://docs.astral.sh/uv/)、Node.js 20+。

```bash
# 1. 启动后端
cp .env.example .env      # 填写密钥；DATABASE_URL 留空自动使用本地 SQLite
uv sync
uv run python run.py      # 接口文档：http://127.0.0.1:8000/docs

# 2. 启动前端（另开终端）
cd web
npm install
npm run dev               # 开发地址：http://127.0.0.1:5173
```

> ⚠️ **Windows 本地开发请务必使用 `uv run python run.py` 启动后端**，避免 Windows 异步事件循环与数据库驱动兼容问题。

---

## ⚙️ 配置说明

基础环境变量通过根目录 `.env` 配置（请勿提交到仓库）。系统启动后，**AI 供应商密钥、高德地图密钥、三方 OAuth 与邮件发信密钥**均可在管理后台「密钥与 AI 配置」中加密托管与热更新。

### 核心基础项

| 变量 | 说明 |
|---|---|
| `JWT_SECRET_KEY` | 登录令牌签名密钥，并参与数据库密钥库加密派生，请使用足够长的随机串 |
| `HASH_SALT` | 内部标识哈希盐值，一旦上线**切勿更改**（改动会导致既有分享链接失效） |
| `SHARE_BASE_URL` | 对外访问基址（如 `https://v.hiseven.cn`），用于生成分享链接与 OAuth 回调地址 |
| `POSTGRES_PASSWORD` | 生产环境 PostgreSQL 密码 |

### 可选增强项（支持 `.env` 初始化或在管理后台热配置）

| 功能 | 相关变量 |
|---|---|
| **AI 大模型通道** | `OPENCODE_API_KEY` / `DEEPSEEK_API_KEY`（或在后台添加任意兼容 OpenAI 协议的供应商） |
| **高德地图路书 & 实景图 & IP 定位** | `AMAP_WEB_SERVICE_KEY`、`AMAP_JS_KEY`、`AMAP_JS_SECRET` |
| **三方 OAuth 登录** | `LINUXDO_CLIENT_ID/SECRET`、`GITHUB_CLIENT_ID/SECRET`、`GOOGLE_CLIENT_ID/SECRET` |
| **邮箱验证码发信** | `RESEND_API_KEY`、`MAIL_FROM` |

### 启用 HTTPS 与 CDN

仓库提供 Caddy 自动证书配置，详见 [deploy/RUNBOOK.md](deploy/RUNBOOK.md)。若接入 EdgeOne / Cloudflare 等 CDN，系统已内置 `EO-Connecting-IP` / `CF-Connecting-IP` 真实 IP 透传解析。

---

## 📖 管理员初始化

**系统第一个注册的账号会自动成为超级管理员**（一次性引导，建议上线后第一时间完成注册）。

若需通过命令行创建管理员：

```bash
# 本地
ADMIN_PASSWORD='你的强密码' uv run python app/scripts/create_admin.py \
  --email you@example.com --username 你的昵称 --password-env ADMIN_PASSWORD

# Docker 容器内
docker compose exec backend python app/scripts/create_admin.py \
  --email you@example.com --username 你的昵称
```

---

## 🔧 常用运维命令

```bash
docker compose ps                         # 查看服务健康状态
docker compose logs -f backend            # 跟踪后端实时日志
bash deploy/blue-green/deploy.sh          # 生产蓝绿零中断全量发布
bash deploy/blue-green/deploy.sh --web-only  # 仅热更新前端（约 30 秒，不断开在线对话）
```

---

## 🗺️ 迭代路线

| 阶段 | 内容 | 状态 |
|---|---|---|
| Phase 1 | 账号体系、邮箱验证码与三方 OAuth（LINUX DO / GitHub / Google） | ✅ 已完成 |
| Phase 2 | 多 Agent 实时查票/查天气、后台持久流式对话与 IP 自动出发地 | ✅ 已完成 |
| Phase 3 | 结构化行程提取、在线编辑、多格式导出与公开分享协作 | ✅ 已完成 |
| Phase 4 | 高德互动地图路书、POI 真实实景配图与语义兜底 | ✅ 已完成 |
| Phase 5 | 新一代管理台、数据库加密密钥库与没 Token 硬熔断打烊模式 | ✅ 已完成 |
| Phase 6 | 空气感悬浮导航 / 灵动岛、全端响应式移动端体验与蓝绿零中断部署 | ✅ 已完成 |

---

## 🔗 友情链接

- [LINUX DO](https://linux.do) — 新的理想型社区

---

<div align="center">

*Voyage AI · 让每一次出发都从容有序*

</div>
