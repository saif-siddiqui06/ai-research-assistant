"""Streamlit frontend for the AI Research Assistant.

Communicates exclusively with the FastAPI backend over HTTP.
"""

from __future__ import annotations

import os
import time
from typing import Any, Optional

import requests
import streamlit as st

# ── Configuration & Setup ────────────────────────────────────

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

st.set_page_config(
    page_title="AI Research Assistant",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── API Helper Functions ─────────────────────────────────────


def check_backend_health() -> Optional[dict[str, Any]]:
    """Check backend connectivity."""
    try:
        resp = requests.get(f"{API_BASE_URL}/health", timeout=3)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return None


def start_research_api(topic: str, depth: str, output_format: str) -> Optional[dict[str, Any]]:
    """Initiate a research session via POST /research."""
    try:
        resp = requests.post(
            f"{API_BASE_URL}/research",
            json={"topic": topic, "depth": depth, "output_format": output_format},
            timeout=10,
        )
        if resp.status_code == 202:
            return resp.json()
        st.error(f"Failed to start research: {resp.text}")
    except Exception as e:
        st.error(f"Connection error to backend: {e}")
    return None


def get_research_status_api(research_id: str) -> Optional[dict[str, Any]]:
    """Fetch status and details via GET /research/{research_id}."""
    try:
        resp = requests.get(f"{API_BASE_URL}/research/{research_id}", timeout=5)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return None


def get_research_report_api(research_id: str) -> Optional[str]:
    """Fetch raw markdown report via GET /research/{research_id}/report."""
    try:
        resp = requests.get(f"{API_BASE_URL}/research/{research_id}/report", timeout=5)
        if resp.status_code == 200:
            return resp.json().get("report_content")
    except Exception:
        pass
    return None


def get_history_api() -> list[dict[str, Any]]:
    """Fetch previous research sessions via GET /research/history."""
    try:
        resp = requests.get(f"{API_BASE_URL}/research/history?limit=30", timeout=5)
        if resp.status_code == 200:
            return resp.json().get("sessions", [])
    except Exception:
        pass
    return []


def delete_session_api(research_id: str) -> bool:
    """Delete a research session via DELETE /research/{research_id}."""
    try:
        resp = requests.delete(f"{API_BASE_URL}/research/{research_id}", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False


# ── State Management ─────────────────────────────────────────

if "current_research_id" not in st.session_state:
    st.session_state.current_research_id = None

if "viewing_session" not in st.session_state:
    st.session_state.viewing_session = None

# ── Sidebar ──────────────────────────────────────────────────

with st.sidebar:
    st.title("🔬 AI Research Hub")
    st.caption("Powered by LangChain, LangGraph & FastAPI")

    # Backend Status Indicator
    health = check_backend_health()
    if health:
        demo_str = " (Demo Mode)" if health.get("demo_mode") == "True" else ""
        st.success(f"● Backend Online{demo_str}")
    else:
        st.error("● Backend Offline — check http://localhost:8000")

    st.divider()

    # Research History
    st.subheader("📚 Research History")
    history_sessions = get_history_api()

    if not history_sessions:
        st.info("No prior research sessions found.")
    else:
        for s in history_sessions:
            rid = s.get("research_id")
            topic = s.get("topic", "Untitled")
            status = s.get("status", "unknown")
            created = s.get("created_at", "")[:10]

            status_icon = "✅" if status == "completed" else ("❌" if status == "failed" else "⏳")

            col_btn, col_del = st.columns([4, 1])
            with col_btn:
                btn_label = f"{status_icon} {topic[:28]}"
                if st.button(btn_label, key=f"hist_{rid}", use_container_width=True):
                    st.session_state.current_research_id = rid
                    st.rerun()
            with col_del:
                if st.button("🗑️", key=f"del_{rid}", help="Delete this session"):
                    if delete_session_api(rid):
                        if st.session_state.current_research_id == rid:
                            st.session_state.current_research_id = None
                        st.toast("Session deleted", icon="🗑️")
                        st.rerun()

    st.divider()
    st.markdown("### ⚙️ Workflow Stages")
    st.markdown(
        """
        1. **Topic Analyzer** — Scope & key concepts
        2. **Research Planner** — Questions & search queries
        3. **Web Researcher** — Tavily search & deduplication
        4. **Synthesizer** — Finding extraction & thematic analysis
        5. **Citation Validator** — Verification & evidence checks
        6. **Report Generator** — Numbered citation reports
        7. **Quality Checker** — Structural QA verification
        """
    )


# ── Main Content Area ────────────────────────────────────────

st.title("Autonomous AI Research Assistant")
st.markdown(
    "Automate end-to-end research: formulation, multi-source retrieval, "
    "citation-grounded synthesis, and validated report writing."
)

tab_new, tab_view = st.tabs(["🚀 New Research", "📖 Research Report & Details"])

# ── Tab 1: New Research ──────────────────────────────────────

with tab_new:
    st.subheader("Start a New Investigation")

    col1, col2 = st.columns([2, 1])
    with col1:
        topic_input = st.text_input(
            "Research Topic",
            placeholder="e.g. Advancements in Post-Quantum Cryptography and NIST Standards",
            help="Enter a clear research subject or question (min 3 characters).",
        )

    with col2:
        depth_option = st.selectbox(
            "Research Depth",
            options=["standard", "basic", "comprehensive"],
            index=0,
            format_func=lambda x: {
                "basic": "Basic (5 questions, quick survey)",
                "standard": "Standard (7 questions, balanced)",
                "comprehensive": "Comprehensive (10 questions, deep dive)",
            }[x],
        )

        format_option = st.selectbox(
            "Preferred Output Format",
            options=["markdown", "pdf"],
            index=0,
            format_func=lambda x: "Markdown (.md)" if x == "markdown" else "PDF Document (.pdf)",
        )

    start_btn = st.button("🚀 Start Autonomous Research", type="primary", use_container_width=True)

    if start_btn:
        if not topic_input or len(topic_input.strip()) < 3:
            st.warning("Please provide a valid research topic with at least 3 characters.")
        else:
            with st.spinner("Initiating research session with backend..."):
                res = start_research_api(
                    topic=topic_input.strip(),
                    depth=depth_option,
                    output_format=format_option,
                )
                if res and "research_id" in res:
                    st.session_state.current_research_id = res["research_id"]
                    st.success(f"Research initiated! Session ID: `{res['research_id']}`")
                    st.toast("Research started! Tracking progress...", icon="🚀")
                    st.rerun()

    # If there is an active session being processed, display live progress
    if st.session_state.current_research_id:
        active_id = st.session_state.current_research_id
        session_data = get_research_status_api(active_id)

        if session_data:
            current_status = session_data.get("status", "pending")
            topic = session_data.get("topic", "")

            st.divider()
            st.markdown(f"### 🔄 Active Workflow: **{topic}**")

            # Workflow Stepper visualization
            stages = [
                ("analyzing_topic", "1. Analyzing Topic"),
                ("planning_research", "2. Planning Research"),
                ("searching_sources", "3. Searching Sources"),
                ("synthesizing_findings", "4. Synthesizing Findings"),
                ("validating_citations", "5. Validating Citations"),
                ("generating_report", "6. Generating Report"),
                ("checking_quality", "7. Quality Checking"),
                ("completed", "Completed"),
            ]

            status_index = 0
            for idx, (st_key, _) in enumerate(stages):
                if current_status == st_key:
                    status_index = idx + 1
                    break
            if current_status == "completed":
                status_index = len(stages)

            progress_val = min(1.0, status_index / len(stages))
            st.progress(progress_val)

            # Stage status indicators
            cols = st.columns(len(stages))
            for i, (key, label) in enumerate(stages):
                with cols[i]:
                    if i < status_index:
                        st.markdown(f"✅ **{label}**")
                    elif i == status_index:
                        st.markdown(f"⏳ *{label}*")
                    else:
                        st.markdown(f"⚪ {label}")

            if current_status not in ["completed", "failed"]:
                st.info(f"Current stage: `{current_status}` — processing...")
                time.sleep(2)
                st.rerun()
            elif current_status == "completed":
                st.success("🎉 Research completed successfully! View the full report in the 'Research Report & Details' tab.")
                if st.button("👉 View Completed Report", type="primary"):
                    st.rerun()
            elif current_status == "failed":
                st.error(f"❌ Research failed: {session_data.get('error_message', 'Unknown error')}")


# ── Tab 2: Research Report & Details ─────────────────────────

with tab_view:
    active_id = st.session_state.current_research_id

    if not active_id:
        st.info("Select a research session from the history sidebar or launch a new research task.")
    else:
        detail = get_research_status_api(active_id)
        if not detail:
            st.error(f"Could not load details for research ID: `{active_id}`")
        else:
            status = detail.get("status")
            topic = detail.get("topic", "Untitled")

            # Session Header
            h_col1, h_col2 = st.columns([3, 1])
            with h_col1:
                st.subheader(f"📌 {topic}")
                st.caption(f"Session ID: `{active_id}` | Depth: `{detail.get('depth')}` | Created: `{detail.get('created_at', '')[:19]}`")
            with h_col2:
                if status == "completed":
                    st.success("Status: Completed")
                elif status == "failed":
                    st.error("Status: Failed")
                else:
                    st.warning(f"Status: {status}")

            st.divider()

            # Inner navigation tabs for full inspection
            sub_report, sub_questions, sub_sources, sub_findings, sub_qa = st.tabs(
                [
                    "📄 Final Report",
                    "❓ Research Questions",
                    "🌐 Sources Used",
                    "🔍 Synthesized Findings",
                    "📊 QA & Limitations",
                ]
            )

            # Subtab: Final Report
            with sub_report:
                report_content = get_research_report_api(active_id)
                if not report_content:
                    st.info(f"Report is not ready yet. Current status: `{status}`")
                else:
                    # Download buttons
                    d_col1, d_col2 = st.columns([1, 1])
                    with d_col1:
                        st.download_button(
                            label="⬇️ Download Report (.md)",
                            data=report_content,
                            file_name=f"research-{topic.lower().replace(' ', '_')[:30]}.md",
                            mime="text/markdown",
                            use_container_width=True,
                        )
                    with d_col2:
                        pdf_download_url = f"{API_BASE_URL}/research/{active_id}/report?download=true&format=pdf"
                        st.link_button(
                            "⬇️ Download Report (PDF)",
                            url=pdf_download_url,
                            use_container_width=True,
                        )

                    st.markdown("---")
                    st.markdown(report_content)

            # Subtab: Research Questions
            with sub_questions:
                questions = detail.get("research_questions", [])
                if not questions:
                    st.info("No research questions planned yet.")
                else:
                    st.markdown(f"**Generated Research Questions ({len(questions)}):**")
                    for i, q in enumerate(questions, 1):
                        with st.expander(f"Question {i}: {q.get('question')}", expanded=True):
                            st.markdown(f"**Search Query:** `{q.get('search_query')}`")
                            st.caption(f"Priority: {q.get('priority', 'N/A')}")

            # Subtab: Sources Used
            with sub_sources:
                sources = detail.get("sources", [])
                if not sources:
                    st.info("No sources retrieved yet.")
                else:
                    st.markdown(f"**Retrieved Sources ({len(sources)}):**")
                    for s in sources:
                        with st.container(border=True):
                            col_t, col_s = st.columns([4, 1])
                            with col_t:
                                st.markdown(f"**[{s.get('source_id')}] [{s.get('title')}]({s.get('url')})**")
                                st.caption(s.get("url"))
                            with col_s:
                                st.metric("Relevance", f"{s.get('relevance_score', 0):.2f}")
                            st.markdown(f"> *{s.get('snippet')}*")

            # Subtab: Synthesized Findings
            with sub_findings:
                findings = detail.get("findings", [])
                if not findings:
                    st.info("No findings synthesized yet.")
                else:
                    st.markdown(f"**Synthesized Claims & Findings ({len(findings)}):**")
                    for idx, f in enumerate(findings, 1):
                        with st.container(border=True):
                            theme = f.get("theme", "General")
                            st.markdown(f"**{idx}. [{theme}]** {f.get('finding')}")
                            s_ids = f.get("supporting_source_ids", [])
                            if s_ids:
                                st.caption(f"Supporting Sources: {', '.join(s_ids)}")

            # Subtab: QA & Limitations
            with sub_qa:
                qc = detail.get("quality_check")
                if not qc:
                    st.info("Quality check results not yet available.")
                else:
                    score = qc.get("score", 0.0)
                    is_valid = qc.get("is_valid", False)
                    issues = qc.get("issues", [])

                    col_q1, col_q2 = st.columns(2)
                    with col_q1:
                        st.metric("Quality Score", f"{score * 100:.0f}%")
                    with col_q2:
                        st.metric("Structure Validation", "Passed ✅" if is_valid else "Issues Flagged ⚠️")

                    if issues:
                        st.warning("**Issues Flagged:**")
                        for issue in issues:
                            st.markdown(f"- {issue}")
                    else:
                        st.success("All 9 required sections and citation references validated successfully.")
