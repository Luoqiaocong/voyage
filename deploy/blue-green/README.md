# 单机蓝绿零停机部署说明

通过 `backend-blue` 与 `backend-green` 双槽位交替发布，在单台服务器上实现 **0 秒 502、不断开在跑 SSE 对话** 的平滑上线（平时仅运行 1 个后端槽位，不增加常驻内存）。

## 原理
1. 构建新镜像期间，旧槽位照常对外服务；
2. 拉起空闲槽位并等待 `/health` 变绿（若启动失败直接中止，旧流量零影响）；
3. 原地更新 `deploy/blue-green/upstream.inc` 并执行 `nginx -s reload`，将新流量无缝切入新槽位；
4. 旧槽位通过 `stop -t 65` 优雅排空（配合 `uvicorn --timeout-graceful-shutdown 60` 与 Redis `stream_hub.drain`），让手头正在生成的对话自然吐完落库后退出。

## 常用命令（在腾讯云 `~/docker-apps/voyage` 根目录执行）

```bash
# 标准全量零停机发布（拉取最新代码 → 蓝绿切后端 → 更新前端）
bash deploy/blue-green/deploy.sh

# 仅改了前端时（只热更 voyage-web，不切换后端）
bash deploy/blue-green/deploy.sh --web-only

# 跳过 git pull，按当前目录代码直接蓝绿发布
bash deploy/blue-green/deploy.sh --no-pull
```

> 首次从单实例 `voyage-backend` 迁移时直接跑一次 `bash deploy/blue-green/deploy.sh` 即可，脚本会自动拉起 `voyage-backend-blue`、切流、并优雅排空旧的 `voyage-backend`。
