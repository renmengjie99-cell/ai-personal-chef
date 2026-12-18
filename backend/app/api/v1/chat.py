from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app import config
from app.models.schemas import ChatRequest
from app.personal_chief import (
    clear_messages,
    demo_stream,
    get_messages,
    search_recipes,
)

router = APIRouter()


@router.post("/chat/stream")
async def chat_endpoint(request: ChatRequest):
    """流式对话"""
    if config.DEMO_MODE:
        stream = demo_stream(request.message, request.image_url or "", request.thread_id)
    else:
        stream = search_recipes(request.message, request.image_url, request.thread_id)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
    )


@router.get("/chat/messages")
async def get_chat_messages(thread_id: str):
    """获取历史消息"""
    messages = get_messages(thread_id)
    return {"messages": messages}


@router.delete("/chat/messages")
async def clear_chat_messages(thread_id: str):
    """清空历史消息"""
    clear_messages(thread_id)
    return {"success": True}
