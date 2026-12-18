"""Local image upload API (default storage backend for the demo)."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app import config
from app.rate_limit import allow

router = APIRouter()

ALLOWED_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


@router.post("/files/upload")
async def upload_file(http_request: Request, file: UploadFile = File(...)):
    """Upload an image to local storage and return a URL servable by the app."""
    if not allow("upload", http_request, config.RATE_LIMIT_PER_MINUTE):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
    if config.STORAGE_BACKEND != "local":
        raise HTTPException(
            status_code=400,
            detail="当前存储后端不是 local，请使用 OSS 上传接口",
        )

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="只支持 jpg / jpeg / png / webp / gif 图片",
        )

    data = await file.read()
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"文件不能超过 {config.MAX_UPLOAD_MB}MB",
        )

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    (config.UPLOAD_DIR / name).write_bytes(data)

    return {
        "url": f"/uploads/{name}",
        "filename": name,
        "size": len(data),
    }
