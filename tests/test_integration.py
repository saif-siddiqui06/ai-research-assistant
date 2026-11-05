"""Phase 6: Comprehensive Integration and Edge Case Tests for Section 9 Requirements."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import get_settings
from app.graph.edges import (
    route_citation_validation,
    route_quality_check,
    route_topic_analysis,
)
from app.graph.nodes import (
    citation_validator_node,
    final_quality_checker_node,
    report_generator_node,
    research_planner_node,
    research_synthesizer_node,
    topic_analyzer_node,
    web_researcher_node,
)
from app.graph.state import ResearchState
from app.graph.workflow import build_research_graph, run_research
from app.models.schemas import WorkflowStatus
from app.services.llm import LLMService
from app.services.search import SearchService


def _run(coro):
    return asyncio.run(coro)


class TestRequiredEdgeCases:
    """Explicitly tests all 7 required cases from Section 9 of the prompt."""

    # 1. Successful research workflow
    def test_successful_research_workflow(self):
        state = _run(run_research(topic="Graphene in Battery Technology", depth="basic"))
        assert state["workflow_status"] == WorkflowStatus.COMPLETED.value
        assert len(state["retrieved_documents"]) > 0
        assert len(state["synthesized_findings"]) > 0
        assert state["quality_check_results"]["is_valid"] is True
        assert "Graphene in Battery Technology" in state["final_report"]
        assert "References" in state["final_report"]

    # 2. Empty or invalid research topic
    def test_empty_or_invalid_research_topic(self):
        # Empty string
        empty_state = _run(run_research(topic="", depth="basic"))
        assert empty_state["workflow_status"] == WorkflowStatus.FAILED.value
        assert "empty" in empty_state["error_message"].lower()

        # Whitespace-only string
        ws_state = _run(run_research(topic="   ", depth="basic"))
        assert ws_state["workflow_status"] == WorkflowStatus.FAILED.value

    # 3. Search API failure
    def test_search_api_failure(self):
        with patch.object(SearchService, "search", side_effect=Exception("Tavily API Timeout 504")):
            state: ResearchState = {
                "topic": "Superconductors",
                "search_queries": ["high temp superconductors"],
                "research_retry_count": 0,
            }
            # Node should not crash; it catches exception and falls back to fallback sources
            out = _run(web_researcher_node(state))
            assert "retrieved_documents" in out
            assert len(out["retrieved_documents"]) > 0

    # 4. No relevant sources found
    def test_no_relevant_sources_found(self):
        with patch.object(SearchService, "search", return_value=[]):
            state: ResearchState = {
                "topic": "Obscure Unsearchable Term 999XYZ",
                "search_queries": ["obscure 999xyz query"],
                "research_retry_count": 0,
            }
            # When search returns 0 results, fallback demo sources ensure pipeline viability
            out = _run(web_researcher_node(state))
            assert len(out["retrieved_documents"]) > 0
            assert len(out["source_registry"]) > 0

    # 5. Citation validation failure
    def test_citation_validation_failure(self):
        state: ResearchState = {
            "synthesized_findings": [
                {
                    "finding": "Fabricated claim with non-existent source",
                    "supporting_source_ids": ["non-existent-source-id"],
                }
            ],
            "source_registry": {"valid-src-1": {"title": "Legit Source"}},
            "research_retry_count": 0,
        }
        out = _run(citation_validator_node(state))
        assert out["evidence_sufficient"] is False
        assert out["research_retry_count"] == 1
        assert out["citation_validation_results"][0]["is_supported"] is False

    # 6. Report generation failure
    def test_report_generation_failure(self):
        with patch.object(LLMService, "generate", side_effect=Exception("OpenAI Rate Limit 429")):
            state: ResearchState = {
                "topic": "Carbon Nanotubes",
                "research_depth": "standard",
                "research_specification": {},
                "synthesized_findings": [],
                "source_registry": {},
                "identified_gaps": [],
            }
            # Node should handle error and supply fallback report rather than crashing
            out = _run(report_generator_node(state))
            assert "final_report" in out
            assert len(out["final_report"]) > 100

    # 7. Maximum retry limit reached
    def test_maximum_retry_limit_reached(self):
        settings = get_settings()
        # Max retries reached for citation validator
        state: ResearchState = {
            "synthesized_findings": [
                {"finding": "Unverified claim", "supporting_source_ids": ["src-ghost"]}
            ],
            "source_registry": {},
            "research_retry_count": settings.max_research_retries,
        }
        out = _run(citation_validator_node(state))
        # Once retry count reaches maximum, evidence_sufficient becomes True to avoid infinite loops
        assert out["evidence_sufficient"] is True
        # Routing should proceed to report generator
        route = route_citation_validation(out)
        assert route == "proceed_to_report"

        # Max retries reached for quality checker
        qc_state: ResearchState = {
            "final_report": "Incomplete report missing sections",
            "report_retry_count": settings.max_report_retries,
        }
        qc_out = _run(final_quality_checker_node(qc_state))
        # Should be marked valid or proceed to completion
        assert qc_out["quality_check_results"]["is_valid"] is True
        route_qc = route_quality_check(qc_out)
        assert route_qc == "complete_workflow"
