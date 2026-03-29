"""CHK-040: Comprehensive workflow state-machine transition tests.

Covers all WorkflowStage, TaskStatus, PhaseStatus transitions (valid and invalid),
PMControlPlane workflow/lane/speaking-guard operations, and approval gate flows.
"""

import pytest

from app.core.events import EventLog, EventType
from app.core.models import (
    AgentRole,
    ApprovalStatus,
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
)
from app.core.approval import ApprovalService
from app.core.pm_control import PMControlPlane
from app.core.state_machine import (
    PHASE_TRANSITIONS,
    TASK_TRANSITIONS,
    WORKFLOW_TRANSITIONS,
    can_transition_phase,
    can_transition_task,
    can_transition_workflow,
    transition_phase,
    transition_task,
    transition_workflow,
)
from app.core.storage import SQLiteStorage

WS = WorkflowStage
PS = PhaseStatus
TS = TaskStatus


# ── Fixtures ──────────────────────────────────────────────────────────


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


@pytest.fixture
def approval(storage, event_log):
    return ApprovalService(storage, event_log)


# ── WorkflowStage: exhaustive valid transitions ──────────────────────


class TestWorkflowStageAllValidPaths:
    """Every edge in the transition graph must be allowed."""

    VALID_TRANSITIONS = [
        # Happy path forward
        (WS.SPEC_IN_PROGRESS, WS.SPEC_UNDER_REVIEW),
        (WS.SPEC_UNDER_REVIEW, WS.PLAN_IN_PROGRESS),
        (WS.PLAN_IN_PROGRESS, WS.PLAN_UNDER_REVIEW),
        (WS.PLAN_UNDER_REVIEW, WS.TASKS_GENERATED),
        (WS.TASKS_GENERATED, WS.TASKS_UNDER_REVIEW),
        (WS.TASKS_UNDER_REVIEW, WS.EXECUTION_IN_PROGRESS),
        (WS.EXECUTION_IN_PROGRESS, WS.QUALITY_ASSURANCE),
        (WS.QUALITY_ASSURANCE, WS.FINALIZATION),
        (WS.FINALIZATION, WS.DONE),
        # Reject / bounce-back edges
        (WS.SPEC_UNDER_REVIEW, WS.SPEC_IN_PROGRESS),
        (WS.PLAN_UNDER_REVIEW, WS.PLAN_IN_PROGRESS),
        (WS.TASKS_UNDER_REVIEW, WS.TASKS_GENERATED),
        (WS.QUALITY_ASSURANCE, WS.EXECUTION_IN_PROGRESS),
        (WS.FINALIZATION, WS.EXECUTION_IN_PROGRESS),
        (WS.FINALIZATION, WS.BLOCKED),
    ]

    @pytest.mark.parametrize("current, target", VALID_TRANSITIONS)
    def test_explicit_valid_transition(self, current, target):
        assert can_transition_workflow(current, target)

    @pytest.mark.parametrize("stage", [s for s in WS if s not in (WS.DONE, WS.CANCELLED)])
    def test_every_non_terminal_can_cancel(self, stage):
        assert can_transition_workflow(stage, WS.CANCELLED)

    @pytest.mark.parametrize("stage", [s for s in WS if s not in (WS.DONE, WS.CANCELLED)])
    def test_every_non_terminal_can_block(self, stage):
        assert can_transition_workflow(stage, WS.BLOCKED)


class TestWorkflowStageInvalidPaths:
    """Transitions that must be rejected."""

    INVALID_TRANSITIONS = [
        # Skip stages
        (WS.SPEC_IN_PROGRESS, WS.PLAN_IN_PROGRESS),
        (WS.SPEC_IN_PROGRESS, WS.TASKS_GENERATED),
        (WS.SPEC_IN_PROGRESS, WS.DONE),
        (WS.PLAN_IN_PROGRESS, WS.EXECUTION_IN_PROGRESS),
        # Backwards past allowed
        (WS.EXECUTION_IN_PROGRESS, WS.SPEC_IN_PROGRESS),
        (WS.EXECUTION_IN_PROGRESS, WS.PLAN_IN_PROGRESS),
        (WS.QUALITY_ASSURANCE, WS.PLAN_IN_PROGRESS),
        # From terminal
        (WS.DONE, WS.SPEC_IN_PROGRESS),
        (WS.DONE, WS.CANCELLED),
        (WS.CANCELLED, WS.SPEC_IN_PROGRESS),
        (WS.CANCELLED, WS.DONE),
        # Self-transitions (not in the graph)
        (WS.SPEC_IN_PROGRESS, WS.SPEC_IN_PROGRESS),
        (WS.DONE, WS.DONE),
    ]

    @pytest.mark.parametrize("current, target", INVALID_TRANSITIONS)
    def test_forbidden_transition(self, current, target):
        assert not can_transition_workflow(current, target)

    def test_transition_workflow_raises_on_invalid(self):
        run = WorkflowRun(title="t", description="d")
        with pytest.raises(ValueError, match="Invalid workflow transition"):
            transition_workflow(run, WS.DONE)

    def test_terminal_done_set_empty(self):
        assert WORKFLOW_TRANSITIONS[WS.DONE] == set()

    def test_terminal_cancelled_set_empty(self):
        assert WORKFLOW_TRANSITIONS[WS.CANCELLED] == set()


