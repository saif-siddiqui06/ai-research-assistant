"""All LLM prompt templates, separated from business logic.

Each prompt is a plain string template with named placeholders.
Nodes format these with .format() or pass them to LangChain's ChatPromptTemplate.
"""

# ── Node 1: Topic Analyzer ──────────────────────────────────

TOPIC_ANALYSIS_SYSTEM = (
    "You are an expert research analyst. Your job is to analyze a research topic "
    "and produce a clear, structured research specification."
)

TOPIC_ANALYSIS_USER = """\
Analyze the following research topic and produce a structured research specification.

**Topic:** {topic}
**Research Depth:** {depth}

Respond with a JSON object containing:
- "objective": A clear, one-paragraph research objective.
- "scope": A description of what is in-scope and out-of-scope.
- "key_concepts": A list of 3-7 key concepts or terms central to this topic.
- "constraints": Any important constraints or boundaries for the research.

Respond ONLY with valid JSON. No markdown fences or extra text.
"""

# ── Node 2: Research Planner ─────────────────────────────────

RESEARCH_PLANNER_SYSTEM = (
    "You are a research planning specialist. You create focused, answerable "
    "research questions and effective search queries."
)

RESEARCH_PLANNER_USER = """\
Based on the following research specification, generate research questions and search queries.

**Research Objective:** {objective}
**Research Scope:** {scope}
**Key Concepts:** {key_concepts}
**Research Depth:** {depth}

Number of questions to generate:
- basic: 5 questions
- standard: 7 questions
- comprehensive: 10 questions

For each question, also create an effective web search query.

Respond with a JSON object containing:
- "questions": A list of objects, each with:
  - "question": The research question.
  - "search_query": An effective web search query for this question.
  - "priority": An integer 1-10 indicating importance (10 = highest).

Order questions by priority (highest first).
Respond ONLY with valid JSON.
"""

# ── Node 4: Research Synthesizer ─────────────────────────────

SYNTHESIZER_SYSTEM = (
    "You are a research synthesizer. You analyze retrieved information and "
    "organize it into coherent findings. You NEVER invent or fabricate information. "
    "Every claim you make must be directly supported by the provided sources."
)

SYNTHESIZER_USER = """\
Analyze the following retrieved sources and synthesize findings organized by \
the research questions.

**Research Questions:**
{questions}

**Retrieved Sources:**
{sources}

For each finding:
1. State the finding clearly.
2. List the source IDs that support it (e.g., ["src-1", "src-3"]).
3. Rate your confidence (0.0 to 1.0).
4. Assign a theme category.

Also identify:
- Common themes across sources.
- Areas of agreement and disagreement.
- Gaps where information is missing.

Respond with a JSON object containing:
- "findings": A list of objects, each with:
  - "finding": The synthesized finding.
  - "supporting_source_ids": List of source ID strings.
  - "confidence": Float 0.0-1.0.
  - "theme": A short theme label.
- "themes": List of identified theme strings.
- "gaps": List of information gaps found.

Do NOT introduce any claims not directly supported by the provided sources.
Respond ONLY with valid JSON.
"""

# ── Node 5: Citation Validator ───────────────────────────────

CITATION_VALIDATOR_SYSTEM = (
    "You are a citation validation specialist. You verify that every factual claim "
    "is supported by the provided sources. You are strict and evidence-based."
)

CITATION_VALIDATOR_USER = """\
Validate the following synthesized findings against the source registry.

**Findings:**
{findings}

**Source Registry (available sources):**
{source_registry}

For each finding:
1. Check if the claim is supported by the listed source IDs.
2. Verify those source IDs actually exist in the source registry.
3. Mark unsupported claims.

Respond with a JSON object containing:
- "validated_claims": A list of objects, each with:
  - "claim": The original claim text.
  - "is_supported": Boolean.
  - "supporting_sources": List of verified source ID strings.
  - "notes": Any notes about the validation.
- "unsupported_count": Integer count of unsupported claims.
- "evidence_sufficient": Boolean — true if enough evidence exists for a report.

Respond ONLY with valid JSON.
"""

# ── Node 6: Report Generator ────────────────────────────────

REPORT_GENERATOR_SYSTEM = (
    "You are an expert research report writer. You produce professional, "
    "well-structured research reports with proper citations. Every factual claim "
    "must have a numbered citation referencing the source list."
)

REPORT_GENERATOR_USER = """\
Generate a comprehensive research report based on the following validated findings.

**Topic:** {topic}
**Research Objective:** {objective}
**Research Depth:** {depth}

**Validated Findings:**
{findings}

**Source Registry:**
{source_registry}

**Information Gaps / Limitations:**
{gaps}

Write a professional research report with these sections:
1. **Title**
2. **Executive Summary** — A concise overview of the key findings.
3. **Research Objectives** — What this research set out to investigate.
4. **Methodology** — How the research was conducted (automated web research).
5. **Key Findings** — The most important discoveries, with citations.
6. **Detailed Analysis** — In-depth discussion organized by theme.
7. **Limitations** — What this research could not cover or verify.
8. **Conclusion** — Summary of insights and potential next steps.
9. **References** — Numbered list of all cited sources with title and URL.

Use numbered citations like [1], [2], [3] throughout the report.
Each reference must include: [number] Title. URL

Do NOT invent any sources or URLs. Only use sources from the registry.
"""

# ── Node 7: Quality Checker ─────────────────────────────────

QUALITY_CHECKER_SYSTEM = (
    "You are a report quality assurance specialist. You check research reports "
    "for structural completeness, citation consistency, and overall quality."
)

QUALITY_CHECKER_USER = """\
Review the following research report for quality and completeness.

**Report:**
{report}

**Source Registry (valid sources):**
{source_registry}

Check the following:
1. All required sections are present (Title, Executive Summary, Research Objectives, \
Methodology, Key Findings, Detailed Analysis, Limitations, Conclusion, References).
2. Citations are consistent — every [N] reference in the text has a matching entry \
in the References section.
3. No unsupported or fabricated claims.
4. The report is coherent and readable.
5. References include both title and URL.

Respond with a JSON object containing:
- "is_valid": Boolean — true if the report passes all checks.
- "issues": List of issue description strings (empty if valid).
- "score": Float 0.0-1.0 overall quality score.
- "section_check": Object mapping section names to booleans.

Respond ONLY with valid JSON.
"""
