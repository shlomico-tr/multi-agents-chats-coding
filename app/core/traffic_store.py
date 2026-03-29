"""SQLite-backed store for Meridian request/response traffic with 24h retention."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone


class TrafficStore:
    """Stores full Meridian request/response payloads for debugging.

    Records auto-expire after 24 hours. Thread-safe.
    """

    RETENTION_SECONDS = 86400  # 24 hours

    def __init__(self, db_path: str = "workflow.db") -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS meridian_traffic (
                    id            TEXT PRIMARY KEY,
                    workflow_id   TEXT,
                    agent         TEXT,
                    model         TEXT,
                    system_prompt TEXT,
                    messages_json TEXT,
                    response      TEXT,
                    duration_ms   INTEGER,
                    status        TEXT DEFAULT 'ok',
                    created_at    REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_traffic_workflow
                    ON meridian_traffic(workflow_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_traffic_created
                    ON meridian_traffic(created_at);
            """)
        self._purge_old()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def record(
        self,
        *,
        workflow_id: str | None = None,
        agent: str | None = None,
        model: str | None = None,
        system_prompt: str = "",
        messages: list[dict] | None = None,
        response: str = "",
        duration_ms: int = 0,
        status: str = "ok",
    ) -> str:
        traffic_id = str(uuid.uuid4())
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO meridian_traffic "
                    "(id, workflow_id, agent, model, system_prompt, messages_json, response, duration_ms, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        traffic_id,
                        workflow_id,
                        agent,
                        model,
                        system_prompt,
                        json.dumps(messages or [], ensure_ascii=False),
                        response,
                        duration_ms,
                        status,
                        now,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return traffic_id

    def get_by_workflow(self, workflow_id: str, limit: int = 100) -> list[dict]:
        self._purge_old()
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM meridian_traffic WHERE workflow_id = ? ORDER BY created_at DESC LIMIT ?",
                (workflow_id, limit),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]
        finally:
            conn.close()

    def get_by_id(self, traffic_id: str) -> dict | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM meridian_traffic WHERE id = ?", (traffic_id,)
            ).fetchone()
            return self._row_to_dict(row) if row else None
        finally:
            conn.close()

    def find_by_timestamp(
        self,
        workflow_id: str,
        agent: str,
        timestamp: float,
        window_seconds: float = 30,
    ) -> dict | None:
        """Find the traffic entry closest to a given timestamp for a workflow+agent."""
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM meridian_traffic "
                "WHERE workflow_id = ? AND agent = ? "
                "AND created_at BETWEEN ? AND ? "
                "ORDER BY ABS(created_at - ?) LIMIT 1",
                (
                    workflow_id,
                    agent,
                    timestamp - window_seconds,
                    timestamp + window_seconds,
                    timestamp,
                ),
            ).fetchone()
            return self._row_to_dict(row) if row else None
        finally:
            conn.close()

    def get_recent(self, limit: int = 50) -> list[dict]:
        self._purge_old()
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM meridian_traffic ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]
        finally:
            conn.close()

    def _purge_old(self) -> None:
        cutoff = time.time() - self.RETENTION_SECONDS
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "DELETE FROM meridian_traffic WHERE created_at < ?", (cutoff,)
                )
                conn.commit()
            finally:
                conn.close()

    @staticmethod
    def _row_to_dict(r: sqlite3.Row) -> dict:
        return {
            "id": r["id"],
            "workflow_id": r["workflow_id"],
            "agent": r["agent"],
            "model": r["model"],
            "system_prompt": r["system_prompt"],
            "messages": json.loads(r["messages_json"]),
            "response": r["response"],
            "duration_ms": r["duration_ms"],
            "status": r["status"],
            "created_at": datetime.fromtimestamp(
                r["created_at"], tz=timezone.utc
            ).isoformat(),
        }
