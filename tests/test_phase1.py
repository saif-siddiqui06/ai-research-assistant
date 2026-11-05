"""Tests for Phase 1 — configuration and schema validation."""

from __future__ import annotations

import os
import pytest

from app.core.config import Settings, get_settings
from app.models.schemas import (
    ResearchRequest,
    ResearchDepth,
    OutputFormat,
    WorkflowStatus,
    ResearchQuestion,
    SourceDocument,
)


# ── Config Tests ─────────────────────────────────────────────


class TestSettings:
    """Settings loading and demo-mode detection."""

    def test_default_settings(self):
        settings = get_settings()
        assert settings.openai_model == "gpt-4o-mini"
        assert settings.max_search_results == 5
        assert settings.max_research_retries == 2

    def test_demo_mode_when_keys_missing(self):
        os.environ["OPENAI_API_KEY"] = ""
        os.environ["TAVILY_API_KEY"] = ""
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.is_demo_mode is True

    def test_demo_mode_explicit(self):
        os.environ["DEMO_MODE"] = "true"
        os.environ["OPENAI_API_KEY"] = "sk-real"
        os.environ["TAVILY_API_KEY"] = "tvly-real"
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.is_demo_mode is True

    def test_not_demo_mode(self):
        os.environ["DEMO_MODE"] = "false"
        os.environ["OPENAI_API_KEY"] = "sk-real"
        os.environ["TAVILY_API_KEY"] = "tvly-real"
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.is_demo_mode is False


# ── Schema Tests ─────────────────────────────────────────────


class TestSchemas:
    """Pydantic model validation."""

    def test_research_request_valid(self):
        req = ResearchRequest(topic="Quantum Computing")
        assert req.topic == "Quantum Computing"
        assert req.depth == ResearchDepth.STANDARD
        assert req.output_format == OutputFormat.MARKDOWN

    def test_research_request_short_topic_rejected(self):
        with pytest.raises(Exception):
            ResearchRequest(topic="AI")

    def test_research_request_with_options(self):
        req = ResearchRequest(
            topic="Climate change mitigation strategies",
            depth=ResearchDepth.COMPREHENSIVE,
            output_format=OutputFormat.PDF,
        )
        assert req.depth == ResearchDepth.COMPREHENSIVE
        assert req.output_format == OutputFormat.PDF

    def test_research_question_model(self):
        q = ResearchQuestion(
            question="What is quantum entanglement?",
            search_query="quantum entanglement explained",
            priority=1,
        )
        assert q.priority == 1

    def test_source_document_model(self):
        doc = SourceDocument(
            source_id="src-1",
            title="Test Article",
            url="https://example.com/article",
            snippet="A test snippet.",
            relevance_score=0.9,
        )
        assert doc.relevance_score == 0.9

    def test_workflow_status_values(self):
        assert WorkflowStatus.PENDING == "pending"
        assert WorkflowStatus.COMPLETED == "completed"
        assert WorkflowStatus.FAILED == "failed"
