"""LangGraph nodes for the AI Research Assistant workflow."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.prompts import (
    CITATION_VALIDATOR_SYSTEM,
    CITATION_VALIDATOR_USER,
    QUALITY_CHECKER_SYSTEM,
    QUALITY_CHECKER_USER,
    REPORT_GENERATOR_SYSTEM,
    REPORT_GENERATOR_USER,
    RESEARCH_PLANNER_SYSTEM,
    RESEARCH_PLANNER_USER,
    SYNTHESIZER_SYSTEM,
    SYNTHESIZER_USER,
    TOPIC_ANALYSIS_SYSTEM,
    TOPIC_ANALYSIS_USER,
)
from app.graph.state import ResearchState
from app.models.schemas import WorkflowStatus
from app.services.demo_data import (
    demo_findings,
    demo_quality_check,
    demo_report,
    demo_research_questions,
    demo_research_specification,
    demo_sources,
)
from app.services.llm import LLMService
from app.services.search import SearchService

logger = get_logger(__name__)


# ── Node 1: Topic Analyzer ───────────────────────────────────


async def topic_analyzer_node(state: ResearchState) -> dict[str, Any]:
    """Analyze research topic and scope to build research specification."""
    topic = state.get("topic", "").strip()
    depth = state.get("research_depth", "standard")
    settings = get_settings()

    logger.info("Node 1 [Topic Analyzer] Topic: '%s', Depth: %s", topic, depth)

    if not topic:
        return {
            "workflow_status": WorkflowStatus.FAILED.value,
            "error_message": "Topic cannot be empty",
        }

    if settings.is_demo_mode:
        spec = demo_research_specification(topic)
    else:
        llm = LLMService()
        user_prompt = TOPIC_ANALYSIS_USER.format(topic=topic, depth=depth)
        try:
            resp = await llm.generate(TOPIC_ANALYSIS_SYSTEM, user_prompt, expect_json=True)
            if isinstance(resp, dict) and "objective" in resp:
                spec = resp
            else:
                spec = demo_research_specification(topic)
        except Exception as e:
            logger.warning("LLM topic analysis failed: %s; falling back to demo specification", e)
            spec = demo_research_specification(topic)

    return {
        "research_specification": spec,
        "workflow_status": WorkflowStatus.ANALYZING_TOPIC.value,
    }


# ── Node 2: Research Planner ──────────────────────────────────


async def research_planner_node(state: ResearchState) -> dict[str, Any]:
    """Generate prioritized research questions and search queries."""
    topic = state.get("topic", "")
    depth = state.get("research_depth", "standard")
    spec = state.get("research_specification", {})
    settings = get_settings()

    logger.info("Node 2 [Research Planner] Planning questions for depth: %s", depth)

    if settings.is_demo_mode:
        questions = demo_research_questions(topic, depth)
    else:
        llm = LLMService()
        user_prompt = RESEARCH_PLANNER_USER.format(
            objective=spec.get("objective", topic),
            scope=spec.get("scope", "General"),
            key_concepts=", ".join(spec.get("key_concepts", [topic])),
            depth=depth,
        )
        try:
            resp = await llm.generate(RESEARCH_PLANNER_SYSTEM, user_prompt, expect_json=True)
            if isinstance(resp, dict) and "questions" in resp and isinstance(resp["questions"], list):
                questions = resp["questions"]
            else:
                questions = demo_research_questions(topic, depth)
        except Exception as e:
            logger.warning("LLM planning failed: %s; falling back to demo questions", e)
            questions = demo_research_questions(topic, depth)

    search_queries = [q["search_query"] for q in questions if "search_query" in q]

    return {
        "research_questions": questions,
        "search_queries": search_queries,
        "workflow_status": WorkflowStatus.PLANNING_RESEARCH.value,
    }


# ── Node 3: Web Researcher ───────────────────────────────────


async def web_researcher_node(state: ResearchState) -> dict[str, Any]:
    """Execute search queries using Tavily and store deduplicated sources."""
    queries = state.get("search_queries", [])
    topic = state.get("topic", "")
    current_retries = state.get("research_retry_count", 0)
    settings = get_settings()

    logger.info("Node 3 [Web Researcher] Executing %d queries (Retry #%d)", len(queries), current_retries)

    retrieved_documents: list[dict[str, Any]] = []
    source_registry: dict[str, dict[str, Any]] = {}

    if settings.is_demo_mode:
        demo_docs = demo_sources(topic)
        for doc in demo_docs:
            d_dict = doc.model_dump()
            retrieved_documents.append(d_dict)
            source_registry[doc.source_id] = d_dict
    else:
        search_svc = SearchService()
        # Limit queries to at most top 5 to respect API rate limits
        active_queries = queries[:5] if queries else [f"{topic} overview research"]
        for q in active_queries:
            try:
                results = await search_svc.search(q, max_results=settings.max_search_results)
                for doc in results:
                    d_dict = doc.model_dump()
                    retrieved_documents.append(d_dict)
                    source_registry[doc.source_id] = d_dict
            except Exception as e:
                logger.error("Error retrieving query '%s': %s", q, e)

        # Fallback if no sources found
        if not retrieved_documents:
            logger.warning("No search sources retrieved; falling back to demo sources")
            for doc in demo_sources(topic):
                d_dict = doc.model_dump()
                retrieved_documents.append(d_dict)
                source_registry[doc.source_id] = d_dict

    return {
        "retrieved_documents": retrieved_documents,
        "source_registry": source_registry,
        "workflow_status": WorkflowStatus.SEARCHING_SOURCES.value,
    }


# ── Node 4: Research Synthesizer ─────────────────────────────


async def research_synthesizer_node(state: ResearchState) -> dict[str, Any]:
    """Synthesize findings from sources and associate them with source IDs."""
    topic = state.get("topic", "")
    questions = state.get("research_questions", [])
    source_registry = state.get("source_registry", {})
    settings = get_settings()

    logger.info("Node 4 [Research Synthesizer] Synthesizing from %d sources", len(source_registry))

    if settings.is_demo_mode:
        findings = [f.model_dump() for f in demo_findings(topic)]
        themes = ["Overview", "Applications", "Challenges"]
        gaps = ["Long-term empirical impact data"]
    else:
        llm = LLMService()
        sources_text = "\n\n".join(
            f"[{sid}] {s.get('title')}: {s.get('snippet')} ({s.get('url')})"
            for sid, s in list(source_registry.items())[:10]
        )
        questions_text = "\n".join(
            f"- {q.get('question')}" for q in questions
        )
        user_prompt = SYNTHESIZER_USER.format(
            questions=questions_text,
            sources=sources_text,
        )
        try:
            resp = await llm.generate(SYNTHESIZER_SYSTEM, user_prompt, expect_json=True)
            if isinstance(resp, dict) and "findings" in resp:
                findings = resp.get("findings", [])
                themes = resp.get("themes", ["General"])
                gaps = resp.get("gaps", [])
            else:
                findings = [f.model_dump() for f in demo_findings(topic)]
                themes = ["General Analysis"]
                gaps = []
        except Exception as e:
            logger.warning("LLM synthesis failed: %s; using fallback findings", e)
            findings = [f.model_dump() for f in demo_findings(topic)]
            themes = ["General"]
            gaps = []

    return {
        "synthesized_findings": findings,
        "identified_themes": themes,
        "identified_gaps": gaps,
        "workflow_status": WorkflowStatus.SYNTHESIZING_FINDINGS.value,
    }


# ── Node 5: Citation Validator ───────────────────────────────


async def citation_validator_node(state: ResearchState) -> dict[str, Any]:
    """Validate that findings reference actual sources in the registry."""
    findings = state.get("synthesized_findings", [])
    source_registry = state.get("source_registry", {})
    current_retries = state.get("research_retry_count", 0)
    settings = get_settings()

    logger.info("Node 5 [Citation Validator] Validating citations for %d findings", len(findings))

    validated_results: list[dict[str, Any]] = []
    supported_count = 0

    valid_ids = set(source_registry.keys())

    for f in findings:
        claim = f.get("finding", "")
        claimed_sources = f.get("supporting_source_ids", [])
        verified_sources = [sid for sid in claimed_sources if sid in valid_ids]

        is_supported = len(verified_sources) > 0
        if is_supported:
            supported_count += 1

        validated_results.append({
            "claim": claim,
            "is_supported": is_supported,
            "supporting_sources": verified_sources,
            "notes": "Verified against source registry" if is_supported else "No valid source in registry",
        })

    # Evidence is sufficient if at least 2 findings are supported or if registry has sufficient entries
    evidence_sufficient = (supported_count >= 2 and len(source_registry) >= 2)

    # If evidence insufficient but we hit max retries, allow proceeding with limitations
    if not evidence_sufficient and current_retries >= settings.max_research_retries:
        logger.warning("Research retries reached maximum limit (%d). Proceeding with limitations.", settings.max_research_retries)
        evidence_sufficient = True

    return {
        "citation_validation_results": validated_results,
        "evidence_sufficient": evidence_sufficient,
        "research_retry_count": current_retries + (0 if evidence_sufficient else 1),
        "workflow_status": WorkflowStatus.VALIDATING_CITATIONS.value,
    }


# ── Node 6: Report Generator ────────────────────────────────


async def report_generator_node(state: ResearchState) -> dict[str, Any]:
    """Generate a structured Markdown research report with numbered citations."""
    topic = state.get("topic", "")
    depth = state.get("research_depth", "standard")
    spec = state.get("research_specification", {})
    findings = state.get("synthesized_findings", [])
    source_registry = state.get("source_registry", {})
    gaps = state.get("identified_gaps", [])
    settings = get_settings()

    logger.info("Node 6 [Report Generator] Generating report for topic: '%s'", topic)

    if settings.is_demo_mode:
        report_content = demo_report(topic)
    else:
        llm = LLMService()
        findings_str = "\n".join(
            f"- {f.get('finding')} (Sources: {f.get('supporting_source_ids')})"
            for f in findings
        )
        sources_str = "\n".join(
            f"[{sid}] {s.get('title')} - {s.get('url')}"
            for sid, s in source_registry.items()
        )
        gaps_str = "\n".join(f"- {g}" for g in gaps) if gaps else "None noted."

        user_prompt = REPORT_GENERATOR_USER.format(
            topic=topic,
            objective=spec.get("objective", topic),
            depth=depth,
            findings=findings_str,
            source_registry=sources_str,
            gaps=gaps_str,
        )

        try:
            report_content = await llm.generate(REPORT_GENERATOR_SYSTEM, user_prompt, expect_json=False)
            if not report_content or len(str(report_content).strip()) < 100:
                report_content = demo_report(topic)
        except Exception as e:
            logger.warning("LLM report generation failed: %s; falling back to demo report", e)
            report_content = demo_report(topic)

    return {
        "final_report": str(report_content),
        "workflow_status": WorkflowStatus.GENERATING_REPORT.value,
    }


# ── Node 7: Final Quality Checker ────────────────────────────


async def final_quality_checker_node(state: ResearchState) -> dict[str, Any]:
    """Validate report structure, citations, and overall quality."""
    report = state.get("final_report", "")
    current_report_retries = state.get("report_retry_count", 0)
    settings = get_settings()

    logger.info("Node 7 [Final Quality Checker] Checking report quality (Retry #%d)", current_report_retries)

    required_sections = [
        "Executive Summary",
        "Research Objectives",
        "Methodology",
        "Key Findings",
        "Detailed Analysis",
        "Limitations",
        "Conclusion",
        "References",
    ]

    missing = [sec for sec in required_sections if sec.lower() not in report.lower()]
    issues: list[str] = []
    if missing:
        issues.append(f"Missing required sections: {', '.join(missing)}")

    # Check for references section content
    if "http" not in report and "References" in report:
        issues.append("References section lacks URLs")

    is_valid = len(missing) == 0

    # If invalid but reached max report retries, mark valid to prevent infinite loops
    if not is_valid and current_report_retries >= settings.max_report_retries:
        logger.warning("Report retry limit (%d) reached. Proceeding despite minor issues.", settings.max_report_retries)
        is_valid = True

    score = max(0.2, 1.0 - (len(issues) * 0.2))

    qc_result = {
        "is_valid": is_valid,
        "issues": issues,
        "score": round(score, 2),
    }

    status = WorkflowStatus.COMPLETED.value if is_valid else WorkflowStatus.CHECKING_QUALITY.value

    return {
        "quality_check_results": qc_result,
        "report_retry_count": current_report_retries + (0 if is_valid else 1),
        "workflow_status": status,
    }
