"""LLM service — wraps OpenAI via LangChain with demo-mode fallback."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMService:
    """Thin wrapper around the LangChain ChatOpenAI model.

    When running in demo mode the service returns pre-configured mock
    responses so the application works without real API keys.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._model = None

        if not self._settings.is_demo_mode:
            self._init_model()
        else:
            logger.info("LLM service running in DEMO mode — no real API calls.")

    # ── Initialisation ───────────────────────────────────────

    def _init_model(self) -> None:
        """Lazily initialise the ChatOpenAI model."""
        try:
            from langchain_openai import ChatOpenAI

            self._model = ChatOpenAI(
                model=self._settings.openai_model,
                api_key=self._settings.openai_api_key,
                temperature=0.2,
                max_retries=2,
            )
            logger.info("OpenAI model initialised: %s", self._settings.openai_model)
        except Exception as exc:
            logger.error("Failed to initialise OpenAI model: %s", exc)
            raise

    # ── Public API ───────────────────────────────────────────

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        expect_json: bool = True,
    ) -> dict[str, Any] | str:
        """Send a prompt pair to the LLM and return the response.

        Args:
            system_prompt: The system-level instruction.
            user_prompt: The user-level request.
            expect_json: If True, parse the response as JSON and return a dict.

        Returns:
            Parsed JSON dict or raw text string.
        """
        if self._settings.is_demo_mode:
            logger.debug("Demo generate called — returning empty dict/string.")
            return {} if expect_json else ""

        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]

        logger.debug("Sending prompt to LLM (%d chars)", len(user_prompt))
        response = await self._model.ainvoke(messages)
        content: str = response.content.strip()

        if expect_json:
            return self._parse_json(content)
        return content

    # ── Helpers ──────────────────────────────────────────────

    @staticmethod
    def _parse_json(text: str) -> dict[str, Any]:
        """Robustly parse JSON from LLM output, stripping markdown fences."""
        cleaned = text.strip()
        # Strip ```json ... ``` fences
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            # Remove first and last fence lines
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.warning("JSON parse failed: %s — returning raw text in wrapper", exc)
            return {"raw_response": text, "parse_error": str(exc)}
