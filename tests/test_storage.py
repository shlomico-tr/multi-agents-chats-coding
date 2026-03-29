"""Tests for SQLiteStorage – verifies state survives restart (CHK-004 exit criteria)."""

import os
import tempfile

import pytest

from app.core.events import EventType, WorkflowEvent, create_event
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    ApprovalGate,
    ArtifactRecord,
    ArtifactType,
    PhaseRun,
    TaskNode,
    WorkflowRun,
    WorkflowStage,
)
from app.core.storage import SQLiteStorage


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def storage(db_path):
    s = SQLiteStorage(db_path)
    yield s
    s.close()


class TestWorkflow:
    def test_save_and_get(self, storage):
        wf = WorkflowRun(title="My Feature", description="Build it")
        storage.save_workflow(wf)
        loaded = storage.get_workflow(wf.id)
        assert loaded is not None
        assert loaded.title == "My Feature"
        assert loaded.stage == WorkflowStage.SPEC_IN_PROGRESS

    def test_list_workflows(self, storage):
        storage.save_workflow(WorkflowRun(title="A", description="a"))
        storage.save_workflow(WorkflowRun(title="B", description="b"))
        assert len(storage.list_workflows()) == 2

    def test_upsert(self, storage):
        wf = WorkflowRun(title="V1", description="d")
        storage.save_workflow(wf)
        wf.stage = WorkflowStage.DONE
        storage.save_workflow(wf)
        loaded = storage.get_workflow(wf.id)
        assert loaded.stage == WorkflowStage.DONE

    def test_get_missing(self, storage):
        assert storage.get_workflow("nonexistent") is None


class TestPhase:
    def test_save_and_get(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        p = PhaseRun(workflow_id=wf.id, phase_title="Spec", phase_order=0)
        storage.save_phase(p)
        phases = storage.get_phases(wf.id)
        assert len(phases) == 1
        assert phases[0].phase_title == "Spec"


class TestTask:
    def test_save_get_by_phase_and_workflow(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        p = PhaseRun(workflow_id=wf.id, phase_title="Dev", phase_order=1)
        storage.save_phase(p)
        t = TaskNode(
            phase_id=p.id,
            workflow_id=wf.id,
            title="Code it",
            description="write code",
            assigned_to=AgentRole.DEV,
        )
        storage.save_task(t)

        assert storage.get_task(t.id) is not None
        assert len(storage.get_tasks(p.id)) == 1
        assert len(storage.get_tasks_by_workflow(wf.id)) == 1

    def test_get_missing(self, storage):
        assert storage.get_task("nope") is None


class TestApproval:
    def test_save_and_get(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        gate = ApprovalGate(workflow_id=wf.id, gate_type="spec_review")
        storage.save_approval(gate)
        approvals = storage.get_approvals(wf.id)
        assert len(approvals) == 1
        assert approvals[0].gate_type == "spec_review"


class TestLease:
    def test_active_and_closed(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        lease = ActiveDialogueLease(
            workflow_id=wf.id,
            lane_type="review",
            participants=[AgentRole.PRODUCT, AgentRole.ARCHITECT],
        )
        storage.save_lease(lease)

        active = storage.get_active_lease(wf.id)
        assert active is not None
        assert AgentRole.PRODUCT in active.participants

        # Close the lease
        from app.core.models import _now

        lease.closed_at = _now()
        storage.save_lease(lease)
        assert storage.get_active_lease(wf.id) is None
        assert len(storage.get_leases(wf.id)) == 1


class TestEvent:
    def test_save_and_get(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        event = create_event(
            workflow_id=wf.id,
            event_type=EventType.WORKFLOW_CREATED,
            agent=AgentRole.PM,
            payload={"key": "value"},
        )
        storage.save_event(event)
        events = storage.get_events(wf.id)
        assert len(events) == 1
        assert events[0].payload == {"key": "value"}
        assert events[0].agent == AgentRole.PM


class TestArtifact:
    def test_save_and_get(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)
        art = ArtifactRecord(
            workflow_id=wf.id,
            artifact_type=ArtifactType.SPEC,
            file_path="docs/spec.md",
        )
        storage.save_artifact(art)
        artifacts = storage.get_artifacts(wf.id)
        assert len(artifacts) == 1
        assert artifacts[0].file_path == "docs/spec.md"


class TestSurvivesRestart:
    """Exit criteria: save → close → reopen → load back."""

    def test_workflow_survives_restart(self, db_path):
        # Save
        s1 = SQLiteStorage(db_path)
        wf = WorkflowRun(title="Persistent", description="survives restart")
        s1.save_workflow(wf)

        p = PhaseRun(workflow_id=wf.id, phase_title="Phase1", phase_order=0)
        s1.save_phase(p)

        t = TaskNode(
            phase_id=p.id,
            workflow_id=wf.id,
            title="Task1",
            description="do it",
            assigned_to=AgentRole.DEV,
        )
        storage_id = wf.id
        s1.save_task(t)

        event = create_event(wf.id, EventType.WORKFLOW_CREATED)
        s1.save_event(event)

        lease = ActiveDialogueLease(
            workflow_id=wf.id,
            lane_type="collab",
            participants=[AgentRole.QA],
        )
        s1.save_lease(lease)

        gate = ApprovalGate(workflow_id=wf.id, gate_type="plan_review")
        s1.save_approval(gate)

        art = ArtifactRecord(
            workflow_id=wf.id,
            artifact_type=ArtifactType.PLAN,
            file_path="docs/plan.md",
        )
        s1.save_artifact(art)

        # Close
        s1.close()

        # Reopen
        s2 = SQLiteStorage(db_path)

        assert s2.get_workflow(storage_id).title == "Persistent"
        assert len(s2.get_phases(storage_id)) == 1
        assert len(s2.get_tasks_by_workflow(storage_id)) == 1
        assert len(s2.get_events(storage_id)) == 1
        assert s2.get_active_lease(storage_id) is not None
        assert len(s2.get_approvals(storage_id)) == 1
        assert len(s2.get_artifacts(storage_id)) == 1

        s2.close()
