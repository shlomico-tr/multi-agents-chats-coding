"""CHK-042: Event log and audit replay tests.

Covers event ordering, type filtering, conversation reconstruction,
and replay helper that reads events to reconstruct the discussion.
"""

import json

import pytest

from app.core.artifacts import ArtifactManager
from app.core.discussion_engine import DiscussionEngine
from app.core.events import EventLog, EventType, create_event
from app.core.models import AgentRole, ArtifactType, WorkflowStage
from app.core.orchestrator import WorkflowOrchestrator
from app.core.storage import SQLiteStorage


# ── Fixtures ──────────────────────────────────────────────────────────


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def storage(db_path):
    s = SQLiteStorage(db_path)
    yield s
    s.close()


@pytest.fixture
def event_log():
    return EventLog()


@pytest.fixture
def orchestrator(tmp_path, storage, event_log):
    orch = WorkflowOrchestrator(storage, event_log)
    orch._artifacts = ArtifactManager(storage, base_dir=str(tmp_path / "artifacts"))
    return orch


# ── Replay helper ─────────────────────────────────────────────────────


def replay_conversation(event_log: EventLog, workflow_id: str) -> list[dict]:
    """Reconstruct conversation from events — agent messages in order."""
    events = event_log.get_events(workflow_id)
    conversation = []
    for e in events:
        if e.event_type == EventType.MESSAGE_EMITTED:
            conversation.append({
                "agent": e.agent.value if e.agent else None,
                "content": e.payload.get("content", ""),
                "round": e.payload.get("round"),
                "timestamp": e.timestamp.isoformat(),
            })
    return conversation


def replay_stage_transitions(event_log: EventLog, workflow_id: str) -> list[dict]:
    """Reconstruct stage transition sequence from events."""
    events = event_log.get_events_by_type(workflow_id, EventType.STAGE_CHANGED)
    return [{"from": e.payload["from"], "to": e.payload["to"]} for e in events]


# ── Event ordering ────────────────────────────────────────────────────


class TestEventOrdering:
    def test_events_in_append_order(self, event_log):
        for i in range(10):
            event = create_event("wf1", EventType.MESSAGE_EMITTED, AgentRole.DEV, {"seq": i})
            event_log.append(event)

        events = event_log.get_events("wf1")
        assert len(events) == 10
        for i, e in enumerate(events):
            assert e.payload["seq"] == i

    def test_timestamps_are_monotonic(self, event_log):
        for _ in range(5):
            event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM))

        events = event_log.get_events("wf1")
        for i in range(1, len(events)):
            assert events[i].timestamp >= events[i - 1].timestamp


# ── Event type filtering ─────────────────────────────────────────────


class TestEventTypeFiltering:
    def test_filter_by_type(self, event_log):
        event_log.append(create_event("wf1", EventType.WORKFLOW_CREATED, AgentRole.PM))
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM))
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM))
        event_log.append(create_event("wf1", EventType.LEASE_OPENED, AgentRole.PM))

        stage_events = event_log.get_events_by_type("wf1", EventType.STAGE_CHANGED)
        assert len(stage_events) == 2

        created = event_log.get_events_by_type("wf1", EventType.WORKFLOW_CREATED)
        assert len(created) == 1

    def test_filter_returns_empty_for_missing_type(self, event_log):
        event_log.append(create_event("wf1", EventType.WORKFLOW_CREATED, AgentRole.PM))
        assert event_log.get_events_by_type("wf1", EventType.AGENT_ERROR) == []

    def test_get_latest_event(self, event_log):
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM, {"v": 1}))
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM, {"v": 2}))
        latest = event_log.get_latest("wf1", EventType.STAGE_CHANGED)
        assert latest is not None
        assert latest.payload["v"] == 2

    def test_get_latest_returns_none_when_empty(self, event_log):
        assert event_log.get_latest("wf1", EventType.STAGE_CHANGED) is None

    def test_events_isolated_by_workflow(self, event_log):
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM))
        event_log.append(create_event("wf2", EventType.STAGE_CHANGED, AgentRole.PM))

        assert len(event_log.get_events("wf1")) == 1
        assert len(event_log.get_events("wf2")) == 1


