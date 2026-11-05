"""Web search service — wraps Tavily with demo-mode fallback."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.schemas import SourceDocument
from app.services.demo_data import demo_search_results

logger = get_logger(__name__)


class SearchService:
    """Execute web searches via Tavily and normalise results into SourceDocuments.

    Falls back to demo data when API keys are absent.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = None
        self._seen_urls: set[str] = set()

        if not self._settings.is_demo_mode:
            self._init_client()
        else:
            logger.info("Search service running in DEMO mode — no real API calls.")

    # ── Initialisation ───────────────────────────────────────

    def _init_client(self) -> None:
        """Initialise the Tavily search client."""
        try:
            from tavily import TavilyClient

            self._client = TavilyClient(api_key=self._settings.tavily_api_key)
            logger.info("Tavily search client initialised.")
        except Exception as exc:
            logger.error("Failed to initialise Tavily client: %s", exc)
            raise

    # ── Public API ───────────────────────────────────────────

    async def search(
        self,
        query: str,
        *,
        max_results: int | None = None,
    ) -> list[SourceDocument]:
        """Search for a query and return de-duplicated SourceDocuments.

        Args:
            query: The search query string.
            max_results: Override the default max results count.

        Returns:
            A list of SourceDocument objects.
        """
        limit = max_results or self._settings.max_search_results

        if self._settings.is_demo_mode:
            raw_results = demo_search_results(query, limit)
        else:
            raw_results = await self._tavily_search(query, limit)

        documents = self._normalise_results(raw_results)
        unique = self._deduplicate(documents)
        logger.info("Search '%s' → %d results (%d unique)", query, len(documents), len(unique))
        return unique

    def reset_dedup(self) -> None:
        """Reset the deduplication tracker (call between research sessions)."""
        self._seen_urls.clear()

    # ── Private Methods ──────────────────────────────────────

    async def _tavily_search(self, query: str, max_results: int) -> list[dict]:
        """Execute a real Tavily search."""
        try:
            response = self._client.search(
                query=query,
                max_results=max_results,
                search_depth="advanced",
                include_answer=False,
            )
            return response.get("results", [])
        except Exception as exc:
            logger.error("Tavily search failed for '%s': %s", query, exc)
            return []

    def _normalise_results(self, raw_results: list[dict]) -> list[SourceDocument]:
        """Convert raw search results into SourceDocument models."""
        documents: list[SourceDocument] = []
        for i, result in enumerate(raw_results):
            url = result.get("url", "")
            source_id = f"src-{self._make_id(url)}"
            documents.append(
                SourceDocument(
                    source_id=source_id,
                    title=result.get("title", "Untitled"),
                    url=url,
                    snippet=result.get("content", ""),
                    published_date=result.get("published_date"),
                    relevance_score=float(result.get("score", 0.0)),
                )
            )
        return documents

    def _deduplicate(self, documents: list[SourceDocument]) -> list[SourceDocument]:
        """Remove documents with previously-seen URLs."""
        unique: list[SourceDocument] = []
        for doc in documents:
            if doc.url not in self._seen_urls:
                self._seen_urls.add(doc.url)
                unique.append(doc)
        return unique

    @staticmethod
    def _make_id(url: str) -> str:
        """Create a short deterministic ID from a URL."""
        return hashlib.md5(url.encode()).hexdigest()[:8]
