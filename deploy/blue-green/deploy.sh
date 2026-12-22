#!/usr/bin/env bash
# ============================================================================
# Voyage 单机蓝绿零停机部署脚本
#
# 用法（在仓库根目录执行）：
#   bash deploy/blue-green/deploy.sh            # 拉代码 + 零停机切后端 + 热更前端
#   bash deploy/blue-green/deploy.sh --no-pull  # 跳过 git pull，直接按当前代码发布
#   bash deploy/blue-green/deploy.sh --web-only # 仅热更前端静态资源（不切换后端）
# ============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

UPSTREAM_FILE="$ROOT_DIR/deploy/blue-green/upstream.inc"
DO_PULL=1
WEB_ONLY=0

for arg in "$@"; do
  case "$arg" in
    --no-pull) DO_PULL=0 ;;
    --web-only) WEB_ONLY=1 ;;
    *) echo "未知参数: $arg" >&2; exit 1 ;;
  esac
done

COMPOSE_FILES=(-f "$ROOT_DIR/docker-compose.yml" -f "$ROOT_DIR/deploy/blue-green/docker-compose.bluegreen.yml")
if [[ -f "$ROOT_DIR/docker-compose.override.yml" ]]; then
  COMPOSE_FILES+=(-f "$ROOT_DIR/docker-compose.override.yml")
fi

dc() {
  docker compose "${COMPOSE_FILES[@]}" "$@"
}

if [[ "$DO_PULL" -eq 1 ]]; then
  echo "==> [1/6] 拉取最新代码..."
  git pull --ff-only
fi

# 仅更新前端时直接构建并替换 voyage-web，不碰后端槽位
if [[ "$WEB_ONLY" -eq 1 ]]; then
  if [[ ! -f "$UPSTREAM_FILE" ]]; then
    printf 'server backend:8000;\n' > "$UPSTREAM_FILE"
  fi
  echo "==> 仅构建并更新前端 voyage-web..."
  dc --progress plain build web
  dc up -d --no-deps web
  dc ps
  exit 0
fi

# 检测当前在线槽位
CURRENT="none"
if [[ -f "$UPSTREAM_FILE" ]]; then
  if grep -q "backend-blue" "$UPSTREAM_FILE"; then
    CURRENT="blue"
  elif grep -q "backend-green" "$UPSTREAM_FILE"; then
    CURRENT="green"
  fi
fi

if [[ "$CURRENT" == "blue" ]]; then
  NEXT="green"
else
  NEXT="blue"
fi

echo "==> [2/6] 当前在线槽位: ${CURRENT} → 本次发布目标槽位: backend-${NEXT}"

# 确保基础依赖（Postgres / Redis）健康在线
dc up -d postgres redis

# 若首次切换且 upstream.inc 还不存在，先写入旧上游以便 web 容器挂载
if [[ ! -f "$UPSTREAM_FILE" ]]; then
  if docker ps --format '{{.Names}}' | grep -qx "voyage-backend"; then
    printf 'server backend:8000;\n' > "$UPSTREAM_FILE"
  else
    printf 'server backend-%s:8000;\n' "$NEXT" > "$UPSTREAM_FILE"
  fi
fi

echo "==> [3/6] 构建新版镜像（构建期间线上旧容器照常对外服务）..."
dc --profile "$NEXT" --progress plain build "backend-${NEXT}" web

echo "==> [4/6] 启动新槽位 voyage-backend-${NEXT} 并等待健康检查通过..."
dc --profile "$NEXT" up -d --no-deps --force-recreate "backend-${NEXT}"

READY=0
for i in $(seq 1 45); do
  STATUS="$(docker inspect -f '{{.State.Health.Status}}' "voyage-backend-${NEXT}" 2>/dev/null || echo "missing")"
  if [[ "$STATUS" == "healthy" ]]; then
    READY=1
    echo "    voyage-backend-${NEXT} 已健康就绪（第 ${i} 次探测）✅"
    break
  fi
  if [[ "$STATUS" == "unhealthy" ]]; then
    echo "错误：voyage-backend-${NEXT} 健康检查失败，保留旧槽位在线，未切流量！" >&2
    docker logs --tail 40 "voyage-backend-${NEXT}" >&2 || true
    exit 1
  fi
  sleep 2
done

if [[ "$READY" -ne 1 ]]; then
  echo "错误：等待 voyage-backend-${NEXT} 就绪超时，保留旧槽位在线！" >&2
  docker logs --tail 40 "voyage-backend-${NEXT}" >&2 || true
  exit 1
fi

echo "==> [5/6] 无缝切换 nginx 上游至 backend-${NEXT} 并热更前端..."
# 原子写入 upstream.inc（原地覆写避免替换 inode 导致 Docker bind mount 读到旧文件）
printf 'server backend-%s:8000;\n' "$NEXT" > "$UPSTREAM_FILE"
dc up -d --no-deps web
# 若 voyage-web 刚重建，等待 docker-entrypoint envsubst 与 nginx 写入 /run/nginx.pid
for _ in $(seq 1 20); do
  if docker exec voyage-web sh -c '[ -s /run/nginx.pid ]' 2>/dev/null; then
    break
  fi
  sleep 0.5
done
docker exec voyage-web nginx -t
docker exec voyage-web nginx -s reload
echo "    流量已切至 backend-${NEXT} ✅"

echo "==> [6/6] 优雅排空并停止旧后端容器（最多等待 65s 让在跑对话吐完）..."
if [[ "$CURRENT" == "blue" || "$CURRENT" == "green" ]]; then
  dc --profile "$CURRENT" stop -t 65 "backend-${CURRENT}" || true
  dc --profile "$CURRENT" rm -f "backend-${CURRENT}" || true
fi
# 首次从单实例迁移时，顺手优雅排空并移除旧的 voyage-backend
if docker ps -a --format '{{.Names}}' | grep -qx "voyage-backend"; then
  docker stop -t 65 voyage-backend || true
  docker rm -f voyage-backend || true
fi

echo "==> 蓝绿发布完成！当前运行状态："
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