# ── TaskStatus: all valid + fix loop ─────────────────────────────────


class TestTaskStatusAllPaths:
    VALID = [
        (TS.PENDING, TS.IN_PROGRESS),
        (TS.IN_PROGRESS, TS.READY_FOR_QA),
        (TS.IN_PROGRESS, TS.BLOCKED),
        (TS.READY_FOR_QA, TS.PASSED),
        (TS.READY_FOR_QA, TS.QA_FAILED),
        (TS.QA_FAILED, TS.IN_PROGRESS),
    ]

    INVALID = [
        (TS.PENDING, TS.READY_FOR_QA),
        (TS.PENDING, TS.PASSED),
        (TS.PENDING, TS.QA_FAILED),
        (TS.PASSED, TS.IN_PROGRESS),
        (TS.BLOCKED, TS.IN_PROGRESS),
        (TS.IN_PROGRESS, TS.PASSED),
        (TS.QA_FAILED, TS.PASSED),
        (TS.READY_FOR_QA, TS.IN_PROGRESS),
    ]

    @pytest.mark.parametrize("current, target", VALID)
    def test_valid(self, current, target):
        assert can_transition_task(current, target)

    @pytest.mark.parametrize("current, target", INVALID)
    def test_invalid(self, current, target):
        assert not can_transition_task(current, target)

    def test_terminal_passed(self):
        assert TASK_TRANSITIONS[TS.PASSED] == set()

    def test_terminal_blocked(self):
        assert TASK_TRANSITIONS[TS.BLOCKED] == set()

    def test_fix_loop_full_cycle(self):
        """PENDING → IN_PROGRESS → READY_FOR_QA → QA_FAILED → IN_PROGRESS → READY_FOR_QA → PASSED"""
        task = TaskNode(
            phase_id="p", workflow_id="w", title="t", description="d",
            assigned_to=AgentRole.DEV,
        )
        transition_task(task, TS.IN_PROGRESS)
        transition_task(task, TS.READY_FOR_QA)
        transition_task(task, TS.QA_FAILED)
        # fix loop
        transition_task(task, TS.IN_PROGRESS)
        transition_task(task, TS.READY_FOR_QA)
        transition_task(task, TS.PASSED)
        assert task.status == TS.PASSED

    def test_fix_loop_multiple_bounces(self):
        """Multiple QA_FAILED → IN_PROGRESS cycles."""
        task = TaskNode(
            phase_id="p", workflow_id="w", title="t", description="d",
            assigned_to=AgentRole.DEV,
        )
        transition_task(task, TS.IN_PROGRESS)
        for _ in range(3):
            transition_task(task, TS.READY_FOR_QA)
            transition_task(task, TS.QA_FAILED)
            transition_task(task, TS.IN_PROGRESS)
        # finally pass
        transition_task(task, TS.READY_FOR_QA)
        transition_task(task, TS.PASSED)
        assert task.status == TS.PASSED


# ── PhaseStatus transitions ──────────────────────────────────────────


class TestPhaseStatusAllPaths:
    VALID = [
        (PS.PENDING, PS.ACTIVE),
        (PS.ACTIVE, PS.COMPLETED),
        (PS.ACTIVE, PS.FAILED),
        (PS.FAILED, PS.ACTIVE),
    ]

    INVALID = [
        (PS.COMPLETED, PS.ACTIVE),
        (PS.COMPLETED, PS.PENDING),
        (PS.PENDING, PS.COMPLETED),
        (PS.PENDING, PS.FAILED),
        (PS.COMPLETED, PS.FAILED),
        (PS.ACTIVE, PS.PENDING),
    ]

    @pytest.mark.parametrize("current, target", VALID)
    def test_valid(self, current, target):
        assert can_transition_phase(current, target)

    @pytest.mark.parametrize("current, target", INVALID)
    def test_invalid(self, current, target):
        assert not can_transition_phase(current, target)

    def test_terminal_completed(self):
        assert PHASE_TRANSITIONS[PS.COMPLETED] == set()

    def test_retry_from_failed(self):
        phase = PhaseRun(workflow_id="w", phase_title="p", phase_order=0)
        transition_phase(phase, PS.ACTIVE)
        transition_phase(phase, PS.FAILED)
        transition_phase(phase, PS.ACTIVE)
        assert phase.status == PS.ACTIVE


