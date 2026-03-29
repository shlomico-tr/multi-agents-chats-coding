"""CHK-044: Full end-to-end golden-path test.

Exercises the entire workflow lifecycle from creation through DONE:
spec gen → spec review → plan gen → plan review → task gen → task review →
execution (dev+QA per task) → final QA → finalization → DONE.

Uses mock callbacks throughout. Asserts all invariants at the end.
"""

import json

import pytest

from app.core.artifacts import ArtifactManager
from app.core.events import EventLog, EventType
from app.core.models import (
    AgentRole,
    ArtifactType,
    PhaseStatus,
    TaskStatus,
    WorkflowStage,
)
from app.core.orchestrator import WorkflowOrchestrator
from app.core.storage import SQLiteStorage


# ── Fixtures ──────────────────────────────────────────────────────────


@pytest.fixture
def artifacts_dir(tmp_path):
    return str(tmp_path / "artifacts")


@pytest.fixture
def storage(tmp_path):
    s = SQLiteStorage(str(tmp_path / "test.db"))
    yield s
    s.close()


@pytest.fixture
def event_log():
    return EventLog()


@pytest.fixture
def orch(storage, event_log, artifacts_dir):
    o = WorkflowOrchestrator(storage, event_log)
    o._artifacts = ArtifactManager(storage, base_dir=artifacts_dir)
    return o


# ── Mock callbacks ────────────────────────────────────────────────────


MOCK_SPEC = """\
# Feature Spec: Widget Builder
## Overview
Build a widget builder with drag-and-drop support.
## Requirements
1. Drag and drop interface
2. Widget palette
3. Preview pane
"""

MOCK_PLAN = """\
# Implementation Plan
## Phase 1: Core Engine
- Build drag-and-drop engine
- Implement widget registry
## Phase 2: UI Layer
- Create palette component
- Build preview pane
- Integration tests
"""

MOCK_TASKS_JSON = json.dumps([
    {
        "phase": "Core Engine",
        "phase_order": 0,
        "tasks": [
            {"title": "Drag-drop engine", "description": "Implement core DnD", "assigned_to": "dev"},
            {"title": "Widget registry", "description": "Registry pattern for widgets", "assigned_to": "dev"},
        ],
    },
    {
        "phase": "UI Layer",
        "phase_order": 1,
        "tasks": [
            {"title": "Palette component", "description": "Widget palette UI", "assigned_to": "dev"},
        ],
    },
])


def spec_generator(workflow_id, description):
    return MOCK_SPEC


def plan_generator(workflow_id, spec_content):
    return MOCK_PLAN


def task_generator(workflow_id, plan_content):
    return MOCK_TASKS_JSON


def auto_approve_reviewer(history):
    return "APPROVED. Looks good."


def defender_callback(history):
    return "Updated content based on feedback."


def dev_implement_callback(workflow_id, task, artifacts_dir):
    return (True, f"Implemented: {task.title}")


def qa_test_callback(workflow_id, task, dev_output):
    return (True, "All tests pass.")


def final_qa_callback(workflow_id, all_tasks, artifacts_dir):
    return True


# ── The golden-path test ──────────────────────────────────────────────


