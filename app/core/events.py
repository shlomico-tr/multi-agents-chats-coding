"""Structured event schema and append-only event log for the workflow system."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from app.core.models import AgentRole


# ── Event Types ───────────────────────────────────────────────────────


class EventType(str, Enum):
    WORKFLOW_CREATED = "workflow_created"
    STAGE_CHANGED = "stage_changed"
    PHASE_STARTED = "phase_started"
    PHASE_COMPLETED = "phase_completed"
    TASK_STATUS_CHANGED = "task_status_changed"
    LEASE_OPENED = "lease_opened"
    LEASE_CLOSED = "lease_closed"
    MESSAGE_EMITTED = "message_emitted"
    ARTIFACT_CREATED = "artifact_created"
    ARTIFACT_UPDATED = "artifact_updated"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_RESOLVED = "approval_resolved"
    AGENT_THINKING = "agent_thinking"
    AGENT_ERROR = "agent_error"


# ── Event Data ────────────────────────────────────────────────────────


@dataclass
class WorkflowEvent:
    id: str
    workflow_id: str
    event_type: EventType
    agent: AgentRole | None
    timestamp: datetime
    payload: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)


# ── Event Log ─────────────────────────────────────────────────────────


class EventLog:
    def __init__(self, storage=None) -> None:
        self._events: list[WorkflowEvent] = []
        self._storage = storage
        self._on_append = None

    def set_storage(self, storage) -> None:
        """Set the storage backend for persisting events."""
        self._storage = storage

    def set_on_append(self, callback) -> None:
        """Register callback(event) fired each time an event is appended."""
        self._on_append = callback

    def append(self, event: WorkflowEvent) -> None:
        self._events.append(event)
        if self._storage is not None:
            try:
                self._storage.save_event(event)
            except Exception:
                pass
        if self._on_append is not None:
            try:
                self._on_append(event)
            except Exception:
                pass

    def get_events(self, workflow_id: str) -> list[WorkflowEvent]:
        return [e for e in self._events if e.workflow_id == workflow_id]

    def get_events_by_type(
        self, workflow_id: str, event_type: EventType
    ) -> list[WorkflowEvent]:
        return [
            e
            for e in self._events
            if e.workflow_id == workflow_id and e.event_type == event_type
        ]

    def get_latest(
        self, workflow_id: str, event_type: EventType
    ) -> WorkflowEvent | None:
        matches = self.get_events_by_type(workflow_id, event_type)
        return matches[-1] if matches else None

    def to_dicts(self) -> list[dict]:
        results = []
        for event in self._events:
            d = asdict(event)
            d["event_type"] = event.event_type.value
            d["agent"] = event.agent.value if event.agent else None
            d["timestamp"] = event.timestamp.isoformat()
            results.append(d)
        return results

    def clear(self) -> None:
        self._events.clear()


# ── Helper ────────────────────────────────────────────────────────────


def create_event(
    workflow_id: str,
    event_type: EventType,
    agent: AgentRole | None = None,
    payload: dict | None = None,
    metadata: dict | None = None,
) -> WorkflowEvent:
    return WorkflowEvent(
        id=str(uuid4()),
        workflow_id=workflow_id,
        event_type=event_type,
        agent=agent,
        timestamp=datetime.now(timezone.utc),
        payload=payload or {},
        metadata=metadata or {},
    )
