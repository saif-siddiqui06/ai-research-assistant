"""Mock / demo data used when API keys are unavailable.

All demo data is clearly labelled so users know it is synthetic.
"""

from __future__ import annotations

from app.models.schemas import (
    ResearchQuestion,
    SourceDocument,
    SynthesizedFinding,
    CitationValidationResult,
    QualityCheckResult,
)


DEMO_LABEL = "[DEMO MODE — synthetic data, not from live APIs]"


def demo_research_specification(topic: str) -> dict:
    """Return a mock research specification."""
    return {
        "objective": (
            f"{DEMO_LABEL} Investigate the key aspects, current state, "
            f"and future directions of: {topic}"
        ),
        "scope": f"A broad survey of {topic} covering definitions, applications, and trends.",
        "key_concepts": [topic, "applications", "trends", "challenges", "future directions"],
        "constraints": "Limited to publicly available English-language sources.",
    }


def demo_research_questions(topic: str, depth: str) -> list[dict]:
    """Return mock research questions scaled by depth."""
    base_questions = [
        {"question": f"What is {topic}?", "search_query": f"{topic} definition overview", "priority": 10},
        {"question": f"What are the main applications of {topic}?", "search_query": f"{topic} applications uses", "priority": 9},
        {"question": f"What are the current trends in {topic}?", "search_query": f"{topic} current trends 2024", "priority": 8},
        {"question": f"What are the key challenges facing {topic}?", "search_query": f"{topic} challenges problems", "priority": 7},
        {"question": f"What is the future outlook for {topic}?", "search_query": f"{topic} future predictions", "priority": 6},
        {"question": f"Who are the major contributors to {topic}?", "search_query": f"{topic} key researchers organizations", "priority": 5},
        {"question": f"How does {topic} compare to alternatives?", "search_query": f"{topic} comparison alternatives", "priority": 4},
        {"question": f"What ethical considerations surround {topic}?", "search_query": f"{topic} ethics concerns", "priority": 3},
        {"question": f"What regulations exist for {topic}?", "search_query": f"{topic} regulations policy", "priority": 2},
        {"question": f"What are recent breakthroughs in {topic}?", "search_query": f"{topic} recent breakthroughs discoveries", "priority": 1},
    ]
    count = {"basic": 5, "standard": 7, "comprehensive": 10}.get(depth, 7)
    return base_questions[:count]


def demo_search_results(query: str, max_results: int = 5) -> list[dict]:
    """Return mock search results for a query."""
    return [
        {
            "title": f"[DEMO] Overview of {query}",
            "url": f"https://demo.example.com/article/{i}",
            "content": (
                f"{DEMO_LABEL} This is a synthetic snippet for the search query '{query}'. "
                f"It provides general information about the topic for demonstration purposes. "
                f"Result {i} of {max_results}."
            ),
            "score": round(0.95 - i * 0.05, 2),
            "published_date": "2024-01-15",
        }
        for i in range(1, min(max_results, 4) + 1)
    ]


def demo_sources(topic: str) -> list[SourceDocument]:
    """Return a list of demo SourceDocument objects."""
    return [
        SourceDocument(
            source_id=f"src-{i}",
            title=f"[DEMO] {title}",
            url=f"https://demo.example.com/source/{i}",
            snippet=f"{DEMO_LABEL} Demo content about {topic} — {title.lower()}.",
            published_date="2024-01-15",
            relevance_score=round(0.95 - (i - 1) * 0.1, 2),
        )
        for i, title in enumerate(
            [
                f"Introduction to {topic}",
                f"Applications of {topic}",
                f"Future of {topic}",
                f"{topic} Challenges and Opportunities",
                f"{topic}: A Comprehensive Review",
            ],
            start=1,
        )
    ]


def demo_findings(topic: str) -> list[SynthesizedFinding]:
    """Return mock synthesized findings."""
    return [
        SynthesizedFinding(
            finding=f"{DEMO_LABEL} {topic} is a rapidly evolving field with significant impact.",
            supporting_source_ids=["src-1", "src-2"],
            confidence=0.85,
            theme="Overview",
        ),
        SynthesizedFinding(
            finding=f"{DEMO_LABEL} Key applications of {topic} span multiple industries.",
            supporting_source_ids=["src-2", "src-3"],
            confidence=0.80,
            theme="Applications",
        ),
        SynthesizedFinding(
            finding=f"{DEMO_LABEL} {topic} faces challenges including scalability and adoption.",
            supporting_source_ids=["src-4"],
            confidence=0.75,
            theme="Challenges",
        ),
    ]


def demo_citation_validations() -> list[CitationValidationResult]:
    """Return mock citation validation results."""
    return [
        CitationValidationResult(
            claim="The field is rapidly evolving.",
            is_supported=True,
            supporting_sources=["src-1", "src-2"],
            notes=f"{DEMO_LABEL} Validated against demo sources.",
        ),
        CitationValidationResult(
            claim="Applications span multiple industries.",
            is_supported=True,
            supporting_sources=["src-2", "src-3"],
            notes=f"{DEMO_LABEL} Validated against demo sources.",
        ),
    ]


def demo_quality_check() -> QualityCheckResult:
    """Return a passing quality check result."""
    return QualityCheckResult(is_valid=True, issues=[], score=0.9)


def demo_report(topic: str) -> str:
    """Return a complete demo research report."""
    return f"""{DEMO_LABEL}

# Research Report: {topic}

## Executive Summary

This report presents a synthesized overview of **{topic}** based on automated web research.
The findings indicate that {topic} is a dynamic and evolving domain with significant
real-world applications, ongoing challenges, and promising future directions.

## Research Objectives

This research aimed to:
1. Define and contextualize {topic}.
2. Identify key applications and use cases.
3. Assess current trends and future outlook.

## Methodology

This report was generated using an automated research pipeline:
- **Topic analysis** to identify scope and key concepts.
- **Automated web search** to retrieve relevant sources.
- **AI-assisted synthesis** to organize and validate findings.

> **Note:** This is demo output generated without live API calls.

## Key Findings

1. **{topic} is a rapidly evolving field** with growing adoption across industries [1][2].
2. **Key applications** include process automation, data analysis, and decision support [2][3].
3. **Major challenges** include scalability, ethical considerations, and regulatory compliance [4].

## Detailed Analysis

### Overview
{topic} has emerged as a significant area of interest in both academic and commercial
contexts. Multiple sources confirm growing investment and research activity [1][5].

### Applications
Practical applications of {topic} are expanding rapidly. Industries such as healthcare,
finance, and manufacturing have reported measurable benefits from adopting solutions
based on {topic} [2][3].

### Challenges
Despite progress, {topic} faces several headwinds. Scalability remains a concern for
large-scale deployments, and ethical questions continue to be debated [4].

## Limitations

- This research was conducted using automated web search and may not capture all
  relevant academic literature.
- Source availability and quality vary.
- This report uses **demo data** and does not reflect live research results.

## Conclusion

{topic} represents a promising and active field with broad applications.
Continued research, improved tooling, and thoughtful regulation will be essential
for realizing its full potential.

## References

[1] [DEMO] Introduction to {topic}. https://demo.example.com/source/1
[2] [DEMO] Applications of {topic}. https://demo.example.com/source/2
[3] [DEMO] Future of {topic}. https://demo.example.com/source/3
[4] [DEMO] {topic} Challenges and Opportunities. https://demo.example.com/source/4
[5] [DEMO] {topic}: A Comprehensive Review. https://demo.example.com/source/5
"""
