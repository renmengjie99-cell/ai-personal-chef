import os
from datetime import timedelta

import alibabacloud_oss_v2 as oss
from fastapi import APIRouter, HTTPException

from app import config  # noqa: F401  ensure .env is loaded before reading env vars

router = APIRouter()

# 从环境变量中加载凭证信息，用于身份验证
credentials_provider = oss.credentials.EnvironmentVariableCredentialsProvider()

# 加载 SDK 的默认配置，并设置凭证提供者
cfg = oss.config.load_default()
cfg.credentials_provider = credentials_provider
cfg.region = os.getenv("OSS_REGION", "cn-beijing")

# 使用配置好的信息创建 OSS 客户端
client = oss.Client(cfg)

OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-cn-beijing.aliyuncs.com")
OSS_BUCKET = os.getenv("OSS_BUCKET", "")


@router.get("/oss/presign")
def presign_upload(filename: str):
    """返回 OSS 预签名上传地址；本地存储模式下可以不使用此接口。"""
    if not OSS_BUCKET:
        raise HTTPException(
            status_code=503,
            detail="OSS 未配置（缺少 OSS_BUCKET），请使用本地存储或补充环境变量",
        )

    content_type_map = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "gif": "image/gif",
        "webp": "image/webp",
    }
    safe_name = os.path.basename(filename) or "upload.jpg"
    ext = safe_name.split(".")[-1].lower() if "." in safe_name else "jpg"
    content_type = content_type_map.get(ext, "application/octet-stream")

    try:
        pre_result = client.presign(
            oss.PutObjectRequest(
                bucket=OSS_BUCKET,
                key=safe_name,
                content_type=content_type,
            ),
            expires=timedelta(seconds=3600),
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="OSS 签名失败，请检查 OSS 配置") from exc

    return {
        "uploadUrl": pre_result.url.strip('"'),
        "contentType": content_type,
        "accessUrl": f"https://{OSS_BUCKET}.{OSS_ENDPOINT}/{safe_name}",
    }
