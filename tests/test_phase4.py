"""Tests for Phase 4 — FastAPI endpoints and SQLite persistence."""

from __future__ import annotations

import asyncio
import pytest
from starlette.testclient import TestClient

from app.database.database import (
    create_session,
    delete_session,
    get_all_sessions,
    get_session,
    init_db,
    update_session,
)
from app.main import app
from app.models.schemas import WorkflowStatus


def _run(coro):
    return asyncio.run(coro)


# ── Database Layer Tests ─────────────────────────────────────


class TestDatabase:
    def test_database_crud_lifecycle(self):
        _run(init_db())
        test_id = "test-session-db-1"

        # 1. Create
        session = _run(
            create_session(
                research_id=test_id,
                topic="Neural Networks",
                depth="basic",
                output_format="markdown",
            )
        )
        assert session["research_id"] == test_id
        assert session["status"] == "pending"

        # 2. Update
        _run(
            update_session(
                test_id,
                status=WorkflowStatus.COMPLETED.value,
                report="# Report content",
                findings=[{"finding": "Deep learning works"}],
            )
        )

        # 3. Get
        retrieved = _run(get_session(test_id))
        assert retrieved is not None
        assert retrieved["status"] == WorkflowStatus.COMPLETED.value
        assert retrieved["report"] == "# Report content"
        assert len(retrieved["findings"]) == 1

        # 4. List
        all_sessions = _run(get_all_sessions())
        assert any(s["research_id"] == test_id for s in all_sessions)

        # 5. Delete
        deleted = _run(delete_session(test_id))
        assert deleted is True

        # Verify gone
        gone = _run(get_session(test_id))
        assert gone is None


# ── FastAPI Endpoints Tests ──────────────────────────────────


class TestAPIEndpoints:
    @pytest.fixture(autouse=True)
    def setup_client(self):
        with TestClient(app) as client:
            self.client = client
            yield

    def test_health_check(self):
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_post_research_valid(self):
        payload = {
            "topic": "Neuromorphic Computing",
            "depth": "standard",
            "output_format": "markdown",
        }
        response = self.client.post("/research", json=payload)
        assert response.status_code == 202
        data = response.json()
        assert "research_id" in data
        assert data["topic"] == "Neuromorphic Computing"
        assert data["status"] == "pending"

    def test_post_research_invalid_topic_fails(self):
        # Min length is 3
        payload = {"topic": "AI", "depth": "basic"}
        response = self.client.post("/research", json=payload)
        assert response.status_code == 422

    def test_get_research_not_found(self):
        response = self.client.get("/research/nonexistent-id-12345")
        assert response.status_code == 404

    def test_get_research_existing(self):
        test_id = "test-api-session-1"
        _run(
            create_session(
                research_id=test_id,
                topic="Synthetic Biology",
                depth="basic",
                output_format="markdown",
                status="completed",
            )
        )

        response = self.client.get(f"/research/{test_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["research_id"] == test_id
        assert data["topic"] == "Synthetic Biology"

    def test_get_history(self):
        response = self.client.get("/research/history")
        assert response.status_code == 200
        data = response.json()
        assert "sessions" in data
        assert "total" in data
        assert isinstance(data["sessions"], list)

    def test_get_report_when_ready(self):
        test_id = "test-report-session-1"
        _run(
            create_session(
                research_id=test_id,
                topic="Fusion Energy",
                depth="basic",
                output_format="markdown",
            )
        )
        _run(
            update_session(
                test_id,
                status="completed",
                report="# Fusion Energy Report\n\nExecutive summary...",
            )
        )

        response = self.client.get(f"/research/{test_id}/report")
        assert response.status_code == 200
        data = response.json()
        assert data["research_id"] == test_id
        assert "Fusion Energy Report" in data["report_content"]

    def test_get_report_download_markdown(self):
        test_id = "test-report-download-1"
        _run(
            create_session(
                research_id=test_id,
                topic="Solar Physics",
                depth="basic",
                output_format="markdown",
            )
        )
        _run(
            update_session(
                test_id,
                status="completed",
                report="# Solar Report Content",
            )
        )

        response = self.client.get(f"/research/{test_id}/report?download=true")
        assert response.status_code == 200
        assert "Solar Report Content" in response.text
        assert "attachment" in response.headers.get("content-disposition", "")

    def test_get_report_conflict_when_pending(self):
        test_id = "test-pending-session-1"
        _run(
            create_session(
                research_id=test_id,
                topic="Geothermal",
                depth="basic",
                output_format="markdown",
                status="pending",
            )
        )
        response = self.client.get(f"/research/{test_id}/report")
        assert response.status_code == 409

    def test_delete_research_session(self):
        test_id = "test-delete-session-1"
        _run(
            create_session(
                research_id=test_id,
                topic="Carbon Capture",
                depth="basic",
                output_format="markdown",
            )
        )
        response = self.client.delete(f"/research/{test_id}")
        assert response.status_code == 200
        assert response.json()["research_id"] == test_id

        # Verify 404 on subsequent delete
        response2 = self.client.delete(f"/research/{test_id}")
        assert response2.status_code == 404
