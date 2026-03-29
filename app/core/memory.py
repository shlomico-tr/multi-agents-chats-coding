"""Agent memory system for multi-agent workflows (CHK-026 through CHK-029)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from app.core.models import AgentRole, new_id, _now


_ROLE_DESCRIPTIONS: dict[AgentRole, str] = {
    AgentRole.PRODUCT: "Product owner responsible for requirements and prioritisation.",
    AgentRole.ARCHITECT: "System architect responsible for technical design and patterns.",
    AgentRole.PM: "Project manager coordinating workflow, phases, and approvals.",
    AgentRole.DEV: "Developer implementing tasks and producing code artifacts.",
    AgentRole.QA: "Quality assurance engineer validating deliverables and test design.",
}


@dataclass
class MemoryEntry:
    workflow_id: str
    agent: AgentRole
    content: str
    memory_type: str  # 'lane', 'role', 'workflow', 'semantic'
    id: str = field(default_factory=new_id)
    lane_id: Optional[str] = None
    created_at: datetime = field(default_factory=_now)
    promoted: bool = False


class MemoryManager:
    """Manages tiered agent memory backed by SQLiteStorage."""

    def __init__(self, storage, base_dir: str = "memory") -> None:
        from app.core.storage import SQLiteStorage

        self._storage: SQLiteStorage = storage
        self._base_dir = base_dir

    def _save(self, entry: MemoryEntry) -> MemoryEntry:
        conn = self._storage._connect()
        try:
            with self._storage._lock:
                conn.execute(
                    "INSERT OR REPLACE INTO memories "
                    "(id, workflow_id, agent, lane_id, content, memory_type, created_at, promoted) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        entry.id,
                        entry.workflow_id,
                        entry.agent.value,
                        entry.lane_id,
                        entry.content,
                        entry.memory_type,
                        entry.created_at.isoformat(),
                        int(entry.promoted),
                    ),
                )
                conn.commit()
        finally:
            conn.close()
        return entry

    def add_lane_memory(
        self,
        workflow_id: str,
        agent: AgentRole,
        lane_id: str,
        content: str,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            workflow_id=workflow_id,
            agent=agent,
            lane_id=lane_id,
            content=content,
            memory_type="lane",
        )
        return self._save(entry)

    def summarize_lane(
        self,
        workflow_id: str,
        lane_id: str,
        summary: str,
    ) -> MemoryEntry:
        conn = self._storage._connect()
        try:
            with self._storage._lock:
                conn.execute(
                    "UPDATE memories SET promoted = 1 "
                    "WHERE workflow_id = ? AND lane_id = ? AND memory_type = 'lane'",
                    (workflow_id, lane_id),
                )
                conn.commit()

            row = conn.execute(
                "SELECT agent FROM memories "
                "WHERE workflow_id = ? AND lane_id = ? AND memory_type = 'lane' LIMIT 1",
                (workflow_id, lane_id),
            ).fetchone()
            agent = AgentRole(row["agent"]) if row else AgentRole.PM
        finally:
            conn.close()

        entry = MemoryEntry(
            workflow_id=workflow_id,
            agent=agent,
            lane_id=lane_id,
            content=summary,
            memory_type="semantic",
            promoted=True,
        )
        return self._save(entry)

    def add_role_memory(
        self,
        workflow_id: str,
        agent: AgentRole,
        content: str,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            workflow_id=workflow_id,
            agent=agent,
            content=content,
            memory_type="role",
        )
        return self._save(entry)

    def add_workflow_memory(
        self,
        workflow_id: str,
        content: str,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            workflow_id=workflow_id,
            agent=AgentRole.PM,
            content=content,
            memory_type="workflow",
        )
        return self._save(entry)

    def get_wakeup_context(
        self,
        workflow_id: str,
        agent: AgentRole,
        lane_id: Optional[str] = None,
    ) -> dict:
        identity = _ROLE_DESCRIPTIONS.get(agent, agent.value)

        workflow_summary = [
            e.content
            for e in self.get_memories(workflow_id, memory_type="workflow")
        ]

        role_memory = [
            e.content
            for e in self.get_memories(workflow_id, agent=agent, memory_type="role")
        ]

        lane_context: list[str] = []
        if lane_id:
            lane_context = [
                e.content
                for e in self.get_memories(workflow_id, agent=agent, memory_type="lane")
                if e.lane_id == lane_id and not e.promoted
            ]

        semantic_memories = [
            e.content
            for e in self.get_memories(workflow_id, memory_type="semantic")
            if e.agent == agent or e.memory_type == "semantic"
        ]

        return {
            "identity": identity,
            "workflow_summary": workflow_summary,
            "role_memory": role_memory,
            "lane_context": lane_context,
            "semantic_memories": semantic_memories,
        }

    def promote_memory(self, memory_id: str) -> Optional[MemoryEntry]:
        conn = self._storage._connect()
        try:
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if not row:
                return None

            content = row["content"]
            workflow_id = row["workflow_id"]

            promoted_rows = conn.execute(
                "SELECT content FROM memories "
                "WHERE workflow_id = ? AND promoted = 1",
                (workflow_id,),
            ).fetchall()

            with self._storage._lock:
                for pr in promoted_rows:
                    existing = pr["content"]
                    if existing in content or content in existing:
                        conn.execute(
                            "UPDATE memories SET promoted = 1 WHERE id = ?", (memory_id,)
                        )
                        conn.commit()
                        row2 = conn.execute(
                            "SELECT * FROM memories WHERE id = ?", (memory_id,)
                        ).fetchone()
                        return self._row_to_entry(row2)

                conn.execute(
                    "UPDATE memories SET promoted = 1 WHERE id = ?", (memory_id,)
                )
                conn.commit()

            row2 = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            return self._row_to_entry(row2)
        finally:
            conn.close()

    def get_memories(
        self,
        workflow_id: str,
        agent: Optional[AgentRole] = None,
        memory_type: Optional[str] = None,
    ) -> list[MemoryEntry]:
        query = "SELECT * FROM memories WHERE workflow_id = ?"
        params: list = [workflow_id]

        if agent is not None:
            query += " AND agent = ?"
            params.append(agent.value)

        if memory_type is not None:
            query += " AND memory_type = ?"
            params.append(memory_type)

        query += " ORDER BY created_at"
        conn = self._storage._connect()
        try:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_entry(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def _row_to_entry(r) -> MemoryEntry:
        from datetime import datetime

        return MemoryEntry(
            id=r["id"],
            workflow_id=r["workflow_id"],
            agent=AgentRole(r["agent"]),
            lane_id=r["lane_id"],
            content=r["content"],
            memory_type=r["memory_type"],
            created_at=datetime.fromisoformat(r["created_at"]),
            promoted=bool(r["promoted"]),
        )
