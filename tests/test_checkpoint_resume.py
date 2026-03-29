"""CHK-041: Checkpoint save/load/resume tests.

Covers snapshot capture, persistence across restarts, multi-stage checkpoint
history, and resume_active_workflows correctness.
"""

import pytest

from app.core.checkpoint import CheckpointManager
from app.core.events import EventType, create_event
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
)
from app.core.storage import SQLiteStorage

WS = WorkflowStage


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
def mgr(storage):
    return CheckpointManager(storage)


# ── Helpers ───────────────────────────────────────────────────────────


def _seed_workflow(storage, title="WF", stage=WS.SPEC_IN_PROGRESS):
    wf = WorkflowRun(title=title, description="desc", stage=stage)
    storage.save_workflow(wf)
    return wf


def _seed_full_workflow(storage, stage=WS.EXECUTION_IN_PROGRESS):
    """Create a workflow with phases, tasks, events, and a lease."""
    wf = WorkflowRun(title="Full WF", description="desc", stage=stage)
    storage.save_workflow(wf)

    p1 = PhaseRun(workflow_id=wf.id, phase_title="Phase 1", phase_order=0, status=PhaseStatus.ACTIVE)
    p2 = PhaseRun(workflow_id=wf.id, phase_title="Phase 2", phase_order=1)
    storage.save_phase(p1)
    storage.save_phase(p2)

    t1 = TaskNode(
        phase_id=p1.id, workflow_id=wf.id, title="Task 1",
        description="do it", assigned_to=AgentRole.DEV, status=TaskStatus.IN_PROGRESS,
    )
    t2 = TaskNode(
        phase_id=p1.id, workflow_id=wf.id, title="Task 2",
        description="also do it", assigned_to=AgentRole.DEV,
    )
    storage.save_task(t1)
    storage.save_task(t2)

    event = create_event(wf.id, EventType.STAGE_CHANGED, AgentRole.PM, {"to": stage.value})
    storage.save_event(event)

    lease = ActiveDialogueLease(
        workflow_id=wf.id, lane_type="dev_implement",
        participants=[AgentRole.DEV, AgentRole.QA],
    )
    storage.save_lease(lease)

    return wf, [p1, p2], [t1, t2], lease


# ── Basic save/load ──────────────────────────────────────────────────


class TestCheckpointSaveLoad:
    def test_save_and_load_checkpoint(self, storage, mgr):
        wf = _seed_workflow(storage)
        snapshot = mgr.capture(wf.id)
        assert snapshot["workflow"]["id"] == wf.id
        assert snapshot["workflow"]["stage"] == "spec_in_progress"

        restored = mgr.restore(wf.id)
        assert restored is not None
        assert restored["workflow"]["id"] == wf.id

    def test_snapshot_contains_correct_data(self, storage, mgr):
        wf, phases, tasks, lease = _seed_full_workflow(storage)
        snapshot = mgr.capture(wf.id)

        assert snapshot["workflow"]["title"] == "Full WF"
        assert snapshot["workflow"]["stage"] == "execution_in_progress"
        assert len(snapshot["phases"]) == 2
        assert len(snapshot["tasks"]) == 2
        assert snapshot["lease"] is not None
        assert snapshot["lease"]["lane_type"] == "dev_implement"
        assert "dev" in snapshot["lease"]["participants"]
        assert "qa" in snapshot["lease"]["participants"]
        assert snapshot["latest_event_timestamp"] is not None

    def test_snapshot_without_lease(self, storage, mgr):
        wf = _seed_workflow(storage)
        snapshot = mgr.capture(wf.id)
        assert snapshot["lease"] is None

    def test_restore_missing_returns_none(self, mgr):
        assert mgr.restore("nonexistent") is None

    def test_capture_missing_workflow_raises(self, mgr):
        with pytest.raises(ValueError, match="not found"):
            mgr.capture("nonexistent")


# ── Multi-stage checkpoint history ───────────────────────────────────


