# AI Research Assistant 🔬

An autonomous, production-oriented AI research platform orchestrating automated literature investigation, multi-source web retrieval, citation-grounded synthesis, and structural validation using **LangChain**, **LangGraph**, **FastAPI**, and **Streamlit**.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-0.3-1C3C3C?logo=langchain&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C?logo=langchain&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-412991?logo=openai&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-72%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)

> 📖 **New here?** Read the full [Detailed Project Explanation](docs/PROJECT_EXPLANATION.md) for a walkthrough of the architecture, the LangGraph workflow, the request lifecycle, and the design decisions.

---

## 🌟 Key Features

- **Autonomous Research Workflow**: Translates a broad research topic into a rigorous, multi-step investigation pipeline.
- **7-Node LangGraph Orchestration**: Robust state graph with conditional edges, retry limits, and persistent checkpoints.
- **Live Search & Deduplication**: Real-time web retrieval via Tavily API with URL-hash deduplication and relevance scoring.
- **Fact-Grounded Citation Validation**: Enforces that claims reference actual sources in the registry, preventing hallucinations.
- **Self-Healing & Quality Assurance**: Automatically retries retrieval if evidence is insufficient and regenerates reports if quality checks fail.
- **Dual Mode (Live & Demo)**: Seamless zero-key demo mode for offline evaluation and CI/CD pipelines.
- **Decoupled Architecture**: FastAPI backend with async SQLite persistence and a responsive Streamlit UI.
- **Multi-Format Export**: Generates professional reports in Markdown and PDF formats with numbered citations.

---

## 🏗️ System Architecture

![System Architecture](docs/architecture.png)

<details>
<summary>Mermaid version of the diagram</summary>

```mermaid
flowchart TD
    subgraph Frontend["Streamlit Web Client (Port 8501)"]
        UI["Streamlit Dashboard"]
    end

    subgraph Backend["FastAPI Server (Port 8000)"]
        API["FastAPI Endpoints"]
        DB[(SQLite Database)]
    end

    subgraph Orchestrator["LangGraph Workflow"]
        N1["1. Topic Analyzer"] --> N2["2. Research Planner"]
        N2 --> N3["3. Web Researcher"]
        N3 --> N4["4. Research Synthesizer"]
        N4 --> N5["5. Citation Validator"]
        N5 -->|"Insufficient Evidence & Retries < 2"| N3
        N5 -->|"Sufficient Evidence"| N6["6. Report Generator"]
        N6 --> N7["7. Final Quality Checker"]
        N7 -->|"Quality Failed & Retries < 2"| N6
        N7 -->|"Passed QA"| DONE["Completed Session"]
    end

    UI <-->|"REST API"| API
    API <-->|"Async CRUD"| DB
    API -->|"Trigger Run"| Orchestrator
    N3 <-->|"Tavily Search API"| TAV["Web Search"]
    N1 & N2 & N4 & N5 & N6 & N7 <-->|"OpenAI GPT-4o-mini"| OAI["LLM Service"]
```

</details>

---

## 🔄 LangGraph Workflow Nodes

| # | Node Name | Responsibilities | Output |
|---|-----------|------------------|--------|
| **1** | **Topic Analyzer** | Deconstructs the research topic, determines scope, extracts key concepts, and establishes constraints. | `research_specification` |
| **2** | **Research Planner** | Generates 5–10 prioritized research questions (scaled by depth) and creates targeted search queries. | `research_questions`, `search_queries` |
| **3** | **Web Researcher** | Executes queries via Tavily, extracts snippets, eliminates duplicates, and stores source metadata. | `retrieved_documents`, `source_registry` |
| **4** | **Synthesizer** | Analyzes documents, groups findings by question, associates claims with source IDs, and extracts themes and gaps. | `synthesized_findings`, `identified_themes`, `identified_gaps` |
| **5** | **Citation Validator** | Validates factual claims against the source registry, flags unsupported claims, and routes back for retrieval if evidence is insufficient. | `citation_validation_results`, `evidence_sufficient` |
| **6** | **Report Generator** | Writes a 9-section academic/industry research report with numbered citations (`[1]`, `[2]`). | `final_report` |
| **7** | **Final Quality Checker** | Validates structural completeness, citation consistency, and readability. Routes back for regeneration if needed. | `quality_check_results` |

---

## 📂 Project Structure

