# AI Research Assistant — Detailed Project Explanation

This document explains **what the project does, why it is built the way it is, and how every part works together**. It is written for developers, reviewers, and recruiters who want to understand the system beyond the quickstart in the [README](../README.md).

![System Architecture](architecture.png)

---

## 1. The Problem

Doing research on a new topic usually looks like this: break the topic into questions, search the web, read many sources, pull out the key findings, check that every claim is backed by a source, and finally write a structured report with citations.

A single LLM prompt ("write me a report about X") does this badly:

- It **hallucinates** facts and citations.
- It has **no fresh information**; it only knows its training data.
- It has **no self-correction**: if the answer is weak, nothing catches it.

## 2. The Solution

The AI Research Assistant splits research into **7 specialised steps (agents/nodes)** and connects them with **LangGraph**, a framework for building stateful, looping LLM workflows. Each step does one job well, and two **feedback loops** let the system fix its own mistakes:

| Loop | Trigger | Action |
|------|---------|--------|
| **Evidence loop** | Citation Validator finds claims without enough supporting sources | Go back to the Web Researcher and search again (max 2 retries) |
| **Quality loop** | Final Quality Checker finds the report incomplete or poorly cited | Go back to the Report Generator and rewrite (max 2 retries) |

The result is a **citation-grounded, multi-section research report** that can be downloaded as Markdown or PDF.

---

## 3. Technology Stack

| Layer | Technology | Why it was chosen |
|-------|-----------|-------------------|
| Orchestration | **LangGraph** (`StateGraph`, conditional edges, `MemorySaver` checkpointing) | Supports cycles and retries, which a linear chain cannot express |
| LLM integration | **LangChain** (`langchain-openai`, `ChatOpenAI`, `SystemMessage`/`HumanMessage`) | A standard model interface; swapping providers is a one-line change |
| LLM | **OpenAI GPT-4o-mini** | Low cost and fast, with good structured JSON output |
| Web search | **Tavily Search API** | Search API built for LLM agents; returns clean snippets and relevance scores |
| Backend | **FastAPI** + Uvicorn | Async, typed and self-documenting (Swagger at `/docs`) |
| Persistence | **SQLite** via **aiosqlite** | Zero-config async storage for sessions and reports |
| Frontend | **Streamlit** | Quick, interactive Python UI |
| Validation | **Pydantic v2** / `pydantic-settings` | Typed request/response models and env-based config |
| Export | `markdown` + `xhtml2pdf` / `weasyprint` | Markdown → HTML → PDF on any OS |
| Testing | **pytest** + `pytest-asyncio` + `httpx` | 72 tests that run offline in about 2 seconds |
| Deployment | **Docker** + **docker-compose** | Starts backend and frontend with one command |

---

## 4. Architecture — Layer by Layer

### 4.1 Presentation Layer — Streamlit UI (port 8501)
`frontend/streamlit_app.py`

- The user enters a **topic**, chooses a **depth** (`basic` / `standard` / `comprehensive`) and an **output format**.
- The UI sends `POST /research` to the backend, then **polls** `GET /research/{id}` to show live progress (current status, research questions, sources found).
- When the run finishes, it shows the report and offers **Markdown / PDF downloads**, plus a **history** view of past sessions.

The UI never calls the LLM directly; it only talks to the REST API. This keeps the frontend thin and replaceable (for example with React).

### 4.2 Application & Persistence Layer — FastAPI (port 8000)
`app/main.py`, `app/api/routes.py`, `app/database/database.py`, `app/services/pdf_export.py`

- `POST /research` validates input, creates a session row in SQLite with status `pending`, and starts the LangGraph workflow as a **FastAPI background task**. It returns `202 Accepted` right away, so the HTTP request never waits on a run that can take minutes.
- The background task updates the session status (`running` → `completed` / `failed`) and stores the questions, sources, findings and final report.
- `GET /research/{id}/report` returns the report as Markdown, or converts it to **PDF** with the PDF Exporter.
- `GET /research/history` and `DELETE /research/{id}` manage past sessions.
- Database access is fully **async** (`aiosqlite`), so the event loop is never blocked.

### 4.3 Orchestration Layer — LangGraph Workflow
`app/graph/state.py`, `app/graph/nodes.py`, `app/graph/edges.py`, `app/graph/workflow.py`

This is the core of the project.

#### Shared State (`ResearchState`)
LangGraph passes one **typed dictionary** between nodes. Each node reads what it needs and returns **only the keys it changes**. Two fields use **custom reducers**:

