"""conftest.py — shared pytest fixtures for the test suite."""

from __future__ import annotations

import os
import pytest

# Default test environment settings
DEFAULT_TEST_ENV = {
    "DEMO_MODE": "true",
    "OPENAI_API_KEY": "test-key",
    "TAVILY_API_KEY": "test-key",
    "DATABASE_URL": "sqlite+aiosqlite:///./test_research.db",
}

for k, v in DEFAULT_TEST_ENV.items():
    os.environ[k] = v


@pytest.fixture(autouse=True)
def _reset_test_environment():
    """Ensure every test runs in clean DEMO mode by default."""
    from app.core.config import get_settings

    for k, v in DEFAULT_TEST_ENV.items():
        os.environ[k] = v
    get_settings.cache_clear()
    yield
    for k, v in DEFAULT_TEST_ENV.items():
        os.environ[k] = v
    get_settings.cache_clear()
