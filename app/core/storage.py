"""SQLite-backed persistent storage for workflow state."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional

from app.core.events import EventType, WorkflowEvent
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    ApprovalGate,
    ApprovalStatus,
    ArtifactRecord,
    ArtifactType,
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
)

_ISO_FMT = "%Y-%m-%dT%H:%M:%S.%f%z"


def _dt_to_str(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _str_to_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s)


class SQLiteStorage:
    """Persistent SQLite storage for all workflow entities.

    Uses a per-call connection pattern to avoid threading issues with shared
    SQLite connections. A threading lock serialises all writes.
    """

    def __init__(self, db_path: str = "workflow.db") -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            self._create_tables_on(conn)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ── Schema ────────────────────────────────────────────────────────

    def _create_tables_on(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workflows (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                description TEXT NOT NULL,
                stage       TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS phases (
                id            TEXT PRIMARY KEY,
                workflow_id   TEXT NOT NULL REFERENCES workflows(id),
                phase_title   TEXT NOT NULL,
                phase_order   INTEGER NOT NULL,
                status        TEXT NOT NULL,
                started_at    TEXT,
                completed_at  TEXT
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id            TEXT PRIMARY KEY,
                phase_id      TEXT NOT NULL REFERENCES phases(id),
                workflow_id   TEXT NOT NULL REFERENCES workflows(id),
                title         TEXT NOT NULL,
                description   TEXT NOT NULL,
                status        TEXT NOT NULL,
                assigned_to   TEXT NOT NULL,
                fix_attempts  INTEGER NOT NULL DEFAULT 0,
                output        TEXT
            );

            CREATE TABLE IF NOT EXISTS approvals (
                id          TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL REFERENCES workflows(id),
                gate_type   TEXT NOT NULL,
                status      TEXT NOT NULL,
                reviewer    TEXT,
                comment     TEXT,
                created_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS leases (
                id           TEXT PRIMARY KEY,
                workflow_id  TEXT NOT NULL REFERENCES workflows(id),
                lane_type    TEXT NOT NULL,
                participants TEXT NOT NULL,
                opened_at    TEXT NOT NULL,
                closed_at    TEXT,
                round_count  INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS events (
                id          TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL REFERENCES workflows(id),
                event_type  TEXT NOT NULL,
                agent       TEXT,
                timestamp   TEXT NOT NULL,
                payload     TEXT NOT NULL,
                metadata    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS artifacts (
                id            TEXT PRIMARY KEY,
                workflow_id   TEXT NOT NULL REFERENCES workflows(id),
                artifact_type TEXT NOT NULL,
                file_path     TEXT NOT NULL,
                version       INTEGER NOT NULL DEFAULT 1,
                created_at    TEXT NOT NULL,
                updated_at    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS checkpoints (
                id          TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL REFERENCES workflows(id),
                stage       TEXT NOT NULL,
                snapshot    TEXT NOT NULL,
                created_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memories (
                id          TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                agent       TEXT NOT NULL,
                lane_id     TEXT,
                content     TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                promoted    INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS workflow_context (
                workflow_id TEXT NOT NULL REFERENCES workflows(id),
                key         TEXT NOT NULL,
                value       TEXT NOT NULL,
                PRIMARY KEY (workflow_id, key)
            );
            """
        )

    # ── Workflows ─────────────────────────────────────────────────────

    def save_workflow(self, run: WorkflowRun) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO workflows (id, title, description, stage, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        run.id,
                        run.title,
                        run.description,
                        run.stage.value,
                        _dt_to_str(run.created_at),
                        _dt_to_str(run.updated_at),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_workflow(self, workflow_id: str) -> Optional[WorkflowRun]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM workflows WHERE id = ?", (workflow_id,)
            ).fetchone()
            if not row:
                return None
            return WorkflowRun(
                id=row["id"],
                title=row["title"],
                description=row["description"],
                stage=WorkflowStage(row["stage"]),
                created_at=_str_to_dt(row["created_at"]),
                updated_at=_str_to_dt(row["updated_at"]),
            )
        finally:
            conn.close()

    def list_workflows(self) -> list[WorkflowRun]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM workflows ORDER BY created_at"
            ).fetchall()
            return [
                WorkflowRun(
                    id=r["id"],
                    title=r["title"],
                    description=r["description"],
                    stage=WorkflowStage(r["stage"]),
                    created_at=_str_to_dt(r["created_at"]),
                    updated_at=_str_to_dt(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ── Workflow Context (key/value store per workflow) ─────────────

    def set_workflow_context(self, workflow_id: str, key: str, value: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO workflow_context (workflow_id, key, value) "
                    "VALUES (?, ?, ?)",
                    (workflow_id, key, value),
                )
                conn.commit()
            finally:
                conn.close()

    def get_workflow_context(self, workflow_id: str, key: str) -> Optional[str]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT value FROM workflow_context WHERE workflow_id = ? AND key = ?",
                (workflow_id, key),
            ).fetchone()
            return row["value"] if row else None
        finally:
            conn.close()

    def get_all_workflow_context(self, workflow_id: str) -> dict[str, str]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT key, value FROM workflow_context WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchall()
            return {r["key"]: r["value"] for r in rows}
        finally:
            conn.close()

    # ── Phases ────────────────────────────────────────────────────────

    def save_phase(self, phase: PhaseRun) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO phases (id, workflow_id, phase_title, phase_order, status, started_at, completed_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        phase.id,
                        phase.workflow_id,
                        phase.phase_title,
                        phase.phase_order,
                        phase.status.value,
                        _dt_to_str(phase.started_at),
                        _dt_to_str(phase.completed_at),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_phases(self, workflow_id: str) -> list[PhaseRun]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM phases WHERE workflow_id = ? ORDER BY phase_order",
                (workflow_id,),
            ).fetchall()
            return [
                PhaseRun(
                    id=r["id"],
                    workflow_id=r["workflow_id"],
                    phase_title=r["phase_title"],
                    phase_order=r["phase_order"],
                    status=PhaseStatus(r["status"]),
                    started_at=_str_to_dt(r["started_at"]),
                    completed_at=_str_to_dt(r["completed_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    def get_phase(self, phase_id: str) -> Optional[PhaseRun]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM phases WHERE id = ?", (phase_id,)
            ).fetchone()
            if not row:
                return None
            return PhaseRun(
                id=row["id"],
                workflow_id=row["workflow_id"],
                phase_title=row["phase_title"],
                phase_order=row["phase_order"],
                status=PhaseStatus(row["status"]),
                started_at=_str_to_dt(row["started_at"]),
                completed_at=_str_to_dt(row["completed_at"]),
            )
        finally:
            conn.close()

    # ── Tasks ─────────────────────────────────────────────────────────

    def save_task(self, task: TaskNode) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO tasks (id, phase_id, workflow_id, title, description, status, assigned_to, fix_attempts, output) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        task.id,
                        task.phase_id,
                        task.workflow_id,
                        task.title,
                        task.description,
                        task.status.value,
                        task.assigned_to.value,
                        task.fix_attempts,
                        task.output,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_task(self, task_id: str) -> Optional[TaskNode]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if not row:
                return None
            return self._row_to_task(row)
        finally:
            conn.close()

    def get_tasks(self, phase_id: str) -> list[TaskNode]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE phase_id = ?", (phase_id,)
            ).fetchall()
            return [self._row_to_task(r) for r in rows]
        finally:
            conn.close()

    def get_tasks_by_workflow(self, workflow_id: str) -> list[TaskNode]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE workflow_id = ?", (workflow_id,)
            ).fetchall()
            return [self._row_to_task(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def _row_to_task(r: sqlite3.Row) -> TaskNode:
        return TaskNode(
            id=r["id"],
            phase_id=r["phase_id"],
            workflow_id=r["workflow_id"],
            title=r["title"],
            description=r["description"],
            status=TaskStatus(r["status"]),
            assigned_to=AgentRole(r["assigned_to"]),
            fix_attempts=r["fix_attempts"],
            output=r["output"],
        )

    # ── Approvals ─────────────────────────────────────────────────────

    def save_approval(self, gate: ApprovalGate) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO approvals (id, workflow_id, gate_type, status, reviewer, comment, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        gate.id,
                        gate.workflow_id,
                        gate.gate_type,
                        gate.status.value,
                        gate.reviewer,
                        gate.comment,
                        _dt_to_str(gate.created_at),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_approvals(self, workflow_id: str) -> list[ApprovalGate]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE workflow_id = ? ORDER BY created_at",
                (workflow_id,),
            ).fetchall()
            return [
                ApprovalGate(
                    id=r["id"],
                    workflow_id=r["workflow_id"],
                    gate_type=r["gate_type"],
                    status=ApprovalStatus(r["status"]),
                    reviewer=r["reviewer"],
                    comment=r["comment"],
                    created_at=_str_to_dt(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ── Leases ────────────────────────────────────────────────────────

    def save_lease(self, lease: ActiveDialogueLease) -> None:
        participants_json = json.dumps([p.value for p in lease.participants])
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO leases (id, workflow_id, lane_type, participants, opened_at, closed_at, round_count) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        lease.id,
                        lease.workflow_id,
                        lease.lane_type,
                        participants_json,
                        _dt_to_str(lease.opened_at),
                        _dt_to_str(lease.closed_at),
                        lease.round_count,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_active_lease(self, workflow_id: str) -> Optional[ActiveDialogueLease]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM leases WHERE workflow_id = ? AND closed_at IS NULL ORDER BY opened_at DESC LIMIT 1",
                (workflow_id,),
            ).fetchone()
            if not row:
                return None
            return self._row_to_lease(row)
        finally:
            conn.close()

    def get_leases(self, workflow_id: str) -> list[ActiveDialogueLease]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM leases WHERE workflow_id = ? ORDER BY opened_at",
                (workflow_id,),
            ).fetchall()
            return [self._row_to_lease(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def _row_to_lease(r: sqlite3.Row) -> ActiveDialogueLease:
        participants = [AgentRole(v) for v in json.loads(r["participants"])]
        return ActiveDialogueLease(
            id=r["id"],
            workflow_id=r["workflow_id"],
            lane_type=r["lane_type"],
            participants=participants,
            opened_at=_str_to_dt(r["opened_at"]),
            closed_at=_str_to_dt(r["closed_at"]),
            round_count=r["round_count"],
        )

    # ── Events ────────────────────────────────────────────────────────

    def save_event(self, event: WorkflowEvent) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO events (id, workflow_id, event_type, agent, timestamp, payload, metadata) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        event.id,
                        event.workflow_id,
                        event.event_type.value,
                        event.agent.value if event.agent else None,
                        _dt_to_str(event.timestamp),
                        json.dumps(event.payload),
                        json.dumps(event.metadata),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_events(self, workflow_id: str) -> list[WorkflowEvent]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM events WHERE workflow_id = ? ORDER BY timestamp",
                (workflow_id,),
            ).fetchall()
            return [
                WorkflowEvent(
                    id=r["id"],
                    workflow_id=r["workflow_id"],
                    event_type=EventType(r["event_type"]),
                    agent=AgentRole(r["agent"]) if r["agent"] else None,
                    timestamp=_str_to_dt(r["timestamp"]),
                    payload=json.loads(r["payload"]),
                    metadata=json.loads(r["metadata"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ── Artifacts ─────────────────────────────────────────────────────

    def save_artifact(self, record: ArtifactRecord) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO artifacts (id, workflow_id, artifact_type, file_path, version, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.id,
                        record.workflow_id,
                        record.artifact_type.value,
                        record.file_path,
                        record.version,
                        _dt_to_str(record.created_at),
                        _dt_to_str(record.updated_at),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def get_artifacts(self, workflow_id: str) -> list[ArtifactRecord]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE workflow_id = ? ORDER BY created_at",
                (workflow_id,),
            ).fetchall()
            return [
                ArtifactRecord(
                    id=r["id"],
                    workflow_id=r["workflow_id"],
                    artifact_type=ArtifactType(r["artifact_type"]),
                    file_path=r["file_path"],
                    version=r["version"],
                    created_at=_str_to_dt(r["created_at"]),
                    updated_at=_str_to_dt(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ── Checkpoints ──────────────────────────────────────────────────

    def save_checkpoint(
        self, workflow_id: str, stage: WorkflowStage, snapshot: dict
    ) -> str:
        from app.core.models import new_id, _now

        cp_id = new_id()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO checkpoints (id, workflow_id, stage, snapshot, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        cp_id,
                        workflow_id,
                        stage.value,
                        json.dumps(snapshot),
                        _dt_to_str(_now()),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return cp_id

    def get_checkpoints(self, workflow_id: str) -> list[dict]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM checkpoints WHERE workflow_id = ? ORDER BY created_at",
                (workflow_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "workflow_id": r["workflow_id"],
                    "stage": r["stage"],
                    "snapshot": json.loads(r["snapshot"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def get_latest_checkpoint(self, workflow_id: str) -> dict | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM checkpoints WHERE workflow_id = ? ORDER BY created_at DESC LIMIT 1",
                (workflow_id,),
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "workflow_id": row["workflow_id"],
                "stage": row["stage"],
                "snapshot": json.loads(row["snapshot"]),
                "created_at": row["created_at"],
            }
        finally:
            conn.close()

    def get_active_workflows(self) -> list[WorkflowRun]:
        terminal = ("done", "cancelled", "blocked")
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM workflows WHERE stage NOT IN (?, ?, ?) ORDER BY created_at",
                terminal,
            ).fetchall()
            return [
                WorkflowRun(
                    id=r["id"],
                    title=r["title"],
                    description=r["description"],
                    stage=WorkflowStage(r["stage"]),
                    created_at=_str_to_dt(r["created_at"]),
                    updated_at=_str_to_dt(r["updated_at"]),
                )
                for r in rows
            ]
        finally:
            conn.close()

    # ── Lifecycle ─────────────────────────────────────────────────────

    def close(self) -> None:
        pass