# ── PMControlPlane: workflow + stage advancement ─────────────────────


class TestPMControlPlaneWorkflow:
    def test_create_workflow_initial_stage(self, pm):
        wf = pm.create_workflow("Test", "desc")
        assert wf.stage == WS.SPEC_IN_PROGRESS

    def test_advance_stage_valid(self, pm, event_log):
        wf = pm.create_workflow("W", "d")
        wf = pm.advance_stage(wf.id, WS.SPEC_UNDER_REVIEW)
        assert wf.stage == WS.SPEC_UNDER_REVIEW
        stage_events = event_log.get_events_by_type(wf.id, EventType.STAGE_CHANGED)
        assert len(stage_events) == 1
        assert stage_events[0].payload["from"] == "spec_in_progress"
        assert stage_events[0].payload["to"] == "spec_under_review"

    def test_advance_stage_invalid_raises(self, pm):
        wf = pm.create_workflow("W", "d")
        with pytest.raises(ValueError):
            pm.advance_stage(wf.id, WS.DONE)

    def test_advance_stage_captures_checkpoint(self, pm, storage):
        wf = pm.create_workflow("W", "d")
        pm.advance_stage(wf.id, WS.SPEC_UNDER_REVIEW)
        cp = storage.get_latest_checkpoint(wf.id)
        assert cp is not None
        assert cp["stage"] == "spec_under_review"

    def test_advance_nonexistent_workflow(self, pm):
        with pytest.raises(ValueError, match="not found"):
            pm.advance_stage("nonexistent", WS.SPEC_UNDER_REVIEW)

    def test_full_happy_path_stage_sequence(self, pm):
        """Walk through the entire happy-path stage sequence."""
        wf = pm.create_workflow("W", "d")
        stages = [
            WS.SPEC_UNDER_REVIEW, WS.PLAN_IN_PROGRESS, WS.PLAN_UNDER_REVIEW,
            WS.TASKS_GENERATED, WS.TASKS_UNDER_REVIEW, WS.EXECUTION_IN_PROGRESS,
            WS.QUALITY_ASSURANCE, WS.FINALIZATION, WS.DONE,
        ]
        for stage in stages:
            wf = pm.advance_stage(wf.id, stage)
        assert wf.stage == WS.DONE


# ── PMControlPlane: lane open/close + speaking guards ────────────────


class TestPMControlPlaneLanes:
    def test_open_close_lane(self, pm, event_log):
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "spec_review", [AgentRole.PRODUCT, AgentRole.ARCHITECT])
        assert lease.closed_at is None
        assert len(event_log.get_events_by_type(wf.id, EventType.LEASE_OPENED)) == 1

        closed = pm.close_lane(wf.id)
        assert closed.closed_at is not None
        assert len(event_log.get_events_by_type(wf.id, EventType.LEASE_CLOSED)) == 1

    def test_double_open_raises(self, pm):
        wf = pm.create_workflow("W", "d")
        pm.open_lane(wf.id, "lane1", [AgentRole.DEV])
        with pytest.raises(ValueError, match="already has an active lease"):
            pm.open_lane(wf.id, "lane2", [AgentRole.QA])

    def test_pm_always_speaks(self, pm):
        wf = pm.create_workflow("W", "d")
        assert pm.can_speak(wf.id, AgentRole.PM) is True
        # Even with no lane open
        assert pm.can_speak(wf.id, AgentRole.PM) is True

    def test_non_participant_blocked(self, pm):
        wf = pm.create_workflow("W", "d")
        pm.open_lane(wf.id, "lane", [AgentRole.DEV])
        assert pm.can_speak(wf.id, AgentRole.ARCHITECT) is False
        with pytest.raises(PermissionError, match="not permitted"):
            pm.assert_can_speak(wf.id, AgentRole.ARCHITECT)

    def test_participant_allowed(self, pm):
        wf = pm.create_workflow("W", "d")
        pm.open_lane(wf.id, "lane", [AgentRole.DEV, AgentRole.QA])
        assert pm.can_speak(wf.id, AgentRole.DEV) is True
        assert pm.can_speak(wf.id, AgentRole.QA) is True
        pm.assert_can_speak(wf.id, AgentRole.DEV)  # no raise

    def test_no_lane_blocks_non_pm(self, pm):
        wf = pm.create_workflow("W", "d")
        assert pm.can_speak(wf.id, AgentRole.DEV) is False


