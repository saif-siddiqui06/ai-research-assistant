"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Central configuration — all values sourced from env vars / .env file."""

    # ── API Keys ─────────────────────────────────────────────
    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_model: str = Field(default="gpt-4o-mini", description="OpenAI model name")
    tavily_api_key: str = Field(default="", description="Tavily Search API key")

    # ── Application ──────────────────────────────────────────
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    demo_mode: bool = Field(
        default=False,
        description="Run with mock data when True or when API keys are missing",
    )

    # ── Backend ──────────────────────────────────────────────
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    # ── Database ─────────────────────────────────────────────
    database_url: str = Field(default="sqlite+aiosqlite:///./research.db")

    # ── Research Defaults ────────────────────────────────────
    max_search_results: int = Field(default=5, ge=1, le=20)
    max_research_retries: int = Field(default=2, ge=0, le=5)
    max_report_retries: int = Field(default=2, ge=0, le=5)

    # ── Paths ────────────────────────────────────────────────
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }

    @property
    def is_demo_mode(self) -> bool:
        """Return True when demo mode is explicitly enabled or keys are missing."""
        if self.demo_mode:
            return True
        return not self.openai_api_key or not self.tavily_api_key

    @property
    def reports_dir(self) -> Path:
        """Directory for saved reports."""
        d = self.project_root / "reports"
        d.mkdir(exist_ok=True)
        return d

    @property
    def db_path(self) -> Path:
        """Resolve the SQLite file path from the URL."""
        # "sqlite+aiosqlite:///./research.db" → "./research.db"
        raw = self.database_url.split("///")[-1]
        return Path(raw).resolve()


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
