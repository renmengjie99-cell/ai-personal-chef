"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent          # backend/app
BACKEND_DIR = APP_DIR.parent                        # backend
PROJECT_ROOT = BACKEND_DIR.parent                   # ai-personal-chef

# Load .env from the project root first, then backend/ (if present).
# load_dotenv does not override variables that are already set.
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")


def _parse_bool(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _bool(name: str, default: bool = False) -> bool:
    return _parse_bool(os.getenv(name), default)


def resolve_demo_mode(demo_flag: object, api_key: object) -> bool:
    """显式开启演示模式，或没有模型 Key 时自动进入演示模式。"""
    return _parse_bool(demo_flag, False) or not bool(str(api_key or "").strip())


DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "").strip()
DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
).strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
# 搜索工具：auto（有 Tavily Key 用 Tavily，否则用免 Key 的 Bing 搜索）、tavily 或 bing
SEARCH_PROVIDER = os.getenv("SEARCH_PROVIDER", "auto").strip().lower() or "auto"
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5-plus").strip()

# 显式开启演示模式，或没有配置模型 Key 时自动进入演示模式。
DEMO_MODE = resolve_demo_mode(os.getenv("DEMO_MODE"), DASHSCOPE_API_KEY)

STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower() or "local"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:8001",
    ).split(",")
    if origin.strip()
]

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))

# 公网演示时按 IP 限流（每分钟请求数）；0 表示关闭
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "0") or 0)

UPLOAD_DIR = APP_DIR / "uploads"
DB_DIR = APP_DIR / "db"
