"""API 路由汇总：所有业务模块的 router 在这里聚合，main.py 只挂一个。"""
from fastapi import APIRouter, Request

from app.core.route import UnifiedRoute
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.conversation.router import router as conversation_router
from app.modules.itinerary.router import router as itinerary_router
from app.modules.itinerary.share_router import (
    export_router as itinerary_export_router,
    owner_router as itinerary_share_owner_router,
    public_router as share_public_router,
)
from app.modules.memory.router import router as memory_router
from app.modules.user.router import router as user_router
from app.shared.ip_location import extract_client_ip, resolve_city_by_ip
from app.shared.runtime_config import get_ai_public_status

API_V1_STR = "/api/v1"

system_public_router = APIRouter(
    prefix="/system",
    tags=["system"],
    route_class=UnifiedRoute,
)


@system_public_router.get("/ai-status", summary="获取 AI 对话服务当前可用状态（公开）")
async def public_ai_status():
    """供对话页判断 AI 是否处于「作者没 Token / 暂停维护」模式，不含任何密钥或敏感配置。"""
    status = get_ai_public_status()
    return {
        "available": status["available"],
        "paused": status["paused"],
        "reason": status["reason"],
        "message": status["message"],
        "active_provider_name": status["active_provider_name"],
        "active_model": status["active_model"],
    }


@system_public_router.get("/client-city", summary="基于高德 IP 定位识别访客参考出发城市（公开）")
async def public_client_city(request: Request):
    """返回基于访客 IP 估算的国内城市名（如「杭州」），识别不到或海外 IP 返回 null。"""
    ip = extract_client_ip(request)
    city = await resolve_city_by_ip(ip)
    return {"city": city}


api_router = APIRouter()
api_router.include_router(system_public_router, prefix=API_V1_STR)
api_router.include_router(user_router, prefix=API_V1_STR)
api_router.include_router(memory_router, prefix=API_V1_STR)
api_router.include_router(conversation_router, prefix=API_V1_STR)
api_router.include_router(itinerary_router, prefix=API_V1_STR)
# 分享者侧与导出路由都挂在 /itineraries 下，但路径段（shares / export）不与
# 主 router 的 /{id} 冲突：后者的 id 带 gt=0 的整数约束。
api_router.include_router(itinerary_share_owner_router, prefix=API_V1_STR)
api_router.include_router(itinerary_export_router, prefix=API_V1_STR)
api_router.include_router(auth_router, prefix=API_V1_STR)
api_router.include_router(admin_router, prefix=API_V1_STR)
# 公开分享入口：无需登录，刻意放在最后以免影响其他路由匹配
api_router.include_router(share_public_router, prefix=API_V1_STR)