"""ResearchState definition for LangGraph workflow orchestration."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Optional, TypedDict


def merge_dicts(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Reducer that merges two dictionaries."""
    res = dict(a)
    res.update(b)
    return res


def append_unique_docs(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Reducer that appends incoming documents avoiding URL or source_id duplicates."""
    seen_ids = {doc.get("source_id") for doc in existing if doc.get("source_id")}
    seen_urls = {doc.get("url") for doc in existing if doc.get("url")}
    merged = list(existing)

    for doc in incoming:
        sid = doc.get("source_id")
        url = doc.get("url")
        if sid and sid in seen_ids:
            continue
        if url and url in seen_urls:
            continue
        if sid:
            seen_ids.add(sid)
        if url:
            seen_urls.add(url)
        merged.append(doc)

    return merged


class ResearchState(TypedDict, total=False):
    """The central state dictionary passed between LangGraph nodes."""

    # Session identifiers & user inputs
    research_id: str
    topic: str
    research_depth: str
    output_format: str

    # Node 1: Topic Analyzer output
    research_specification: dict[str, Any]

    # Node 2: Research Planner output
    research_questions: list[dict[str, Any]]
    search_queries: list[str]

    # Node 3: Web Researcher output (accumulated via reducers across retries)
    retrieved_documents: Annotated[list[dict[str, Any]], append_unique_docs]
    source_registry: Annotated[dict[str, dict[str, Any]], merge_dicts]

    # Node 4: Research Synthesizer output
    synthesized_findings: list[dict[str, Any]]
    identified_themes: list[str]
    identified_gaps: list[str]

    # Node 5: Citation Validator output
    citation_validation_results: list[dict[str, Any]]
    evidence_sufficient: bool

    # Node 6: Report Generator output
    final_report: str

    # Node 7: Final Quality Checker output
    quality_check_results: dict[str, Any]

    # Flow control, counters and lifecycle tracking
    research_retry_count: int
    report_retry_count: int
    workflow_status: str
    error_message: Optional[str]
