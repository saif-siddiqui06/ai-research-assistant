"""Tests for Phase 2 — LLM service, Search service, Prompts, Demo data."""

from __future__ import annotations

import asyncio
import pytest

from app.core.prompts import (
    TOPIC_ANALYSIS_SYSTEM,
    TOPIC_ANALYSIS_USER,
    RESEARCH_PLANNER_USER,
    SYNTHESIZER_USER,
    CITATION_VALIDATOR_USER,
    REPORT_GENERATOR_USER,
    QUALITY_CHECKER_USER,
)
from app.services.llm import LLMService
from app.services.search import SearchService
from app.services.demo_data import (
    demo_research_specification,
    demo_research_questions,
    demo_search_results,
    demo_sources,
    demo_findings,
    demo_citation_validations,
    demo_quality_check,
    demo_report,
)


def _run(coro):
    """Helper to run an async coroutine synchronously in tests."""
    return asyncio.run(coro)


# ── Prompt Template Tests ────────────────────────────────────


class TestPrompts:
    """Ensure prompt templates format correctly with expected variables."""

    def test_topic_analysis_prompt_formats(self):
        result = TOPIC_ANALYSIS_USER.format(topic="AI Ethics", depth="standard")
        assert "AI Ethics" in result
        assert "standard" in result

    def test_research_planner_prompt_formats(self):
        result = RESEARCH_PLANNER_USER.format(
            objective="Study AI",
            scope="Broad",
            key_concepts="ML, DL",
            depth="basic",
        )
        assert "Study AI" in result
        assert "basic" in result

    def test_synthesizer_prompt_formats(self):
        result = SYNTHESIZER_USER.format(questions="Q1, Q2", sources="S1, S2")
        assert "Q1" in result

    def test_citation_validator_prompt_formats(self):
        result = CITATION_VALIDATOR_USER.format(
            findings="Finding 1", source_registry="src-1"
        )
        assert "Finding 1" in result

    def test_report_generator_prompt_formats(self):
        result = REPORT_GENERATOR_USER.format(
            topic="AI",
            objective="Study AI",
            depth="standard",
            findings="F1",
            source_registry="S1",
            gaps="None",
        )
        assert "AI" in result

    def test_quality_checker_prompt_formats(self):
        result = QUALITY_CHECKER_USER.format(report="Report text", source_registry="S1")
        assert "Report text" in result

    def test_all_system_prompts_are_nonempty_strings(self):
        from app.core import prompts

        system_prompts = [
            v
            for k, v in vars(prompts).items()
            if k.endswith("_SYSTEM") and isinstance(v, str)
        ]
        assert len(system_prompts) >= 5
        for p in system_prompts:
            assert len(p) > 20


# ── Demo Data Tests ──────────────────────────────────────────


class TestDemoData:
    """Verify demo data generators return correct structures."""

    def test_demo_research_specification(self):
        spec = demo_research_specification("Quantum Computing")
        assert "objective" in spec
        assert "scope" in spec
        assert "key_concepts" in spec
        assert "Quantum Computing" in spec["objective"]

    def test_demo_research_questions_basic(self):
        qs = demo_research_questions("AI", "basic")
        assert len(qs) == 5
        assert all("question" in q and "search_query" in q for q in qs)

    def test_demo_research_questions_comprehensive(self):
        qs = demo_research_questions("AI", "comprehensive")
        assert len(qs) == 10

    def test_demo_search_results(self):
        results = demo_search_results("test query", 3)
        assert len(results) == 3
        assert all("title" in r and "url" in r for r in results)

    def test_demo_sources(self):
        sources = demo_sources("AI")
        assert len(sources) == 5
        assert all(s.source_id.startswith("src-") for s in sources)

    def test_demo_findings(self):
        findings = demo_findings("AI")
        assert len(findings) >= 3
        assert all(len(f.supporting_source_ids) > 0 for f in findings)

    def test_demo_citation_validations(self):
        validations = demo_citation_validations()
        assert len(validations) >= 2
        assert all(v.is_supported for v in validations)

    def test_demo_quality_check(self):
        qc = demo_quality_check()
        assert qc.is_valid is True
        assert qc.score > 0.5

    def test_demo_report(self):
        report = demo_report("AI Ethics")
        assert "AI Ethics" in report
        assert "Executive Summary" in report
        assert "References" in report


# ── LLM Service Tests (Demo Mode) ───────────────────────────


class TestLLMService:
    """LLM service in demo mode — no real API calls."""

    def test_demo_generate_json(self):
        svc = LLMService()
        result = _run(svc.generate("system", "user", expect_json=True))
        assert isinstance(result, dict)

    def test_demo_generate_text(self):
        svc = LLMService()
        result = _run(svc.generate("system", "user", expect_json=False))
        assert isinstance(result, str)

    def test_parse_json_clean(self):
        data = LLMService._parse_json('{"key": "value"}')
        assert data == {"key": "value"}

    def test_parse_json_with_fences(self):
        text = '```json\n{"key": "value"}\n```'
        data = LLMService._parse_json(text)
        assert data == {"key": "value"}

    def test_parse_json_invalid(self):
        data = LLMService._parse_json("not json at all")
        assert "raw_response" in data
        assert "parse_error" in data


# ── Search Service Tests (Demo Mode) ─────────────────────────


class TestSearchService:
    """Search service in demo mode — no real API calls."""

    def test_demo_search_returns_documents(self):
        svc = SearchService()
        docs = _run(svc.search("test query"))
        assert len(docs) > 0
        assert all(doc.url for doc in docs)

    def test_deduplication(self):
        svc = SearchService()
        docs1 = _run(svc.search("same query"))
        docs2 = _run(svc.search("same query"))
        # Second call returns 0 because all URLs are already seen
        assert len(docs2) == 0

    def test_reset_dedup(self):
        svc = SearchService()
        _run(svc.search("query"))
        svc.reset_dedup()
        docs = _run(svc.search("query"))
        assert len(docs) > 0
