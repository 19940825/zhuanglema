from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

SERVER_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    deepseek_api_key: str
    deepseek_base_url: str
    deepseek_model: str
    admin_password: str
    database_path: str
    version_ttl_hours: int = 12


def load_settings() -> Settings:
    load_dotenv(SERVER_ROOT / ".env")
    raw = os.getenv("DATABASE_PATH", "data/zhuanglema.db")
    path = Path(raw)
    if not path.is_absolute():
        path = SERVER_ROOT / path
    return Settings(
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/"),
        deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat",
        admin_password=os.getenv("ADMIN_PASSWORD", "zhuanglema"),
        database_path=str(path),
    )