```python
retrieved_documents: Annotated[list[dict], append_unique_docs]  # accumulate, dedupe by URL/source_id
source_registry:     Annotated[dict, merge_dicts]               # merge new sources into the registry
```

Without these reducers, a retry of the Web Researcher would **overwrite** the sources it found earlier. With them, every retry **adds** new evidence on top of the old.

#### The 7 Nodes

| # | Node | Input (reads) | Output (writes) | What it does |
|---|------|---------------|-----------------|--------------|
| 1 | **Topic Analyzer** | `topic`, `research_depth` | `research_specification` | Rejects empty topics, identifies scope, key concepts, domain and constraints |
| 2 | **Research Planner** | specification | `research_questions`, `search_queries` | Generates 5–10 prioritised questions (scaled by depth) and targeted search queries |
| 3 | **Web Researcher** | `search_queries` | `retrieved_documents`, `source_registry` | Runs Tavily searches, deduplicates by URL hash, scores relevance, assigns source IDs |
| 4 | **Synthesizer** | documents, questions | `synthesized_findings`, `identified_themes`, `identified_gaps` | Groups findings per question and links each claim to source IDs |
| 5 | **Citation Validator** | findings, registry | `citation_validation_results`, `evidence_sufficient` | Checks that every claim cites a real source in the registry and flags unsupported claims |
| 6 | **Report Generator** | findings, themes, gaps, registry | `final_report` | Writes a 9-section report with numbered citations `[1]`, `[2]`… |
| 7 | **Final Quality Checker** | `final_report` | `quality_check_results` | Checks section completeness, citation consistency and readability |

#### Graph Wiring (`workflow.py`)

```python
workflow = StateGraph(ResearchState)
workflow.add_edge(START, "topic_analyzer")
workflow.add_conditional_edges("topic_analyzer", route_topic_analysis,
    {"proceed_to_planner": "research_planner", "terminate_error": END})
workflow.add_edge("research_planner", "web_researcher")
workflow.add_edge("web_researcher", "research_synthesizer")
workflow.add_edge("research_synthesizer", "citation_validator")
workflow.add_conditional_edges("citation_validator", route_citation_validation,
    {"retry_research": "web_researcher", "proceed_to_report": "report_generator"})
workflow.add_edge("report_generator", "final_quality_checker")
workflow.add_conditional_edges("final_quality_checker", route_quality_check,
    {"retry_report": "report_generator", "complete_workflow": END})
app = workflow.compile(checkpointer=MemorySaver())
```

#### Routing Functions (`edges.py`)
Each router is a **pure function** of the state, which makes it easy to unit-test:

- `route_topic_analysis` — ends the run early if the topic is invalid.
- `route_citation_validation` — if `evidence_sufficient` is false and retries remain → `web_researcher`; otherwise → `report_generator`.
- `route_quality_check` — if the report failed QA and retries remain → `report_generator`; otherwise → `END`.

Retry counters (`research_retry_count`, `report_retry_count`) are capped by `MAX_RESEARCH_RETRIES` and `MAX_REPORT_RETRIES`. This **guarantees the graph always terminates** and bounds API cost.

#### Checkpointing
The graph is compiled with a `MemorySaver` checkpointer, and each run uses `thread_id = research_id`. State is saved after every node, so runs can be inspected and debugged step by step.

### 4.4 External Services Layer
`app/services/llm.py`, `app/services/search.py`

- **LLMService** wraps LangChain's `ChatOpenAI`. It sends a `SystemMessage` and a `HumanMessage` built from templates in `app/core/prompts.py`, then parses the **JSON output** into Python dicts, with error handling for malformed responses.
- **SearchService** wraps Tavily, deduplicates results, and fails gracefully. If a search errors, the workflow continues with whatever evidence it already has.
- Every LLM-backed node (1, 2, 4, 5, 6, 7) calls the same LLM service, as the bottom of the architecture diagram shows. Only node 3 calls the Tavily web search.

---

## 5. End-to-End Request Lifecycle

