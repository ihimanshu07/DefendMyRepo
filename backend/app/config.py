"""Settings, read once from the environment."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _normalise_database_url(raw: str) -> str:
    """Accept postgres:// and postgresql:// and point them at psycopg 3."""
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        raw = "postgresql+psycopg://" + raw[len("postgresql://"):]
    return raw


class Settings:
    def __init__(self) -> None:
        self.database_url: str = _normalise_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./defendmyrepo.db")
        )
        self.github_token: str | None = os.getenv("GITHUB_TOKEN") or None
        self.gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        # A browser sends "https://site.com" as its Origin, never with a
        # trailing slash, so one pasted into this variable would silently
        # block every request. Strip it rather than let that happen.
        self.allowed_origins: list[str] = [
            o.strip().rstrip("/")
            for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if o.strip().rstrip("/")
        ]
        # Used to salt visitor IP hashes. Generated per process if unset, which
        # means rate limits reset on restart but no raw IP is ever stored.
        self.ip_salt: str = os.getenv("IP_SALT") or secrets.token_hex(16)
        self.daily_ai_interviews: int = int(os.getenv("DAILY_AI_INTERVIEWS", "10"))

        # Repo reading limits, enforced while streaming.
        self.max_download_bytes: int = 30 * 1024 * 1024
        self.max_unpacked_bytes: int = 250 * 1024 * 1024
        self.max_file_bytes: int = 300 * 1024
        self.max_source_files: int = 1000

    @property
    def ai_available(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