class TestMultiStageCheckpoints:
    def test_checkpoints_at_each_stage(self, storage, mgr):
        """Advance through several stages, checkpoint at each, verify history."""
        from app.core.state_machine import transition_workflow

        wf = _seed_workflow(storage, stage=WS.SPEC_IN_PROGRESS)

        # Capture at initial stage
        mgr.capture(wf.id)

        # Advance and capture
        transition_workflow(wf, WS.SPEC_UNDER_REVIEW)
        storage.save_workflow(wf)
        mgr.capture(wf.id)

        transition_workflow(wf, WS.PLAN_IN_PROGRESS)
        storage.save_workflow(wf)
        mgr.capture(wf.id)

        cps = storage.get_checkpoints(wf.id)
        assert len(cps) == 3
        assert cps[0]["stage"] == "spec_in_progress"
        assert cps[1]["stage"] == "spec_under_review"
        assert cps[2]["stage"] == "plan_in_progress"

    def test_latest_checkpoint_is_most_recent(self, storage, mgr):
        from app.core.state_machine import transition_workflow

        wf = _seed_workflow(storage)
        mgr.capture(wf.id)

        transition_workflow(wf, WS.SPEC_UNDER_REVIEW)
        storage.save_workflow(wf)
        mgr.capture(wf.id)

        latest = storage.get_latest_checkpoint(wf.id)
        assert latest["stage"] == "spec_under_review"


# ── Restart survival ─────────────────────────────────────────────────


class TestCheckpointSurvivesRestart:
    def test_close_reopen_restores_checkpoint(self, db_path):
        """Save checkpoint → close storage → reopen → verify restore works."""
        s1 = SQLiteStorage(db_path)
        mgr1 = CheckpointManager(s1)
        wf, _, _, _ = _seed_full_workflow(s1)
        mgr1.capture(wf.id)
        wf_id = wf.id
        s1.close()

        s2 = SQLiteStorage(db_path)
        mgr2 = CheckpointManager(s2)
        restored = mgr2.restore(wf_id)
        assert restored is not None
        assert restored["workflow"]["id"] == wf_id
        assert restored["workflow"]["stage"] == "execution_in_progress"
        assert len(restored["phases"]) == 2
        assert len(restored["tasks"]) == 2
        s2.close()

    def test_multiple_workflows_survive_restart(self, db_path):
        s1 = SQLiteStorage(db_path)
        mgr1 = CheckpointManager(s1)

        wf1 = _seed_workflow(s1, title="WF1", stage=WS.SPEC_IN_PROGRESS)
        wf2 = _seed_workflow(s1, title="WF2", stage=WS.PLAN_IN_PROGRESS)
        mgr1.capture(wf1.id)
        mgr1.capture(wf2.id)
        ids = (wf1.id, wf2.id)
        s1.close()

        s2 = SQLiteStorage(db_path)
        mgr2 = CheckpointManager(s2)
        r1 = mgr2.restore(ids[0])
        r2 = mgr2.restore(ids[1])
        assert r1["workflow"]["title"] == "WF1"
        assert r2["workflow"]["title"] == "WF2"
        s2.close()


# ── resume_active_workflows ──────────────────────────────────────────


class TestResumeActiveWorkflows:
    def test_finds_active_workflows(self, storage, mgr):
        _seed_workflow(storage, title="Active1", stage=WS.SPEC_IN_PROGRESS)
        _seed_workflow(storage, title="Active2", stage=WS.EXECUTION_IN_PROGRESS)
        _seed_workflow(storage, title="Done", stage=WS.DONE)
        _seed_workflow(storage, title="Cancelled", stage=WS.CANCELLED)
        _seed_workflow(storage, title="Blocked", stage=WS.BLOCKED)

        active = mgr.resume_active_workflows()
        titles = {w.title for w in active}
        assert "Active1" in titles
        assert "Active2" in titles
        assert "Done" not in titles
        assert "Cancelled" not in titles
        assert "Blocked" not in titles

    def test_empty_when_all_terminal(self, storage, mgr):
        _seed_workflow(storage, title="D", stage=WS.DONE)
        _seed_workflow(storage, title="C", stage=WS.CANCELLED)
        assert len(mgr.resume_active_workflows()) == 0

    def test_resume_after_restart(self, db_path):
        s1 = SQLiteStorage(db_path)
        mgr1 = CheckpointManager(s1)
        wf_active = _seed_workflow(s1, title="Active", stage=WS.EXECUTION_IN_PROGRESS)
        _seed_workflow(s1, title="Done", stage=WS.DONE)
        s1.close()

        s2 = SQLiteStorage(db_path)
        mgr2 = CheckpointManager(s2)
        active = mgr2.resume_active_workflows()
        assert len(active) == 1
        assert active[0].id == wf_active.id
        s2.close()