```
User types "Advancements in Solid-State Lithium Batteries" → clicks Start
  │
  ├─ Streamlit → POST /research            → 202 {research_id, status: "pending"}
  ├─ FastAPI   → saves session in SQLite → starts background task
  │
  │   LangGraph run (thread_id = research_id)
  │   1 Topic Analyzer      → scope, key concepts
  │   2 Research Planner    → 7 questions + 10 queries
  │   3 Web Researcher      → 25 unique sources
  │   4 Synthesizer         → findings linked to source IDs
  │   5 Citation Validator  → 2 claims unsupported → evidence_sufficient = False
  │   3 Web Researcher      → (retry 1) +8 new sources, merged by reducer
  │   4 Synthesizer → 5 Citation Validator → evidence OK
  │   6 Report Generator    → 9-section report with [n] citations
  │   7 Quality Checker     → passed ✔
  │
  ├─ FastAPI   → stores report, status = "completed"
  ├─ Streamlit → polling sees "completed" → renders report
  └─ User      → GET /research/{id}/report?format=pdf → downloads PDF
```

---

## 6. Demo Mode (Runs Without API Keys)

If `OPENAI_API_KEY` or `TAVILY_API_KEY` is missing, or `DEMO_MODE=true`, every node uses **deterministic synthetic data** from `app/services/demo_data.py` (labelled `[DEMO MODE]`). This means:

- Anyone can clone the repo and see the full workflow **with no API keys and at no cost**.
- The **test suite runs offline** and deterministically, which is ideal for CI/CD.
- Graph routing, retries, persistence, the API and the UI are all exercised for real; only the LLM and search calls are mocked.

---

## 7. Error Handling & Edge Cases

All of these are covered by `tests/test_integration.py`:

1. **Successful end-to-end run.**
2. **Empty or whitespace-only topic** → Topic Analyzer fails fast → graph routes to `END` with status `failed`.
3. **Search API failure** → caught in SearchService; the workflow continues with the evidence it has.
4. **Zero relevant sources** → handled gracefully instead of crashing.
5. **Citation validation failure** → graph loops back to the Web Researcher.
6. **LLM failure during report generation** → session is marked `failed` with an error message.
7. **Retry limits** → loops stop after the configured maximum, so the graph can never loop forever.

---

## 8. Project Structure

```
ai-research-assistant/
├── app/
│   ├── api/routes.py          # REST endpoints + background task runner
│   ├── core/                  # config (pydantic-settings), logging, prompt templates
│   ├── database/database.py   # async SQLite CRUD
│   ├── graph/                 # ★ LangGraph: state, nodes, edges, workflow
│   ├── models/schemas.py      # Pydantic request/response models
│   ├── services/              # LLM (LangChain), search (Tavily), PDF export, demo data
│   └── main.py                # FastAPI app + lifespan (DB init)
├── frontend/streamlit_app.py  # Streamlit UI
├── tests/                     # 72 tests (unit + integration)
├── docs/                      # architecture diagram + this document
├── Dockerfile, docker-compose.yml
└── requirements.txt, pyproject.toml, .env.example
```

---

## 9. Key Design Decisions

| Decision | Reason |
|----------|--------|
| **LangGraph instead of a plain LangChain chain** | Research needs **cycles** (retry search, rewrite report). Chains are DAGs; `StateGraph` supports loops with conditional edges. |
| **One node = one responsibility** | Each node is small, has its own prompt, and can be tested on its own. |
| **Reducers on evidence fields** | Retries add new evidence instead of overwriting earlier evidence. |
| **Hard retry caps** | Guarantees the graph terminates and keeps cost predictable. |
| **Prompts in `prompts.py`** | Prompts can be tuned without touching orchestration code. |
| **Background tasks + polling** | Long LLM runs never block HTTP requests. |
| **Demo mode** | Zero-friction evaluation and offline, deterministic tests. |
| **Config from environment** | Follows 12-factor principles; secrets never live in code. |

---

## 10. Possible Future Improvements

- Stream node-by-node progress to the UI with Server-Sent Events or WebSockets instead of polling.
- Use a persistent LangGraph checkpointer (`SqliteSaver` / `PostgresSaver`) to resume interrupted runs.
- Add a human-in-the-loop step (LangGraph `interrupt`) so users can approve the research plan.
- Add more sources: arXiv, Semantic Scholar, PDFs uploaded by the user (RAG with a vector store).
- Run the Web Researcher's queries in parallel with LangGraph's `Send` API.
- Add observability with LangSmith tracing.

---

## 11. Skills Demonstrated

`LangGraph` · `LangChain` · `Agentic AI` · `Multi-agent workflows` · `Prompt engineering` · `RAG-style grounding` · `FastAPI` · `Async Python` · `Pydantic` · `Streamlit` · `SQLite` · `Docker` · `pytest` · `Clean architecture`
