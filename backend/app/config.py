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


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "").strip()
DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
).strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5-plus").strip()

# 显式开启演示模式，或没有配置模型 Key 时自动进入演示模式。
DEMO_MODE = _bool("DEMO_MODE", False) or not bool(DASHSCOPE_API_KEY)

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

UPLOAD_DIR = APP_DIR / "uploads"
DB_DIR = APP_DIR / "db"
