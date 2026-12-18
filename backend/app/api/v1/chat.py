from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app import config
from app.models.schemas import ChatRequest
from app.rate_limit import allow
from app.personal_chief import (
    clear_messages,
    demo_stream,
    get_messages,
    search_recipes,
)

router = APIRouter()

MAX_MESSAGE_LENGTH = 2000
MAX_THREAD_ID_LENGTH = 128
MAX_IMAGE_URL_LENGTH = 2048


def _validate_request(request: ChatRequest) -> tuple[str, str, str]:
    message = (request.message or "").strip()
    image_url = (request.image_url or "").strip()
    thread_id = (request.thread_id or "").strip()

    if not thread_id:
        raise HTTPException(status_code=400, detail="thread_id 不能为空")
    if len(thread_id) > MAX_THREAD_ID_LENGTH:
        raise HTTPException(status_code=400, detail="thread_id 过长")
    if len(message) > MAX_MESSAGE_LENGTH:
        raise HTTPException(status_code=400, detail="消息内容过长（最多 2000 字）")
    if not message and not image_url:
        raise HTTPException(status_code=400, detail="消息内容和图片不能同时为空")
    if image_url:
        if len(image_url) > MAX_IMAGE_URL_LENGTH:
            raise HTTPException(status_code=400, detail="图片地址过长")
        if not image_url.startswith(("http://", "https://", "/uploads/")):
            raise HTTPException(status_code=400, detail="图片地址格式不支持")

    return message, image_url, thread_id


@router.post("/chat/stream")
async def chat_endpoint(request: ChatRequest, http_request: Request):
    """流式对话"""
    if not allow("chat", http_request, config.RATE_LIMIT_PER_MINUTE):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
    message, image_url, thread_id = _validate_request(request)

    if config.DEMO_MODE:
        stream = demo_stream(message, image_url, thread_id)
    else:
        stream = search_recipes(message, image_url, thread_id)

    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
