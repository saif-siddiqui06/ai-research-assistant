"""SQLite database access layer using aiosqlite."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import aiosqlite

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS research_sessions (
    research_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    depth TEXT NOT NULL,
    output_format TEXT NOT NULL,
    status TEXT NOT NULL,
    specification TEXT,
    questions TEXT,
    sources TEXT,
    findings TEXT,
    quality_check TEXT,
    report TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    """Return the database file path from settings."""
    settings = get_settings()
    path = settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


async def init_db() -> None:
    """Initialize database tables."""
    db_path = get_db_path()
    logger.info("Initializing SQLite database at: %s", db_path)
    async with aiosqlite.connect(db_path) as db:
        await db.execute(CREATE_TABLES_SQL)
        await db.commit()


async def create_session(
    research_id: str,
    topic: str,
    depth: str,
    output_format: str,
    status: str = "pending",
) -> dict[str, Any]:
    """Insert a new research session record."""
    now = datetime.now(timezone.utc).isoformat()
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO research_sessions (
                research_id, topic, depth, output_format, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (research_id, topic, depth, output_format, status, now, now),
        )
        await db.commit()
    return {
        "research_id": research_id,
        "topic": topic,
        "depth": depth,
        "output_format": output_format,
        "status": status,
        "created_at": now,
        "updated_at": now,
    }


async def update_session(
    research_id: str,
    *,
    status: Optional[str] = None,
    specification: Optional[dict] = None,
    questions: Optional[list] = None,
    sources: Optional[list] = None,
    findings: Optional[list] = None,
    quality_check: Optional[dict] = None,
    report: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """Update fields of an existing research session."""
    now = datetime.now(timezone.utc).isoformat()
    fields: list[str] = ["updated_at = ?"]
    params: list[Any] = [now]

    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if specification is not None:
        fields.append("specification = ?")
        params.append(json.dumps(specification))
    if questions is not None:
        fields.append("questions = ?")
        params.append(json.dumps(questions))
    if sources is not None:
        fields.append("sources = ?")
        params.append(json.dumps(sources))
    if findings is not None:
        fields.append("findings = ?")
        params.append(json.dumps(findings))
    if quality_check is not None:
        fields.append("quality_check = ?")
        params.append(json.dumps(quality_check))
    if report is not None:
        fields.append("report = ?")
        params.append(report)
    if error_message is not None:
        fields.append("error_message = ?")
        params.append(error_message)

    params.append(research_id)
    sql = f"UPDATE research_sessions SET {', '.join(fields)} WHERE research_id = ?"

    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, params)
        await db.commit()


async def get_session(research_id: str) -> Optional[dict[str, Any]]:
    """Retrieve a single session by research_id."""
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM research_sessions WHERE research_id = ?",
            (research_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            data = dict(row)
            # Parse JSON fields
            for json_field in ["specification", "questions", "sources", "findings", "quality_check"]:
                if data.get(json_field):
                    try:
                        data[json_field] = json.loads(data[json_field])
                    except Exception:
                        pass
            return data


async def get_all_sessions(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """Retrieve all sessions ordered by creation date descending."""
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT research_id, topic, depth, output_format, status,
                   created_at, updated_at, error_message
            FROM research_sessions
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def count_sessions() -> int:
    """Return total number of research sessions."""
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        async with db.execute("SELECT COUNT(*) FROM research_sessions") as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


async def delete_session(research_id: str) -> bool:
    """Delete a research session by research_id. Returns True if deleted."""
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(
            "DELETE FROM research_sessions WHERE research_id = ?",
            (research_id,),
        )
        await db.commit()
        return cursor.rowcount > 0