# ── PMControlPlane: phase gating via stage enforcement ───────────────


class TestPhaseGating:
    def test_cannot_skip_to_execution_without_tasks(self, pm):
        """Must go through TASKS_GENERATED before EXECUTION_IN_PROGRESS."""
        wf = pm.create_workflow("W", "d")
        with pytest.raises(ValueError):
            pm.advance_stage(wf.id, WS.EXECUTION_IN_PROGRESS)

    def test_cannot_jump_to_finalization(self, pm):
        wf = pm.create_workflow("W", "d")
        with pytest.raises(ValueError):
            pm.advance_stage(wf.id, WS.FINALIZATION)


# ── PMControlPlane: task gating ──────────────────────────────────────


class TestTaskGating:
    def _make_task(self, pm, storage):
        wf = pm.create_workflow("W", "d")
        phase = PhaseRun(workflow_id=wf.id, phase_title="P", phase_order=0)
        storage.save_phase(phase)
        task = TaskNode(
            phase_id=phase.id, workflow_id=wf.id,
            title="T", description="d", assigned_to=AgentRole.DEV,
        )
        storage.save_task(task)
        return wf, task

    def test_task_status_update_valid(self, pm, storage, event_log):
        wf, task = self._make_task(pm, storage)
        updated = pm.update_task_status(task.id, TS.IN_PROGRESS)
        assert updated.status == TS.IN_PROGRESS
        events = event_log.get_events_by_type(wf.id, EventType.TASK_STATUS_CHANGED)
        assert len(events) == 1

    def test_task_status_update_invalid(self, pm, storage):
        _, task = self._make_task(pm, storage)
        with pytest.raises(ValueError):
            pm.update_task_status(task.id, TS.PASSED)

    def test_task_not_found(self, pm):
        with pytest.raises(ValueError, match="not found"):
            pm.update_task_status("nonexistent", TS.IN_PROGRESS)


# ── Approval gates ───────────────────────────────────────────────────


class TestApprovalGates:
    def test_request_approval(self, pm, approval, event_log):
        wf = pm.create_workflow("W", "d")
        gate = approval.request_approval(wf.id, "spec_review")
        assert gate.status == ApprovalStatus.PENDING
        assert gate.gate_type == "spec_review"
        events = event_log.get_events_by_type(wf.id, EventType.APPROVAL_REQUESTED)
        assert len(events) == 1

    def test_approve_gate(self, pm, approval, event_log):
        wf = pm.create_workflow("W", "d")
        gate = approval.request_approval(wf.id, "plan_review")
        resolved = approval.resolve_approval(
            gate.id, approved=True, reviewer="architect", comment="LGTM"
        )
        assert resolved.status == ApprovalStatus.APPROVED
        assert resolved.reviewer == "architect"
        assert resolved.comment == "LGTM"
        events = event_log.get_events_by_type(wf.id, EventType.APPROVAL_RESOLVED)
        assert len(events) == 1
        assert events[0].payload["approved"] is True

    def test_reject_gate(self, pm, approval, event_log):
        wf = pm.create_workflow("W", "d")
        gate = approval.request_approval(wf.id, "task_review")
        resolved = approval.resolve_approval(
            gate.id, approved=False, reviewer="dev", comment="Needs work"
        )
        assert resolved.status == ApprovalStatus.REJECTED
        events = event_log.get_events_by_type(wf.id, EventType.APPROVAL_RESOLVED)
        assert events[0].payload["approved"] is False

    def test_get_pending_approval(self, pm, approval):
        wf = pm.create_workflow("W", "d")
        assert approval.get_pending_approval(wf.id) is None
        gate = approval.request_approval(wf.id, "spec_review")
        pending = approval.get_pending_approval(wf.id)
        assert pending is not None
        assert pending.id == gate.id

    def test_pending_cleared_after_resolve(self, pm, approval):
        wf = pm.create_workflow("W", "d")
        gate = approval.request_approval(wf.id, "spec_review")
        approval.resolve_approval(gate.id, approved=True)
        assert approval.get_pending_approval(wf.id) is None

    def test_resolve_nonexistent_raises(self, approval):
        with pytest.raises(ValueError, match="not found"):
            approval.resolve_approval("nonexistent", approved=True)
