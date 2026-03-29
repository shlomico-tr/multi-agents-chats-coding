"""Tests for checkpoint snapshots (CHK-005) and restore/resume (CHK-006)."""

import pytest

from app.core.events import EventType, create_event
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    PhaseRun,
    TaskNode,
    WorkflowRun,
    WorkflowStage,
)
from app.core.storage import SQLiteStorage
from app.core.checkpoint import CheckpointManager


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def storage(db_path):
    s = SQLiteStorage(db_path)
    yield s
    s.close()


@pytest.fixture
def manager(storage):
    return CheckpointManager(storage)


def _seed_workflow(storage, stage=WorkflowStage.EXECUTION_IN_PROGRESS):
    wf = WorkflowRun(title="Test WF", description="desc", stage=stage)
    storage.save_workflow(wf)

    p = PhaseRun(workflow_id=wf.id, phase_title="Dev", phase_order=0)
    storage.save_phase(p)

    t = TaskNode(
        phase_id=p.id,
        workflow_id=wf.id,
        title="Task1",
        description="do it",
        assigned_to=AgentRole.DEV,
    )
    storage.save_task(t)

    event = create_event(wf.id, EventType.STAGE_CHANGED, agent=AgentRole.PM)
    storage.save_event(event)

    lease = ActiveDialogueLease(
        workflow_id=wf.id,
        lane_type="collab",
        participants=[AgentRole.DEV, AgentRole.QA],
    )
    storage.save_lease(lease)

    return wf


class TestStorageCheckpoints:
    def test_save_and_get_checkpoints(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)

        storage.save_checkpoint(wf.id, WorkflowStage.SPEC_IN_PROGRESS, {"key": "v1"})
        storage.save_checkpoint(wf.id, WorkflowStage.PLAN_IN_PROGRESS, {"key": "v2"})

        cps = storage.get_checkpoints(wf.id)
        assert len(cps) == 2
        assert cps[0]["snapshot"]["key"] == "v1"
        assert cps[1]["snapshot"]["key"] == "v2"

    def test_get_latest_checkpoint(self, storage):
        wf = WorkflowRun(title="W", description="d")
        storage.save_workflow(wf)

        storage.save_checkpoint(wf.id, WorkflowStage.SPEC_IN_PROGRESS, {"v": 1})
        storage.save_checkpoint(wf.id, WorkflowStage.PLAN_IN_PROGRESS, {"v": 2})

        latest = storage.get_latest_checkpoint(wf.id)
        assert latest is not None
        assert latest["snapshot"]["v"] == 2
        assert latest["stage"] == "plan_in_progress"

    def test_get_latest_checkpoint_missing(self, storage):
        assert storage.get_latest_checkpoint("nonexistent") is None

    def test_get_active_workflows(self, storage):
        active = WorkflowRun(title="Active", description="d", stage=WorkflowStage.EXECUTION_IN_PROGRESS)
        done = WorkflowRun(title="Done", description="d", stage=WorkflowStage.DONE)
        cancelled = WorkflowRun(title="Cancelled", description="d", stage=WorkflowStage.CANCELLED)
        blocked = WorkflowRun(title="Blocked", description="d", stage=WorkflowStage.BLOCKED)
        planning = WorkflowRun(title="Planning", description="d", stage=WorkflowStage.PLAN_IN_PROGRESS)

        for wf in [active, done, cancelled, blocked, planning]:
            storage.save_workflow(wf)

        result = storage.get_active_workflows()
        ids = {w.id for w in result}
        assert active.id in ids
        assert planning.id in ids
        assert done.id not in ids
        assert cancelled.id not in ids
        assert blocked.id not in ids


class TestCheckpointManagerCapture:
    def test_capture_creates_snapshot(self, storage, manager):
        wf = _seed_workflow(storage)

        snapshot = manager.capture(wf.id)

        assert snapshot["workflow"]["id"] == wf.id
        assert snapshot["workflow"]["stage"] == "execution_in_progress"
        assert len(snapshot["phases"]) == 1
        assert len(snapshot["tasks"]) == 1
        assert snapshot["lease"] is not None
        assert snapshot["lease"]["lane_type"] == "collab"
        assert snapshot["latest_event_timestamp"] is not None

    def test_capture_persists_checkpoint(self, storage, manager):
        wf = _seed_workflow(storage)
        manager.capture(wf.id)

        cps = storage.get_checkpoints(wf.id)
        assert len(cps) == 1
        assert cps[0]["stage"] == "execution_in_progress"

    def test_capture_without_lease(self, storage, manager):
        wf = WorkflowRun(title="No Lease", description="d")
        storage.save_workflow(wf)
        snapshot = manager.capture(wf.id)
        assert snapshot["lease"] is None

    def test_capture_missing_workflow_raises(self, manager):
        with pytest.raises(ValueError, match="not found"):
            manager.capture("nonexistent")


class TestCheckpointManagerRestore:
    def test_restore_returns_latest_snapshot(self, storage, manager):
        wf = _seed_workflow(storage)
        manager.capture(wf.id)

        restored = manager.restore(wf.id)
        assert restored is not None
        assert restored["workflow"]["id"] == wf.id

    def test_restore_missing_returns_none(self, manager):
        assert manager.restore("nonexistent") is None


class TestResumeActiveWorkflows:
    def test_resume_returns_active_only(self, storage, manager):
        wf_active = WorkflowRun(title="Active", description="d", stage=WorkflowStage.EXECUTION_IN_PROGRESS)
        wf_done = WorkflowRun(title="Done", description="d", stage=WorkflowStage.DONE)
        storage.save_workflow(wf_active)
        storage.save_workflow(wf_done)

        active = manager.resume_active_workflows()
        assert len(active) == 1
        assert active[0].id == wf_active.id

    def test_resume_empty_when_all_terminal(self, storage, manager):
        storage.save_workflow(WorkflowRun(title="Done", description="d", stage=WorkflowStage.DONE))
        storage.save_workflow(WorkflowRun(title="Cancelled", description="d", stage=WorkflowStage.CANCELLED))
        assert len(manager.resume_active_workflows()) == 0


class TestCheckpointSurvivesRestart:
    def test_checkpoint_persists_across_restart(self, db_path):
        s1 = SQLiteStorage(db_path)
        mgr1 = CheckpointManager(s1)

        wf = _seed_workflow(s1)
        mgr1.capture(wf.id)
        s1.close()

        s2 = SQLiteStorage(db_path)
        mgr2 = CheckpointManager(s2)

        restored = mgr2.restore(wf.id)
        assert restored is not None
        assert restored["workflow"]["id"] == wf.id

        active = mgr2.resume_active_workflows()
        assert any(w.id == wf.id for w in active)

        s2.close()
