"""Pydantic models for API requests and responses."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Enums ────────────────────────────────────────────────────


class ResearchDepth(str, Enum):
    """Depth of the research investigation."""

    BASIC = "basic"
    STANDARD = "standard"
    COMPREHENSIVE = "comprehensive"


class OutputFormat(str, Enum):
    """Output format for the research report."""

    MARKDOWN = "markdown"
    PDF = "pdf"


class WorkflowStatus(str, Enum):
    """Current status of the research workflow."""

    PENDING = "pending"
    ANALYZING_TOPIC = "analyzing_topic"
    PLANNING_RESEARCH = "planning_research"
    SEARCHING_SOURCES = "searching_sources"
    SYNTHESIZING_FINDINGS = "synthesizing_findings"
    VALIDATING_CITATIONS = "validating_citations"
    GENERATING_REPORT = "generating_report"
    CHECKING_QUALITY = "checking_quality"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Request Models ───────────────────────────────────────────


class ResearchRequest(BaseModel):
    """Request body to start a new research session."""

    topic: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="The research topic to investigate",
    )
    depth: ResearchDepth = Field(
        default=ResearchDepth.STANDARD,
        description="Depth of the research investigation",
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="Desired output format for the report",
    )


# ── Sub-models (used in responses) ──────────────────────────


class ResearchQuestion(BaseModel):
    """A single research question with its associated search query."""

    question: str
    search_query: str
    priority: int = Field(default=1, ge=1, le=10)


class SourceDocument(BaseModel):
    """A retrieved source document."""

    source_id: str
    title: str
    url: str
    snippet: str
    published_date: Optional[str] = None
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)


class SynthesizedFinding(BaseModel):
    """A finding synthesized from multiple sources."""

    finding: str
    supporting_source_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    theme: str = ""


class CitationValidationResult(BaseModel):
    """Result of validating a single citation."""

    claim: str
    is_supported: bool
    supporting_sources: list[str] = Field(default_factory=list)
    notes: str = ""


class QualityCheckResult(BaseModel):
    """Result of the final quality check."""

    is_valid: bool
    issues: list[str] = Field(default_factory=list)
    score: float = Field(default=0.0, ge=0.0, le=1.0)


# ── Response Models ──────────────────────────────────────────


class ResearchResponse(BaseModel):
    """Response with research session overview."""

    research_id: str
    topic: str
    depth: ResearchDepth
    output_format: OutputFormat
    status: WorkflowStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    error_message: Optional[str] = None


class ResearchDetailResponse(ResearchResponse):
    """Detailed response including questions, sources, and findings."""

    research_questions: list[ResearchQuestion] = Field(default_factory=list)
    sources: list[SourceDocument] = Field(default_factory=list)
    findings: list[SynthesizedFinding] = Field(default_factory=list)
    quality_check: Optional[QualityCheckResult] = None


class ReportResponse(BaseModel):
    """Response containing the final research report."""

    research_id: str
    topic: str
    report_content: str
    output_format: OutputFormat
    generated_at: datetime


class ResearchHistoryResponse(BaseModel):
    """Response for listing previous research sessions."""

    sessions: list[ResearchResponse] = Field(default_factory=list)
    total: int = 0
