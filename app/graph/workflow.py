"""Workflow graph assembly and execution entrypoints for LangGraph."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.core.logging import get_logger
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
from app.models.schemas import WorkflowStatus

logger = get_logger(__name__)


def build_research_graph(checkpointer: Optional[Any] = None) -> Any:
    """Build and compile the LangGraph research workflow.

    Args:
        checkpointer: Optional LangGraph checkpointer for persistence. Defaults to MemorySaver.

    Returns:
        Compiled LangGraph workflow runnable.
    """
    workflow = StateGraph(ResearchState)

    # 1. Add all workflow nodes
    workflow.add_node("topic_analyzer", topic_analyzer_node)
    workflow.add_node("research_planner", research_planner_node)
    workflow.add_node("web_researcher", web_researcher_node)
    workflow.add_node("research_synthesizer", research_synthesizer_node)
    workflow.add_node("citation_validator", citation_validator_node)
    workflow.add_node("report_generator", report_generator_node)
    workflow.add_node("final_quality_checker", final_quality_checker_node)

    # 2. Add edges & conditional routing
    workflow.add_edge(START, "topic_analyzer")

    workflow.add_conditional_edges(
        "topic_analyzer",
        route_topic_analysis,
        {
            "proceed_to_planner": "research_planner",
            "terminate_error": END,
        },
    )

    workflow.add_edge("research_planner", "web_researcher")
    workflow.add_edge("web_researcher", "research_synthesizer")
    workflow.add_edge("research_synthesizer", "citation_validator")

    # Conditional edge: Insufficient evidence -> retry web researcher OR proceed
    workflow.add_conditional_edges(
        "citation_validator",
        route_citation_validation,
        {
            "retry_research": "web_researcher",
            "proceed_to_report": "report_generator",
        },
    )

    workflow.add_edge("report_generator", "final_quality_checker")

    # Conditional edge: Quality check failed -> retry report generator OR complete
    workflow.add_conditional_edges(
        "final_quality_checker",
        route_quality_check,
        {
            "retry_report": "report_generator",
            "complete_workflow": END,
        },
    )

    # Use MemorySaver by default to fulfill checkpointing requirement
    cp = checkpointer if checkpointer is not None else MemorySaver()
    compiled_app = workflow.compile(checkpointer=cp)
    logger.info("LangGraph research workflow compiled successfully with checkpointing.")
    return compiled_app


# Cached singleton graph instance
_cached_graph = None


def get_graph() -> Any:
    """Return a compiled singleton research graph."""
    global _cached_graph
    if _cached_graph is None:
        _cached_graph = build_research_graph()
    return _cached_graph


async def run_research(
    topic: str,
    depth: str = "standard",
    output_format: str = "markdown",
    research_id: Optional[str] = None,
) -> ResearchState:
    """Run the complete research workflow asynchronously.

    Args:
        topic: The user's research topic.
        depth: basic, standard, or comprehensive.
        output_format: markdown or pdf.
        research_id: Optional UUID string. Generated if omitted.

    Returns:
        The final ResearchState after execution.
    """
    rid = research_id or str(uuid.uuid4())
    logger.info("Starting research run [%s] for topic: '%s'", rid, topic)

    graph = get_graph()
    initial_state: ResearchState = {
        "research_id": rid,
        "topic": topic,
        "research_depth": depth,
        "output_format": output_format,
        "research_specification": {},
        "research_questions": [],
        "search_queries": [],
        "retrieved_documents": [],
        "source_registry": {},
        "synthesized_findings": [],
        "identified_themes": [],
        "identified_gaps": [],
        "citation_validation_results": [],
        "final_report": "",
        "quality_check_results": {},
        "research_retry_count": 0,
        "report_retry_count": 0,
        "workflow_status": WorkflowStatus.PENDING.value,
        "error_message": None,
        "evidence_sufficient": True,
    }

    config = {"configurable": {"thread_id": rid}}
    final_output = await graph.ainvoke(initial_state, config=config)
    return final_output
