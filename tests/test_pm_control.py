"""Tests for CHK-007 through CHK-010: PM control-plane, leases, speaking guards, handoff."""

import pytest

from app.core.events import EventLog, EventType
from app.core.models import AgentRole, TaskNode, TaskStatus, WorkflowStage
from app.core.pm_control import PMControlPlane
from app.core.storage import SQLiteStorage


@pytest.fixture
def storage(tmp_path):
    s = SQLiteStorage(str(tmp_path / "test.db"))
    yield s
    s.close()


@pytest.fixture
def event_log():
    return EventLog()


@pytest.fixture
def pm(storage, event_log):
    return PMControlPlane(storage, event_log)


# ---- CHK-007: Workflow lifecycle ----


class TestWorkflowLifecycle:
    def test_create_workflow(self, pm, event_log):
        run = pm.create_workflow("Feature X", "Build feature X")
        assert run.stage == WorkflowStage.SPEC_IN_PROGRESS
        assert run.title == "Feature X"
        events = event_log.get_events_by_type(run.id, EventType.WORKFLOW_CREATED)
        assert len(events) == 1
        assert events[0].payload["title"] == "Feature X"

    def test_advance_stage(self, pm, event_log):
        run = pm.create_workflow("W", "desc")
        run = pm.advance_stage(run.id, WorkflowStage.SPEC_UNDER_REVIEW)
        assert run.stage == WorkflowStage.SPEC_UNDER_REVIEW
        events = event_log.get_events_by_type(run.id, EventType.STAGE_CHANGED)
        assert len(events) == 1

    def test_advance_stage_invalid_transition(self, pm):
        run = pm.create_workflow("W", "desc")
        with pytest.raises(ValueError):
            pm.advance_stage(run.id, WorkflowStage.DONE)

    def test_advance_stage_captures_checkpoint(self, pm, storage):
        run = pm.create_workflow("W", "desc")
        pm.advance_stage(run.id, WorkflowStage.SPEC_UNDER_REVIEW)
        cp = storage.get_latest_checkpoint(run.id)
        assert cp is not None

    def test_advance_nonexistent_workflow(self, pm):
        with pytest.raises(ValueError, match="not found"):
            pm.advance_stage("nonexistent", WorkflowStage.SPEC_UNDER_REVIEW)


# ---- CHK-008: Lease management ----


