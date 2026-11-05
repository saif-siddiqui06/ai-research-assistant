"""Conditional routing edges for the LangGraph research workflow."""

from __future__ import annotations

from typing import Literal

from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.state import ResearchState
from app.models.schemas import WorkflowStatus

logger = get_logger(__name__)


def route_topic_analysis(
    state: ResearchState,
) -> Literal["proceed_to_planner", "terminate_error"]:
    """Determine if topic analysis succeeded or should fail gracefully."""
    if state.get("workflow_status") == WorkflowStatus.FAILED.value:
        logger.warning("Topic analysis failed; routing to error termination.")
        return "terminate_error"
    return "proceed_to_planner"


def route_citation_validation(
    state: ResearchState,
) -> Literal["retry_research", "proceed_to_report"]:
    """Route after citation validation: retry research or proceed to report."""
    evidence_sufficient = state.get("evidence_sufficient", True)
    retry_count = state.get("research_retry_count", 0)
    settings = get_settings()

    if not evidence_sufficient and retry_count <= settings.max_research_retries:
        logger.info(
            "Evidence insufficient. Routing back to Web Researcher (Attempt %d/%d).",
            retry_count,
            settings.max_research_retries,
        )
        return "retry_research"

    logger.info("Evidence sufficient or retry limit reached. Proceeding to Report Generator.")
    return "proceed_to_report"


def route_quality_check(
    state: ResearchState,
) -> Literal["retry_report", "complete_workflow"]:
    """Route after quality check: regenerate report or complete."""
    qc = state.get("quality_check_results", {})
    is_valid = qc.get("is_valid", True)
    report_retries = state.get("report_retry_count", 0)
    settings = get_settings()

    if not is_valid and report_retries <= settings.max_report_retries:
        logger.info(
            "Report quality check failed. Routing back to Report Generator (Attempt %d/%d).",
            report_retries,
            settings.max_report_retries,
        )
        return "retry_report"

    logger.info("Quality check passed or retry limit reached. Completing workflow.")
    return "complete_workflow"
