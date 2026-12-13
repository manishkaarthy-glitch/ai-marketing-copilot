"""Environment configuration for AI Marketing Copilot FastAPI backend."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_anon_key: str
    gemini_api_key: str
    gemini_model: str
    frontend_origins: list[str]


def get_settings() -> Settings:
    raw_origins = os.environ.get(
        "FRONTEND_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173"
    )
    origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
    return Settings(
        supabase_url=os.environ.get("SUPABASE_URL", "").rstrip("/"),
        supabase_anon_key=os.environ.get("SUPABASE_ANON_KEY", "").strip(),
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        frontend_origins=origins,
    )