class TestE2EGoldenPath:
    def test_full_workflow_to_done(self, orch, storage, event_log, artifacts_dir):
        # 1. Create workflow
        wf = orch.start_workflow("Widget Builder", "Build a drag-and-drop widget builder")
        assert wf.stage == WorkflowStage.SPEC_IN_PROGRESS

        # 2. Spec generation
        spec = orch.run_spec_generation(wf.id, spec_generator)
        assert "Widget Builder" in spec
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.SPEC_UNDER_REVIEW

        # 3. Spec review (auto-approve)
        approved = orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        assert approved is True
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.PLAN_IN_PROGRESS

        # 4. Plan generation
        plan = orch.run_plan_generation(wf.id, plan_generator)
        assert "Implementation Plan" in plan
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.PLAN_UNDER_REVIEW

        # 5. Plan review (auto-approve)
        approved = orch.run_plan_review(wf.id, auto_approve_reviewer, defender_callback)
        assert approved is True
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.TASKS_GENERATED

        # 6. Task generation (2 phases, 3 tasks total)
        phases_data = orch.run_task_generation(wf.id, task_generator)
        assert len(phases_data) == 2
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.TASKS_UNDER_REVIEW

        # Verify phases and tasks were created
        phases = storage.get_phases(wf.id)
        assert len(phases) == 2
        all_tasks = storage.get_tasks_by_workflow(wf.id)
        assert len(all_tasks) == 3

        # 7. Task review (all approve)
        approved = orch.run_task_review(
            wf.id,
            product_callback=auto_approve_reviewer,
            architect_callback=auto_approve_reviewer,
            dev_callback=auto_approve_reviewer,
        )
        assert approved is True
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.EXECUTION_IN_PROGRESS

        # 8. Execution phase (all tasks pass)
        orch.run_execution_phase(wf.id, dev_implement_callback, qa_test_callback)
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.QUALITY_ASSURANCE

        # 9. Final QA (pass)
        qa_passed = orch.run_final_qa(wf.id, final_qa_callback)
        assert qa_passed is True
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.FINALIZATION

        # 10. Finalization (approve)
        finalized = orch.run_finalization(wf.id, auto_approve_reviewer, defender_callback)
        assert finalized is True

        # ── Final assertions ─────────────────────────────────────────

        wf_final = storage.get_workflow(wf.id)
        assert wf_final.stage == WorkflowStage.DONE

        # All tasks are PASSED
        final_tasks = storage.get_tasks_by_workflow(wf.id)
        assert len(final_tasks) == 3
        for task in final_tasks:
            assert task.status == TaskStatus.PASSED, f"Task '{task.title}' is {task.status}"

        # All phases are COMPLETED
        final_phases = storage.get_phases(wf.id)
        assert len(final_phases) == 2
        for phase in final_phases:
            assert phase.status == PhaseStatus.COMPLETED, f"Phase '{phase.phase_title}' is {phase.status}"

        # Artifacts exist
        artifacts = storage.get_artifacts(wf.id)
        artifact_types = {a.artifact_type for a in artifacts}
        assert ArtifactType.SPEC in artifact_types
        assert ArtifactType.PLAN in artifact_types
        assert ArtifactType.TASKS in artifact_types

        # Events were logged
        all_events = event_log.get_events(wf.id)
        assert len(all_events) > 0

        # Key event types present
        event_types = {e.event_type for e in all_events}
        assert EventType.WORKFLOW_CREATED in event_types
        assert EventType.STAGE_CHANGED in event_types
        assert EventType.LEASE_OPENED in event_types
        assert EventType.LEASE_CLOSED in event_types
        assert EventType.PHASE_STARTED in event_types
        assert EventType.PHASE_COMPLETED in event_types
        assert EventType.TASK_STATUS_CHANGED in event_types
        assert EventType.MESSAGE_EMITTED in event_types

        # Checkpoints were captured (one per stage advance)
        checkpoints = storage.get_checkpoints(wf.id)
        assert len(checkpoints) > 0


# ── Rejection / bounce-back paths ────────────────────────────────────


class TestE2ERejectionPaths:
    def test_spec_review_rejection_bounces_back(self, orch, storage):
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)

        # Reviewer never approves
        rejected = orch.run_spec_review(
            wf.id,
            reviewer_callback=lambda h: "Needs more detail on error handling.",
            defender_callback=lambda h: "Here's the detail.",
        )
        assert rejected is False
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.SPEC_IN_PROGRESS

    def test_plan_review_rejection_bounces_back(self, orch, storage):
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)
        orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_plan_generation(wf.id, plan_generator)

        rejected = orch.run_plan_review(
            wf.id,
            reviewer_callback=lambda h: "Architecture needs rework.",
            defender_callback=lambda h: "Updated.",
        )
        assert rejected is False
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.PLAN_IN_PROGRESS

    def test_task_review_partial_rejection(self, orch, storage):
        """If not all reviewers approve, tasks bounce back."""
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)
        orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_plan_generation(wf.id, plan_generator)
        orch.run_plan_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_task_generation(wf.id, task_generator)

        # Only product and architect approve; dev does not
        rejected = orch.run_task_review(
            wf.id,
            product_callback=auto_approve_reviewer,
            architect_callback=auto_approve_reviewer,
            dev_callback=lambda h: "Task breakdown is too coarse.",
        )
        assert rejected is False
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.TASKS_GENERATED