```
ai-research-assistant/
├── app/
│   ├── api/
│   │   └── routes.py           # FastAPI endpoints (/research, /report, /history)
│   ├── core/
│   │   ├── config.py           # Pydantic Settings & environment loading
│   │   ├── logging.py          # Structured logging configuration
│   │   └── prompts.py          # Separated LLM prompt templates
│   ├── database/
│   │   └── database.py         # Async SQLite persistence (aiosqlite)
│   ├── graph/
│   │   ├── edges.py            # Conditional routing functions
│   │   ├── nodes.py            # 7 workflow node implementations
│   │   ├── state.py            # ResearchState TypedDict with custom reducers
│   │   └── workflow.py         # StateGraph assembly & execution logic
│   ├── models/
│   │   └── schemas.py          # Pydantic request & response models
│   ├── services/
│   │   ├── demo_data.py        # Realistic mock data for offline demo mode
│   │   ├── llm.py              # LLM client with structured output handling
│   │   ├── pdf_export.py       # HTML & PDF conversion service
│   │   └── search.py           # Tavily search & deduplication service
│   └── main.py                 # FastAPI application entrypoint & lifespan
├── frontend/
│   └── streamlit_app.py        # Streamlit user interface
├── tests/
│   ├── conftest.py             # Global pytest fixtures & demo-mode safety
│   ├── test_phase1.py          # Settings & schema validation tests
│   ├── test_phase2.py          # Prompt templates & service unit tests
│   ├── test_phase3.py          # LangGraph nodes, edges, & workflow tests
│   ├── test_phase4.py          # FastAPI endpoints & database CRUD tests
│   └── test_integration.py     # All 7 Section 9 required edge cases
├── docs/
│   ├── architecture.png        # System architecture diagram
│   └── PROJECT_EXPLANATION.md  # Detailed project walkthrough
├── Dockerfile                  # Production container definition
├── docker-compose.yml          # Backend & Frontend multi-container orchestration
├── requirements.txt            # Python dependencies
├── pyproject.toml              # Pytest configuration
├── .env.example                # Environment variables template
└── README.md                   # System documentation
```

---

## ⚡ Quickstart

### 1. Prerequisites
- Python 3.10+ (or 3.11+)
- Optional: OpenAI API Key (`OPENAI_API_KEY`) and Tavily API Key (`TAVILY_API_KEY`).
  > **Note**: If API keys are omitted, the application runs automatically in **Demo Mode**, using synthetic research data.

### 2. Installation

```bash
git clone https://github.com/saif-siddiqui06/ai-research-assistant.git
cd ai-research-assistant

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

```bash
cp .env.example .env
# Edit .env and enter your API keys if available:
# OPENAI_API_KEY=sk-...
# TAVILY_API_KEY=tvly-...
```

### 4. Running the Application

**Option A: Run with Docker Compose (Recommended)**
```bash
docker-compose up --build
```
- Backend API: `http://localhost:8000/docs`
- Frontend UI: `http://localhost:8501`

**Option B: Run Locally**

Terminal 1 — Backend:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Terminal 2 — Frontend:
```bash
streamlit run frontend/streamlit_app.py
```

---

## 🔌 API Reference

| Method | Endpoint | Description | Status Code |
|--------|----------|-------------|-------------|
| `GET` | `/health` | Service health status and demo mode indicator | `200 OK` |
| `POST` | `/research` | Initiate an autonomous research session | `202 Accepted` |
| `GET` | `/research/{id}` | Get research status, questions, sources & findings | `200 OK` |
| `GET` | `/research/{id}/report` | Retrieve completed report (`format=pdf` or `.md`) | `200 OK` / `409 Conflict` |
| `GET` | `/research/history` | List previous research sessions with pagination | `200 OK` |
| `DELETE` | `/research/{id}` | Delete session and associated reports | `200 OK` |

### Sample Request: `POST /research`
```json
{
  "topic": "Advancements in Solid-State Lithium Batteries",
  "depth": "standard",
  "output_format": "markdown"
}
```

### Sample Response: `POST /research`
```json
{
  "research_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "topic": "Advancements in Solid-State Lithium Batteries",
  "depth": "standard",
  "output_format": "markdown",
  "status": "pending",
  "created_at": "2026-11-05T23:00:00Z"
}
```

---

## 🧪 Testing

The test suite contains **72 comprehensive tests** covering every component, edge case, and routing condition without requiring external API keys.

To run all tests:
```bash
pytest tests/ -s
```

### Verified Test Cases:
- ✅ **Phase 1**: Pydantic schema validation, default settings, demo mode switches.
- ✅ **Phase 2**: Prompts formatting, mock generators, LLM service parsing, search URL deduplication.
- ✅ **Phase 3**: Independent unit tests for all 7 nodes, conditional edge routers, and state reducers.
- ✅ **Phase 4**: Database CRUD operations, all 5 FastAPI endpoints, background task dispatch, report downloads.
- ✅ **Phase 6 / Integration**:
  1. Successful research workflow end-to-end
  2. Empty and whitespace-only research topics
  3. Search API failure handling and fallback recovery
  4. Zero relevant sources found handling
  5. Citation validation failure and routing back to Web Researcher
  6. LLM report generation failure handling
  7. Maximum retry limits enforcement (preventing infinite loops)

---

## 🛡️ Key Design Decisions

1. **State Reducers**: Custom reducers (`append_unique_docs` and `merge_dicts`) in `ResearchState` allow new sources retrieved during retry loops to accumulate rather than overwrite prior findings.
2. **Strict Loop Guards**: Hard limits on research retries (`MAX_RESEARCH_RETRIES=2`) and report retries (`MAX_REPORT_RETRIES=2`) prevent infinite cycles and excessive API consumption.
3. **Decoupled Prompts**: Prompts are stored in `app/core/prompts.py`, making them easy to tune, version, or localize without modifying orchestrator logic.
4. **Deterministic Demo Mode**: Detects missing API keys automatically and falls back to labeled synthetic data (`[DEMO MODE]`), ensuring zero friction for developers evaluating the project.

---

## 📜 License
MIT License. Free for educational, research, and portfolio use.
