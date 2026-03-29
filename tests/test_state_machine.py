"""Tests for state machine transition guards."""

import pytest

from app.core.models import (
    AgentRole,
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
)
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

WS = WorkflowStage
PS = PhaseStatus
TS = TaskStatus


# ── Workflow transition table tests ──────────────────────────────────


class TestWorkflowTransitions:
    """Verify the workflow transition map and guard functions."""

    @pytest.mark.parametrize(
        "current, target",
        [
            (WS.SPEC_IN_PROGRESS, WS.SPEC_UNDER_REVIEW),
            # reject
            (WS.SPEC_UNDER_REVIEW, WS.SPEC_IN_PROGRESS),
            # approve
            (WS.SPEC_UNDER_REVIEW, WS.PLAN_IN_PROGRESS),
            (WS.PLAN_IN_PROGRESS, WS.PLAN_UNDER_REVIEW),
            (WS.PLAN_UNDER_REVIEW, WS.PLAN_IN_PROGRESS),
            (WS.PLAN_UNDER_REVIEW, WS.TASKS_GENERATED),
            (WS.TASKS_GENERATED, WS.TASKS_UNDER_REVIEW),
            (WS.TASKS_UNDER_REVIEW, WS.TASKS_GENERATED),
            (WS.TASKS_UNDER_REVIEW, WS.EXECUTION_IN_PROGRESS),
            (WS.EXECUTION_IN_PROGRESS, WS.QUALITY_ASSURANCE),
            (WS.QUALITY_ASSURANCE, WS.EXECUTION_IN_PROGRESS),
            (WS.QUALITY_ASSURANCE, WS.FINALIZATION),
            (WS.FINALIZATION, WS.DONE),
            (WS.FINALIZATION, WS.BLOCKED),
        ],
    )
    def test_allowed_explicit_transitions(self, current, target):
        assert can_transition_workflow(current, target)

    @pytest.mark.parametrize(
        "source",
        [
            WS.SPEC_IN_PROGRESS,
            WS.SPEC_UNDER_REVIEW,
            WS.PLAN_IN_PROGRESS,
            WS.EXECUTION_IN_PROGRESS,
            WS.QUALITY_ASSURANCE,
        ],
    )
    def test_any_stage_can_be_cancelled(self, source):
        assert can_transition_workflow(source, WS.CANCELLED)

    @pytest.mark.parametrize(
        "source",
        [
            WS.SPEC_IN_PROGRESS,
            WS.PLAN_IN_PROGRESS,
            WS.EXECUTION_IN_PROGRESS,
        ],
    )
    def test_any_stage_can_be_blocked(self, source):
        assert can_transition_workflow(source, WS.BLOCKED)

    def test_terminal_done_has_no_transitions(self):
        assert WORKFLOW_TRANSITIONS[WS.DONE] == set()

    def test_terminal_cancelled_has_no_transitions(self):
        assert WORKFLOW_TRANSITIONS[WS.CANCELLED] == set()

    @pytest.mark.parametrize(
        "current, target",
        [
            # Skip stages
            (WS.SPEC_IN_PROGRESS, WS.PLAN_IN_PROGRESS),
            (WS.SPEC_IN_PROGRESS, WS.DONE),
            # Backwards past allowed reject
            (WS.EXECUTION_IN_PROGRESS, WS.SPEC_IN_PROGRESS),
            # From terminal
            (WS.DONE, WS.SPEC_IN_PROGRESS),
            (WS.CANCELLED, WS.SPEC_IN_PROGRESS),
        ],
    )
    def test_forbidden_workflow_transitions(self, current, target):
        assert not can_transition_workflow(current, target)

    def test_transition_workflow_updates_stage(self):
        run = WorkflowRun(title="t", description="d")
        assert run.stage == WS.SPEC_IN_PROGRESS
        result = transition_workflow(run, WS.SPEC_UNDER_REVIEW)
        assert result is run
        assert run.stage == WS.SPEC_UNDER_REVIEW

    def test_transition_workflow_raises_on_invalid(self):
        run = WorkflowRun(title="t", description="d")
        with pytest.raises(ValueError, match="Invalid workflow transition"):
            transition_workflow(run, WS.DONE)


# ── Phase transition tests ───────────────────────────────────────────


class TestPhaseTransitions:
    @pytest.mark.parametrize(
        "current, target",
        [
            (PS.PENDING, PS.ACTIVE),
            (PS.ACTIVE, PS.COMPLETED),
            (PS.ACTIVE, PS.FAILED),
            (PS.FAILED, PS.ACTIVE),
        ],
    )
    def test_allowed_phase_transitions(self, current, target):
        assert can_transition_phase(current, target)

    @pytest.mark.parametrize(
        "current, target",
        [
            (PS.COMPLETED, PS.ACTIVE),
            (PS.COMPLETED, PS.PENDING),
            (PS.PENDING, PS.COMPLETED),
            (PS.PENDING, PS.FAILED),
        ],
    )
    def test_forbidden_phase_transitions(self, current, target):
        assert not can_transition_phase(current, target)

    def test_transition_phase_updates_status(self):
        phase = PhaseRun(workflow_id="w1", phase_title="p", phase_order=0)
        result = transition_phase(phase, PS.ACTIVE)
        assert result is phase
        assert phase.status == PS.ACTIVE

    def test_transition_phase_raises_on_invalid(self):
        phase = PhaseRun(workflow_id="w1", phase_title="p", phase_order=0)
        with pytest.raises(ValueError, match="Invalid phase transition"):
            transition_phase(phase, PS.COMPLETED)


# ── Task transition tests ────────────────────────────────────────────


class TestTaskTransitions:
    @pytest.mark.parametrize(
        "current, target",
        [
            (TS.PENDING, TS.IN_PROGRESS),
            (TS.IN_PROGRESS, TS.READY_FOR_QA),
            (TS.IN_PROGRESS, TS.BLOCKED),
            (TS.READY_FOR_QA, TS.PASSED),
            (TS.READY_FOR_QA, TS.QA_FAILED),
            (TS.QA_FAILED, TS.IN_PROGRESS),
        ],
    )
    def test_allowed_task_transitions(self, current, target):
        assert can_transition_task(current, target)

    @pytest.mark.parametrize(
        "current, target",
        [
            (TS.PENDING, TS.READY_FOR_QA),
            (TS.PENDING, TS.PASSED),
            (TS.PASSED, TS.IN_PROGRESS),
            (TS.BLOCKED, TS.IN_PROGRESS),
            (TS.IN_PROGRESS, TS.PASSED),
        ],
    )
    def test_forbidden_task_transitions(self, current, target):
        assert not can_transition_task(current, target)

    def test_transition_task_updates_status(self):
        task = _make_task()
        result = transition_task(task, TS.IN_PROGRESS)
        assert result is task
        assert task.status == TS.IN_PROGRESS

    def test_transition_task_raises_on_invalid(self):
        task = _make_task()
        with pytest.raises(ValueError, match="Invalid task transition"):
            transition_task(task, TS.PASSED)

    def test_qa_failed_can_retry(self):
        task = _make_task(status=TS.QA_FAILED)
        transition_task(task, TS.IN_PROGRESS)
        assert task.status == TS.IN_PROGRESS


# ── Helpers ───────────────────────────────────────────────────────────


def _make_task(status: TaskStatus = TS.PENDING) -> TaskNode:
    task = TaskNode(
        phase_id="p1",
        workflow_id="w1",
        title="task",
        description="desc",
        assigned_to=AgentRole.DEV,
    )
    task.status = status
    return task