# ── Execution with QA failures ───────────────────────────────────────


class TestE2EExecutionWithFailures:
    def test_qa_failure_triggers_fix_loop(self, orch, storage):
        """Dev fails QA once, fixes on retry, all tasks eventually pass."""
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)
        orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_plan_generation(wf.id, plan_generator)
        orch.run_plan_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_task_generation(wf.id, task_generator)
        orch.run_task_review(
            wf.id, auto_approve_reviewer, auto_approve_reviewer, auto_approve_reviewer,
        )

        # QA fails first attempt, passes second
        attempt_tracker = {}

        def flaky_qa(workflow_id, task, dev_output):
            key = task.id
            attempt_tracker.setdefault(key, 0)
            attempt_tracker[key] += 1
            if attempt_tracker[key] == 1:
                return (False, "Test failed: missing edge case")
            return (True, "All tests pass")

        orch.run_execution_phase(wf.id, dev_implement_callback, flaky_qa)

        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.QUALITY_ASSURANCE

        # All tasks should still pass after fix loop
        tasks = storage.get_tasks_by_workflow(wf.id)
        for task in tasks:
            assert task.status == TaskStatus.PASSED

    def test_task_blocked_after_max_fix_attempts(self, orch, storage):
        """Task gets blocked if QA keeps failing past max_fix_attempts."""
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)
        orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_plan_generation(wf.id, plan_generator)
        orch.run_plan_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_task_generation(wf.id, task_generator)
        orch.run_task_review(
            wf.id, auto_approve_reviewer, auto_approve_reviewer, auto_approve_reviewer,
        )

        # QA always fails
        def always_fail_qa(workflow_id, task, dev_output):
            return (False, "Still broken")

        orch.run_execution_phase(
            wf.id, dev_implement_callback, always_fail_qa, max_fix_attempts=2,
        )

        tasks = storage.get_tasks_by_workflow(wf.id)
        blocked = [t for t in tasks if t.status == TaskStatus.BLOCKED]
        assert len(blocked) == 3  # all 3 tasks blocked

        # Phases should be FAILED
        phases = storage.get_phases(wf.id)
        for phase in phases:
            assert phase.status == PhaseStatus.FAILED


# ── Finalization rejection ───────────────────────────────────────────


class TestE2EFinalizationRejection:
    def test_finalization_rejection_bounces_to_execution(self, orch, storage):
        """If finalization is rejected, workflow returns to EXECUTION_IN_PROGRESS."""
        wf = orch.start_workflow("W", "d")
        orch.run_spec_generation(wf.id, spec_generator)
        orch.run_spec_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_plan_generation(wf.id, plan_generator)
        orch.run_plan_review(wf.id, auto_approve_reviewer, defender_callback)
        orch.run_task_generation(wf.id, task_generator)
        orch.run_task_review(
            wf.id, auto_approve_reviewer, auto_approve_reviewer, auto_approve_reviewer,
        )
        orch.run_execution_phase(wf.id, dev_implement_callback, qa_test_callback)
        orch.run_final_qa(wf.id, final_qa_callback)

        # Finalization rejected
        rejected = orch.run_finalization(
            wf.id,
            product_callback=lambda h: "Not ready for release — missing docs.",
            qa_callback=lambda h: "Working on it.",
        )
        assert rejected is False
        wf_now = storage.get_workflow(wf.id)
        assert wf_now.stage == WorkflowStage.EXECUTION_IN_PROGRESS
