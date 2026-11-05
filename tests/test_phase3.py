"""Tests for Phase 3 — LangGraph StateGraph, Nodes, Edges, and End-to-End Workflow."""

from __future__ import annotations

import asyncio
import pytest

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
from app.graph.state import append_unique_docs, merge_dicts, ResearchState
from app.graph.workflow import build_research_graph, run_research
from app.models.schemas import WorkflowStatus


def _run(coro):
    return asyncio.run(coro)


# ── Reducer Tests ────────────────────────────────────────────


class TestReducers:
    def test_merge_dicts(self):
        a = {"s1": {"title": "Doc 1"}}
        b = {"s2": {"title": "Doc 2"}}
        merged = merge_dicts(a, b)
        assert "s1" in merged and "s2" in merged
        assert len(merged) == 2

    def test_append_unique_docs_deduplication(self):
        existing = [{"source_id": "s1", "url": "https://a.com"}]
        incoming = [
            {"source_id": "s1", "url": "https://a.com"},  # Duplicate
            {"source_id": "s2", "url": "https://b.com"},  # New
        ]
        res = append_unique_docs(existing, incoming)
        assert len(res) == 2
        assert res[1]["source_id"] == "s2"


# ── Individual Node Tests ────────────────────────────────────


class TestNodes:
    def test_topic_analyzer_node_success(self):
        state: ResearchState = {"topic": "Autonomous Vehicles", "research_depth": "standard"}
        out = _run(topic_analyzer_node(state))
        assert "research_specification" in out
        assert out["workflow_status"] == WorkflowStatus.ANALYZING_TOPIC.value
        assert "Autonomous Vehicles" in out["research_specification"]["objective"]

    def test_topic_analyzer_empty_topic_fails(self):
        state: ResearchState = {"topic": "", "research_depth": "standard"}
        out = _run(topic_analyzer_node(state))
        assert out["workflow_status"] == WorkflowStatus.FAILED.value
        assert "empty" in out["error_message"]

    def test_research_planner_node(self):
        state: ResearchState = {
            "topic": "Renewable Energy",
            "research_depth": "basic",
            "research_specification": {"objective": "Study solar & wind"},
        }
        out = _run(research_planner_node(state))
        assert "research_questions" in out
        assert len(out["research_questions"]) == 5
        assert len(out["search_queries"]) == 5

    def test_web_researcher_node(self):
        state: ResearchState = {
            "topic": "Quantum Computing",
            "search_queries": ["quantum computing algorithms"],
            "research_retry_count": 0,
        }
        out = _run(web_researcher_node(state))
        assert "retrieved_documents" in out
        assert len(out["retrieved_documents"]) > 0
        assert "source_registry" in out
        assert len(out["source_registry"]) > 0

    def test_research_synthesizer_node(self):
        state: ResearchState = {
            "topic": "AI Ethics",
            "research_questions": [{"question": "What are risks?"}],
            "source_registry": {
                "src-1": {"title": "Doc 1", "snippet": "Risks of AI", "url": "https://a.com"}
            },
        }
        out = _run(research_synthesizer_node(state))
        assert "synthesized_findings" in out
        assert len(out["synthesized_findings"]) > 0
        assert "identified_themes" in out

    def test_citation_validator_node_sufficient(self):
        state: ResearchState = {
            "synthesized_findings": [
                {"finding": "Finding 1", "supporting_source_ids": ["src-1"]},
                {"finding": "Finding 2", "supporting_source_ids": ["src-2"]},
            ],
            "source_registry": {
                "src-1": {"title": "Doc 1"},
                "src-2": {"title": "Doc 2"},
            },
            "research_retry_count": 0,
        }
        out = _run(citation_validator_node(state))
        assert out["evidence_sufficient"] is True
        assert len(out["citation_validation_results"]) == 2

    def test_citation_validator_insufficient_triggers_retry(self):
        state: ResearchState = {
            "synthesized_findings": [
                {"finding": "Finding 1", "supporting_source_ids": ["src-missing"]},
            ],
            "source_registry": {},
            "research_retry_count": 0,
        }
        out = _run(citation_validator_node(state))
        assert out["evidence_sufficient"] is False
        assert out["research_retry_count"] == 1

    def test_report_generator_node(self):
        state: ResearchState = {
            "topic": "Robotics",
            "research_depth": "standard",
            "research_specification": {},
            "synthesized_findings": [],
            "source_registry": {},
            "identified_gaps": [],
        }
        out = _run(report_generator_node(state))
        assert "final_report" in out
        assert "Robotics" in out["final_report"]
        assert "Executive Summary" in out["final_report"]

    def test_final_quality_checker_valid(self):
        valid_report = """
# Title
## Executive Summary
Overview
## Research Objectives
Goals
## Methodology
Steps
## Key Findings
Results [1]
## Detailed Analysis
Deep dive
## Limitations
Scope bounds
## Conclusion
Summary
## References
[1] Title https://example.com
"""
        state: ResearchState = {"final_report": valid_report, "report_retry_count": 0}
        out = _run(final_quality_checker_node(state))
        assert out["quality_check_results"]["is_valid"] is True
        assert out["workflow_status"] == WorkflowStatus.COMPLETED.value


# ── Edge Routing Tests ───────────────────────────────────────


class TestEdges:
    def test_route_topic_analysis_success(self):
        state: ResearchState = {"workflow_status": WorkflowStatus.ANALYZING_TOPIC.value}
        assert route_topic_analysis(state) == "proceed_to_planner"

    def test_route_topic_analysis_failure(self):
        state: ResearchState = {"workflow_status": WorkflowStatus.FAILED.value}
        assert route_topic_analysis(state) == "terminate_error"

    def test_route_citation_validation_retry(self):
        state: ResearchState = {"evidence_sufficient": False, "research_retry_count": 1}
        assert route_citation_validation(state) == "retry_research"

    def test_route_citation_validation_proceed(self):
        state: ResearchState = {"evidence_sufficient": True, "research_retry_count": 0}
        assert route_citation_validation(state) == "proceed_to_report"

    def test_route_quality_check_retry(self):
        state: ResearchState = {
            "quality_check_results": {"is_valid": False},
            "report_retry_count": 1,
        }
        assert route_quality_check(state) == "retry_report"

    def test_route_quality_check_complete(self):
        state: ResearchState = {
            "quality_check_results": {"is_valid": True},
            "report_retry_count": 0,
        }
        assert route_quality_check(state) == "complete_workflow"


# ── End-to-End Graph Execution Tests ─────────────────────────


class TestGraphExecution:
    def test_build_research_graph(self):
        graph = build_research_graph()
        assert graph is not None

    def test_full_workflow_execution(self):
        final_state = _run(run_research(topic="Edge AI", depth="basic"))
        assert final_state["workflow_status"] == WorkflowStatus.COMPLETED.value
        assert len(final_state["research_questions"]) == 5
        assert len(final_state["retrieved_documents"]) > 0
        assert len(final_state["final_report"]) > 100
        assert "References" in final_state["final_report"]
        assert final_state["quality_check_results"]["is_valid"] is True

    def test_workflow_with_empty_topic_terminates_gracefully(self):
        final_state = _run(run_research(topic="", depth="basic"))
        assert final_state["workflow_status"] == WorkflowStatus.FAILED.value
        assert final_state.get("error_message") is not None
