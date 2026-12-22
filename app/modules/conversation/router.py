import json
from typing import Annotated, AsyncGenerator
from fastapi import APIRouter, Body, Depends, Path, Query, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi_utils.cbv import cbv
from starlette import status

from app.core.ai.llm import ensure_ai_available
from app.core.route import UnifiedRoute
from app.shared.annotations import ConversationId
from app.shared.ip_location import extract_client_ip
from app.modules.user.dependencies import get_current_user
from app.shared.db.models import User
from .schemas import (
    ConversationMessageRequest,
    ConversationTitleRequest,
    ConversationResponse,
    UserConversationsResponse,
    ConversationIdsRequest
)
from .service import ConversationService
from .stream_hub import stream_hub
from .dependencies import verify_conversation_owner

# ===================== 路由定义 =====================
router = APIRouter(
    prefix="/conversations",
    tags=["conversations"],
    route_class=UnifiedRoute,
)


@cbv(router)
class ConversationRouter:
    service: ConversationService = Depends()
    current_user: User = Depends(get_current_user)

    # -------------------- 1. 创建 --------------------
    @router.post(
        "/",
        status_code=status.HTTP_201_CREATED,
        summary="创建对话",
        dependencies=[Depends(ensure_ai_available)],
    )
    async def create_conversation(self):
        conversation = await self.service.create_conversation(self.current_user.id)
        return ConversationResponse.model_validate(conversation)

    # -------------------- 2. 查询列表 --------------------
    @router.get(
        "/",
        status_code=status.HTTP_200_OK,
        summary="获取对话列表",
    )
    async def get_conversations(self):
        conversations = await self.service.get_conversations(self.current_user.id)
        return UserConversationsResponse(
            conversations=[ConversationResponse.model_validate(c) for c in conversations]
        )

    # -------------------- 3. 查询历史消息 --------------------
    @router.get(
        "/{id}/messages",
        status_code=status.HTTP_200_OK,
        summary="获取历史对话消息（按轮次分页，字段已收敛）",
        dependencies=[Depends(verify_conversation_owner)],
    )
    async def get_messages(
        self,
        id: Annotated[ConversationId, Path()],
        limit: Annotated[
            int | None,
            Query(
                ge=1,
                le=200,
                description="返回最近多少轮对话（一轮=一条用户消息及其后的回复）；不传返回全部",
            ),
        ] = None,
    ):
        """按轮次返回历史消息，同时附带该会话是否正在后台生成（供切页/刷新后自动续接）。"""
        page = await self.service.get_messages_page(id, limit=limit)
        active_run = await stream_hub.get_active_run(id)
        page["generating"] = active_run is not None
        page["pending_user_message"] = active_run["user_message"] if active_run else None
        return page

    # -------------------- 4. 流式发送消息（后台解耦） --------------------
    @router.post(
        "/{id}/messages",
        status_code=status.HTTP_200_OK,
        response_class=EventSourceResponse,
        summary="流式对话（后台解耦，切页/刷新不打断）",
        dependencies=[Depends(verify_conversation_owner), Depends(ensure_ai_available)],
    )
    async def send_message(
        self,
        id: Annotated[ConversationId, Path()],
        req: ConversationMessageRequest,
        request: Request,
    ) -> AsyncGenerator[ServerSentEvent, None]:
        client_ip = extract_client_ip(request)
        await stream_hub.start_generation(
            id, self.current_user.id, req.message, client_ip=client_ip
        )
        async for chunk in stream_hub.subscribe(id):
            if chunk.get("type") == "done":
                yield ServerSentEvent(raw_data="[DONE]", event="done")
                return
            yield ServerSentEvent(
                raw_data=json.dumps(chunk, ensure_ascii=False),
                event="message",
            )
        yield ServerSentEvent(raw_data="[DONE]", event="done")

    @router.get(
        "/{id}/stream",
        status_code=status.HTTP_200_OK,
        response_class=EventSourceResponse,
        summary="重新订阅正在后台生成的流式对话",
        dependencies=[Depends(verify_conversation_owner)],
    )
    async def attach_stream(
        self,
        id: Annotated[ConversationId, Path()],
    ) -> AsyncGenerator[ServerSentEvent, None]:
        async for chunk in stream_hub.subscribe(id):
            if chunk.get("type") == "done":
                yield ServerSentEvent(raw_data="[DONE]", event="done")
                return
            yield ServerSentEvent(
                raw_data=json.dumps(chunk, ensure_ascii=False),
                event="message",
            )
        yield ServerSentEvent(raw_data="[DONE]", event="done")

    @router.post(
        "/{id}/cancel",
        status_code=status.HTTP_204_NO_CONTENT,
        summary="主动停止正在进行的后台生成",
        dependencies=[Depends(verify_conversation_owner)],
    )
    async def cancel_generation(
        self,
        id: Annotated[ConversationId, Path()],
    ):
        await stream_hub.cancel_generation(id)
        
    @router.patch(
        "/{id}",
        status_code=status.HTTP_200_OK,
        summary="更改会话标题",
        dependencies=[Depends(verify_conversation_owner)],
    )
    async def update_conversation_title(
        self,
        id: Annotated[ConversationId, Path()],
        req: ConversationTitleRequest,
    ):
        await self.service.update_title(id, req.title)
        
    # -------------------- 5. 删除 --------------------
    @router.post(
        "/delete",
        status_code=status.HTTP_204_NO_CONTENT,
        summary="批量删除对话",
    )
    async def delete_conversations(self, delete_req: ConversationIdsRequest):
        await self.service.delete_conversations_by_ids(self.current_user.id, delete_req.ids)