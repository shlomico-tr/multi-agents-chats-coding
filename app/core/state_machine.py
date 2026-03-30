"""State machines with backend-enforced transition guards for workflows, phases, and tasks."""

from app.core.models import (
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
)

WS = WorkflowStage

# Stages that any stage can transition to.
_UNIVERSAL_TARGETS = {WS.CANCELLED, WS.BLOCKED}

# Explicit per-stage forward/backward transitions (excluding universal targets).
_WORKFLOW_EXPLICIT: dict[WorkflowStage, set[WorkflowStage]] = {
    WS.DISCOVERY_IN_PROGRESS: {WS.SPEC_IN_PROGRESS},
    WS.SPEC_IN_PROGRESS: {WS.SPEC_UNDER_REVIEW},
    WS.SPEC_UNDER_REVIEW: {WS.SPEC_IN_PROGRESS, WS.PLAN_IN_PROGRESS},
    WS.PLAN_IN_PROGRESS: {WS.PLAN_UNDER_REVIEW, WS.SPEC_IN_PROGRESS},
    WS.PLAN_UNDER_REVIEW: {WS.PLAN_IN_PROGRESS, WS.TASKS_GENERATED},
    WS.TASKS_GENERATED: {WS.TASKS_UNDER_REVIEW},
    WS.TASKS_UNDER_REVIEW: {WS.TASKS_GENERATED, WS.EXECUTION_IN_PROGRESS},
    WS.EXECUTION_IN_PROGRESS: {WS.QUALITY_ASSURANCE, WS.TASKS_GENERATED},
    WS.QUALITY_ASSURANCE: {WS.EXECUTION_IN_PROGRESS, WS.FINALIZATION},
    WS.FINALIZATION: {WS.DONE, WS.EXECUTION_IN_PROGRESS, WS.BLOCKED},
}

WORKFLOW_TRANSITIONS: dict[WorkflowStage, set[WorkflowStage]] = {
    stage: _WORKFLOW_EXPLICIT.get(stage, set()) | _UNIVERSAL_TARGETS
    for stage in WorkflowStage
}
# Terminal stages can't transition anywhere.
WORKFLOW_TRANSITIONS[WS.DONE] = set()
WORKFLOW_TRANSITIONS[WS.CANCELLED] = set()

PS = PhaseStatus

PHASE_TRANSITIONS: dict[PhaseStatus, set[PhaseStatus]] = {
    PS.PENDING: {PS.ACTIVE},
    PS.ACTIVE: {PS.COMPLETED, PS.FAILED},
    PS.COMPLETED: {PS.ACTIVE},
    PS.FAILED: {PS.ACTIVE},
}

TS = TaskStatus

TASK_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TS.PENDING: {TS.IN_PROGRESS},
    TS.IN_PROGRESS: {TS.READY_FOR_QA, TS.BLOCKED},
    TS.READY_FOR_QA: {TS.PASSED, TS.QA_FAILED, TS.IN_PROGRESS},
    TS.QA_FAILED: {TS.IN_PROGRESS},
    TS.PASSED: set(),
    TS.BLOCKED: set(),
}


# ── Guard helpers ─────────────────────────────────────────────────────


def can_transition_workflow(current: WorkflowStage, target: WorkflowStage) -> bool:
    return target in WORKFLOW_TRANSITIONS.get(current, set())


def can_transition_phase(current: PhaseStatus, target: PhaseStatus) -> bool:
    return target in PHASE_TRANSITIONS.get(current, set())


def can_transition_task(current: TaskStatus, target: TaskStatus) -> bool:
    return target in TASK_TRANSITIONS.get(current, set())


# ── Transition functions ──────────────────────────────────────────────


def transition_workflow(run: WorkflowRun, target: WorkflowStage) -> WorkflowRun:
    """Transition a workflow run to *target*, raising ValueError if disallowed."""
    if not can_transition_workflow(run.stage, target):
        raise ValueError(
            f"Invalid workflow transition: {run.stage.value} -> {target.value}"
        )
    run.stage = target
    return run


def transition_phase(phase: PhaseRun, target: PhaseStatus) -> PhaseRun:
    """Transition a phase run to *target*, raising ValueError if disallowed."""
    if not can_transition_phase(phase.status, target):
        raise ValueError(
            f"Invalid phase transition: {phase.status.value} -> {target.value}"
        )
    phase.status = target
    return phase


def transition_task(task: TaskNode, target: TaskStatus) -> TaskNode:
    """Transition a task node to *target*, raising ValueError if disallowed."""
    if not can_transition_task(task.status, target):
        raise ValueError(
            f"Invalid task transition: {task.status.value} -> {target.value}"
        )
    task.status = target
    return task