# ── Serialization ────────────────────────────────────────────────────


class TestEventSerialization:
    def test_to_dicts(self, event_log):
        event_log.append(create_event("wf1", EventType.WORKFLOW_CREATED, AgentRole.PM, {"k": "v"}))
        dicts = event_log.to_dicts()
        assert len(dicts) == 1
        d = dicts[0]
        assert d["event_type"] == "workflow_created"
        assert d["agent"] == "pm"
        assert d["payload"]["k"] == "v"
        # Should be JSON serializable
        json.dumps(dicts)

    def test_to_dicts_with_no_agent(self, event_log):
        event_log.append(create_event("wf1", EventType.AGENT_ERROR, agent=None))
        dicts = event_log.to_dicts()
        assert dicts[0]["agent"] is None


# ── Spec generation + review replay ──────────────────────────────────


class TestSpecReviewReplay:
    def test_all_events_logged_in_order(self, orchestrator, event_log):
        wf = orchestrator.start_workflow("Feature", "Build a widget")

        # Spec generation
        orchestrator.run_spec_generation(
            wf.id,
            generate_callback=lambda wid, desc: "# Spec\nBuild a widget",
        )

        # Spec review with auto-approve
        call_count = [0]

        def reviewer_cb(history):
            call_count[0] += 1
            return "APPROVED. Looks good."

        def defender_cb(history):
            return "Revised spec content"

        orchestrator.run_spec_review(wf.id, reviewer_cb, defender_cb)

        # Verify events
        all_events = event_log.get_events(wf.id)
        assert len(all_events) > 0

        # Check event types present
        types = [e.event_type for e in all_events]
        assert EventType.WORKFLOW_CREATED in types
        assert EventType.STAGE_CHANGED in types
        assert EventType.LEASE_OPENED in types
        assert EventType.LEASE_CLOSED in types
        assert EventType.MESSAGE_EMITTED in types

    def test_replay_reconstructs_conversation(self, orchestrator, event_log):
        wf = orchestrator.start_workflow("Feature", "Build it")
        orchestrator.run_spec_generation(
            wf.id,
            generate_callback=lambda wid, desc: "# Spec content",
        )

        round_count = [0]

        def reviewer_cb(history):
            round_count[0] += 1
            if round_count[0] >= 2:
                return "APPROVED. Ship it."
            return "Please clarify the error handling section."

        def defender_cb(history):
            return "I've clarified the error handling."

        orchestrator.run_spec_review(wf.id, reviewer_cb, defender_cb)

        conversation = replay_conversation(event_log, wf.id)
        assert len(conversation) >= 2
        # First message is from reviewer
        assert conversation[0]["agent"] == "architect"
        assert "clarify" in conversation[0]["content"]

    def test_replay_stage_transitions(self, orchestrator, event_log):
        wf = orchestrator.start_workflow("Feature", "Build it")
        orchestrator.run_spec_generation(
            wf.id,
            generate_callback=lambda wid, desc: "# Spec",
        )
        orchestrator.run_spec_review(
            wf.id,
            reviewer_callback=lambda h: "APPROVED",
            defender_callback=lambda h: "Final spec",
        )

        transitions = replay_stage_transitions(event_log, wf.id)
        # spec_in_progress → spec_under_review → plan_in_progress
        assert len(transitions) == 2
        assert transitions[0]["from"] == "spec_in_progress"
        assert transitions[0]["to"] == "spec_under_review"
        assert transitions[1]["from"] == "spec_under_review"
        assert transitions[1]["to"] == "plan_in_progress"


# ── Clear and rebuild ────────────────────────────────────────────────


class TestEventLogClear:
    def test_clear_removes_all_events(self, event_log):
        event_log.append(create_event("wf1", EventType.WORKFLOW_CREATED, AgentRole.PM))
        event_log.append(create_event("wf1", EventType.STAGE_CHANGED, AgentRole.PM))
        assert len(event_log.get_events("wf1")) == 2

        event_log.clear()
        assert len(event_log.get_events("wf1")) == 0