class TestLeaseManagement:
    def test_open_and_close_lane(self, pm, event_log):
        run = pm.create_workflow("W", "desc")
        lease = pm.open_lane(run.id, "spec_discussion", [AgentRole.PRODUCT, AgentRole.ARCHITECT])
        assert lease.workflow_id == run.id
        assert lease.closed_at is None
        assert AgentRole.PRODUCT in lease.participants

        opened = event_log.get_events_by_type(run.id, EventType.LEASE_OPENED)
        assert len(opened) == 1

        closed_lease = pm.close_lane(run.id)
        assert closed_lease.closed_at is not None
        closed_events = event_log.get_events_by_type(run.id, EventType.LEASE_CLOSED)
        assert len(closed_events) == 1

    def test_only_one_active_lease(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane1", [AgentRole.DEV])
        with pytest.raises(ValueError, match="already has an active lease"):
            pm.open_lane(run.id, "lane2", [AgentRole.QA])

    def test_update_lease_round(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane", [AgentRole.DEV])
        lease = pm.update_lease_round(run.id)
        assert lease.round_count == 1
        lease = pm.update_lease_round(run.id)
        assert lease.round_count == 2

    def test_get_active_lane_none(self, pm):
        run = pm.create_workflow("W", "desc")
        assert pm.get_active_lane(run.id) is None

    def test_close_lane_no_active(self, pm):
        run = pm.create_workflow("W", "desc")
        with pytest.raises(ValueError, match="No active lease"):
            pm.close_lane(run.id)


# ---- CHK-009: Speaking guards ----


class TestSpeakingGuards:
    def test_pm_can_always_speak(self, pm):
        run = pm.create_workflow("W", "desc")
        assert pm.can_speak(run.id, AgentRole.PM) is True

    def test_participant_can_speak(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane", [AgentRole.DEV, AgentRole.QA])
        assert pm.can_speak(run.id, AgentRole.DEV) is True
        assert pm.can_speak(run.id, AgentRole.QA) is True

    def test_non_participant_cannot_speak(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane", [AgentRole.DEV])
        assert pm.can_speak(run.id, AgentRole.ARCHITECT) is False

    def test_no_lease_means_no_speak(self, pm):
        run = pm.create_workflow("W", "desc")
        assert pm.can_speak(run.id, AgentRole.DEV) is False

    def test_assert_can_speak_raises(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane", [AgentRole.DEV])
        with pytest.raises(PermissionError, match="not permitted"):
            pm.assert_can_speak(run.id, AgentRole.ARCHITECT)

    def test_assert_can_speak_passes(self, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane", [AgentRole.DEV])
        pm.assert_can_speak(run.id, AgentRole.DEV)  # should not raise
        pm.assert_can_speak(run.id, AgentRole.PM)  # PM always passes


# ---- CHK-007: Task management ----


class TestTaskManagement:
    def test_assign_task(self, pm, storage):
        run = pm.create_workflow("W", "desc")
        from app.core.models import PhaseRun

        phase = PhaseRun(workflow_id=run.id, phase_title="Phase 1", phase_order=1)
        storage.save_phase(phase)
        task = TaskNode(
            phase_id=phase.id,
            workflow_id=run.id,
            title="Task 1",
            description="Do stuff",
            assigned_to=AgentRole.DEV,
        )
        storage.save_task(task)

        updated = pm.assign_task(task.id, AgentRole.QA)
        assert updated.assigned_to == AgentRole.QA

    def test_update_task_status(self, pm, storage, event_log):
        run = pm.create_workflow("W", "desc")
        from app.core.models import PhaseRun

        phase = PhaseRun(workflow_id=run.id, phase_title="Phase 1", phase_order=1)
        storage.save_phase(phase)
        task = TaskNode(
            phase_id=phase.id,
            workflow_id=run.id,
            title="Task 1",
            description="Do stuff",
            assigned_to=AgentRole.DEV,
        )
        storage.save_task(task)

        updated = pm.update_task_status(task.id, TaskStatus.IN_PROGRESS)
        assert updated.status == TaskStatus.IN_PROGRESS
        events = event_log.get_events_by_type(run.id, EventType.TASK_STATUS_CHANGED)
        assert len(events) == 1

    def test_update_task_invalid_transition(self, pm, storage):
        run = pm.create_workflow("W", "desc")
        from app.core.models import PhaseRun

        phase = PhaseRun(workflow_id=run.id, phase_title="Phase 1", phase_order=1)
        storage.save_phase(phase)
        task = TaskNode(
            phase_id=phase.id,
            workflow_id=run.id,
            title="Task 1",
            description="Do stuff",
            assigned_to=AgentRole.DEV,
        )
        storage.save_task(task)

        with pytest.raises(ValueError):
            pm.update_task_status(task.id, TaskStatus.PASSED)

    def test_assign_nonexistent_task(self, pm):
        with pytest.raises(ValueError, match="not found"):
            pm.assign_task("nonexistent", AgentRole.DEV)


# ---- CHK-010: Handoff ----


class TestHandoff:
    def test_handoff_closes_and_opens(self, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "spec", [AgentRole.PRODUCT])
        new_lease = pm.handoff_lane(run.id, "plan", [AgentRole.ARCHITECT, AgentRole.PM])

        assert new_lease.lane_type == "plan"
        assert AgentRole.ARCHITECT in new_lease.participants

        # Old lease should be closed
        closed = event_log.get_events_by_type(run.id, EventType.LEASE_CLOSED)
        assert len(closed) == 1

        # New lease opened
        opened = event_log.get_events_by_type(run.id, EventType.LEASE_OPENED)
        assert len(opened) == 2  # original open + handoff open

    def test_handoff_creates_visible_trail(self, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "lane1", [AgentRole.DEV])
        pm.handoff_lane(run.id, "lane2", [AgentRole.QA])

        all_events = event_log.get_events(run.id)
        types = [e.event_type for e in all_events]
        assert EventType.LEASE_OPENED in types
        assert EventType.LEASE_CLOSED in types

    def test_handoff_no_active_lease_raises(self, pm):
        run = pm.create_workflow("W", "desc")
        with pytest.raises(ValueError, match="No active lease"):
            pm.handoff_lane(run.id, "lane", [AgentRole.DEV])
