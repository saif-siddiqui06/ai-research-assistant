"""FastAPI route handlers for research assistant endpoints."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Response, status
from fastapi.responses import PlainTextResponse

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.database import (
    count_sessions,
    create_session,
    delete_session,
    get_all_sessions,
    get_session,
    update_session,
)
from app.graph.workflow import run_research
from app.models.schemas import (
    OutputFormat,
    ReportResponse,
    ResearchDetailResponse,
    ResearchHistoryResponse,
    ResearchRequest,
    ResearchResponse,
    WorkflowStatus,
)
from app.services.pdf_export import markdown_to_pdf_bytes

logger = get_logger(__name__)
router = APIRouter(prefix="/research", tags=["Research"])


async def _execute_research_task(
    research_id: str,
    topic: str,
    depth: str,
    output_format: str,
) -> None:
    """Background task that executes the LangGraph research workflow and updates the DB."""
    logger.info("Background workflow task started for research_id: %s", research_id)
    try:
        await update_session(research_id, status=WorkflowStatus.ANALYZING_TOPIC.value)

        # Execute LangGraph workflow
        final_state = await run_research(
            topic=topic,
            depth=depth,
            output_format=output_format,
            research_id=research_id,
        )

        final_status = final_state.get("workflow_status", WorkflowStatus.COMPLETED.value)
        final_report = final_state.get("final_report", "")
        error_msg = final_state.get("error_message")

        # Convert source_registry dict to list of docs
        sources_list = list(final_state.get("source_registry", {}).values())

        await update_session(
            research_id,
            status=final_status,
            specification=final_state.get("research_specification"),
            questions=final_state.get("research_questions"),
            sources=sources_list,
            findings=final_state.get("synthesized_findings"),
            quality_check=final_state.get("quality_check_results"),
            report=final_report,
            error_message=error_msg,
        )

        # Persist report file to reports directory
        if final_report:
            settings = get_settings()
            report_file = settings.reports_dir / f"{research_id}.md"
            report_file.write_text(final_report, encoding="utf-8")
            logger.info("Saved report file: %s", report_file)

        logger.info("Background workflow completed for research_id: %s (status: %s)", research_id, final_status)
    except Exception as exc:
        logger.error("Background workflow exception for research_id %s: %s", research_id, exc, exc_info=True)
        await update_session(
            research_id,
            status=WorkflowStatus.FAILED.value,
            error_message=str(exc),
        )


# ── 1. POST /research ────────────────────────────────────────


@router.post(
    "",
    response_model=ResearchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start a new research session",
)
async def start_research(
    request: ResearchRequest,
    background_tasks: BackgroundTasks,
) -> ResearchResponse:
    """Initiate an automated research session for a given topic."""
    research_id = str(uuid.uuid4())
    logger.info("Received research request for topic '%s' (ID: %s)", request.topic, research_id)

    # Initialize record in DB
    session = await create_session(
        research_id=research_id,
        topic=request.topic,
        depth=request.depth.value,
        output_format=request.output_format.value,
        status=WorkflowStatus.PENDING.value,
    )

    # Trigger async background workflow
    background_tasks.add_task(
        _execute_research_task,
        research_id=research_id,
        topic=request.topic,
        depth=request.depth.value,
        output_format=request.output_format.value,
    )

    return ResearchResponse(
        research_id=session["research_id"],
        topic=session["topic"],
        depth=request.depth,
        output_format=request.output_format,
        status=WorkflowStatus.PENDING,
        created_at=datetime.fromisoformat(session["created_at"]),
        updated_at=datetime.fromisoformat(session["updated_at"]),
    )


# ── 2. GET /research/history (literal route defined before parameterized routes) ──


@router.get(
    "/history",
    response_model=ResearchHistoryResponse,
    summary="Retrieve previous research sessions",
)
async def get_research_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResearchHistoryResponse:
    """List past research sessions with pagination."""
    sessions = await get_all_sessions(limit=limit, offset=offset)
    total = await count_sessions()

    parsed = [
        ResearchResponse(
            research_id=s["research_id"],
            topic=s["topic"],
            depth=s["depth"],
            output_format=s["output_format"],
            status=s["status"],
            created_at=datetime.fromisoformat(s["created_at"]),
            updated_at=datetime.fromisoformat(s["updated_at"]) if s.get("updated_at") else None,
            error_message=s.get("error_message"),
        )
        for s in sessions
    ]

    return ResearchHistoryResponse(sessions=parsed, total=total)


# ── 3. GET /research/{research_id} ───────────────────────────


@router.get(
    "/{research_id}",
    response_model=ResearchDetailResponse,
    summary="Retrieve research session details and status",
)
async def get_research_status(research_id: str) -> ResearchDetailResponse:
    """Get the current progress, questions, sources, and findings for a research session."""
    session = await get_session(research_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{research_id}' not found.",
        )

    return ResearchDetailResponse(
        research_id=session["research_id"],
        topic=session["topic"],
        depth=session["depth"],
        output_format=session["output_format"],
        status=session["status"],
        created_at=datetime.fromisoformat(session["created_at"]),
        updated_at=datetime.fromisoformat(session["updated_at"]) if session.get("updated_at") else None,
        error_message=session.get("error_message"),
        research_questions=session.get("questions") or [],
        sources=session.get("sources") or [],
        findings=session.get("findings") or [],
        quality_check=session.get("quality_check"),
    )


# ── 4. GET /research/{research_id}/report ────────────────────


@router.get(
    "/{research_id}/report",
    summary="Retrieve the generated research report",
)
async def get_research_report(
    research_id: str,
    download: bool = Query(default=False, description="Download as attachment file"),
    format: Optional[str] = Query(default=None, description="markdown or pdf"),
) -> Any:
    """Retrieve the completed report in Markdown or PDF format."""
    session = await get_session(research_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{research_id}' not found.",
        )

    report_text = session.get("report")
    if not report_text:
        current_status = session.get("status")
        if current_status == WorkflowStatus.FAILED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Research failed: {session.get('error_message')}",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Report is not ready yet. Current status: '{current_status}'.",
        )

    desired_format = format or session.get("output_format", "markdown")

    # PDF download requested
    if desired_format == "pdf" and download:
        pdf_bytes = markdown_to_pdf_bytes(report_text)
        if pdf_bytes:
            filename = f"report-{research_id[:8]}.pdf"
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

    # Markdown file download requested
    if download:
        filename = f"report-{research_id[:8]}.md"
        return Response(
            content=report_text,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # Standard JSON response
    return ReportResponse(
        research_id=session["research_id"],
        topic=session["topic"],
        report_content=report_text,
        output_format=session["output_format"],
        generated_at=datetime.fromisoformat(session["updated_at"]),
    )


# ── 5. DELETE /research/{research_id} ────────────────────────


@router.delete(
    "/{research_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a research session",
)
async def delete_research_session(research_id: str) -> dict[str, Any]:
    """Delete a research session from SQLite and remove associated report files."""
    deleted = await delete_session(research_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{research_id}' not found.",
        )

    # Remove file if present
    settings = get_settings()
    report_file = settings.reports_dir / f"{research_id}.md"
    if report_file.exists():
        report_file.unlink(missing_ok=True)

    logger.info("Deleted research session: %s", research_id)
    return {
        "message": f"Research session '{research_id}' successfully deleted.",
        "research_id": research_id,
    }
