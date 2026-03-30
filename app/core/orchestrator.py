"""CHK-013 through CHK-022: Workflow orchestrator — ties all services together for the full SDLC flow."""

from __future__ import annotations

import json
import logging
import re
from typing import Callable

log = logging.getLogger("orchestrator")

from app.core.approval import ApprovalService
from app.core.artifacts import ArtifactManager
from app.core.checkpoint import CheckpointManager
from app.core.discussion_engine import DiscussionEngine
from app.core.events import EventLog, EventType, create_event
from app.core.models import (
    AgentRole,
    ArtifactType,
    PhaseRun,
    PhaseStatus,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
    _now,
)
from app.core.pm_control import PMControlPlane
from app.core.state_machine import transition_phase
from app.core.storage import SQLiteStorage


class WorkflowOrchestrator:
    """Main entry point that coordinates all SDLC services."""

    def __init__(self, storage: SQLiteStorage, event_log: EventLog) -> None:
        self._storage = storage
        self._event_log = event_log
        self._pm = PMControlPlane(storage, event_log)
        self._artifacts = ArtifactManager(storage)
        self._discussion = DiscussionEngine(self._pm, storage, event_log)
        self._approval = ApprovalService(storage, event_log)
        self._checkpoint = CheckpointManager(storage)
        self._on_message_cb: Callable[[str, str, str], None] | None = None
        self._on_approval_required_cb: Callable[[str, str, str], None] | None = None

    def on_message(self, callback: Callable[[str, str, str], None]) -> None:
        """Register a callback(workflow_id, agent, content) for new messages."""
        self._on_message_cb = callback

    def on_approval_required(self, callback: Callable[[str, str, str], None]) -> None:
        """Register a callback(workflow_id, gate_type, reason) for human approval gates."""
        self._on_approval_required_cb = callback

    # ── Helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _extract_json_array(workflow_id: str, raw: str) -> list[dict]:
        """Robustly extract a JSON array from LLM output that may contain preamble text or markdown fences."""
        raw = raw.strip()
        # Try direct parse first
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

        # Strip markdown fences (```json ... ```)
        fence_match = re.search(r'```(?:json)?\s*\n([\s\S]*?)```', raw)
        if fence_match:
            try:
                data = json.loads(fence_match.group(1).strip())
                if isinstance(data, list):
                    log.info(f"[{workflow_id[:8]}] Parsed JSON after stripping markdown fences")
                    return data
            except json.JSONDecodeError:
                pass

        # Find first '[' and last ']' to extract the array
        first_bracket = raw.find('[')
        last_bracket = raw.rfind(']')
        if first_bracket != -1 and last_bracket > first_bracket:
            candidate = raw[first_bracket:last_bracket + 1]
            try:
                data = json.loads(candidate)
                if isinstance(data, list):
                    log.info(f"[{workflow_id[:8]}] Parsed JSON by extracting bracket-delimited array")
                    return data
            except json.JSONDecodeError:
                pass

        log.error(f"[{workflow_id[:8]}] Could not extract JSON array. Raw (first 500): {raw[:500]}")
        raise ValueError(f"Could not extract JSON array from LLM output")

    # ── Exposed services ─────────────────────────────────────────────

    @property
    def pm(self) -> PMControlPlane:
        return self._pm

    @property
    def artifacts(self) -> ArtifactManager:
        return self._artifacts

    @property
    def discussion(self) -> DiscussionEngine:
        return self._discussion

    @property
    def approval(self) -> ApprovalService:
        return self._approval

    @property
    def checkpoint(self) -> CheckpointManager:
        return self._checkpoint

    # ── Core orchestration ───────────────────────────────────────────

    def start_workflow(self, title: str, description: str) -> WorkflowRun:
        """Create a new workflow run."""
        wf = self._pm.create_workflow(title, description)
        log.info(f"Workflow started: id={wf.id[:8]} title={title} stage={wf.stage.value}")
        return wf

    # ── DevOps stages ───────────────────────────────────────────────

    def run_scaffold(
        self,
        workflow_id: str,
        scaffold_callback: Callable[[str, str], str],
    ) -> str:
        """Run AKS scaffold via callback, store output in workflow context.

        Args:
            scaffold_callback: (workflow_id, description) -> scaffold output JSON
        """
        workflow = self._storage.get_workflow(workflow_id)
        log.info(f"[{workflow_id[:8]}] Scaffold: opening lane for DEVOPS")
        self._pm.open_lane(workflow_id, "scaffold", [AgentRole.DEVOPS])
        scaffold_output = scaffold_callback(workflow_id, workflow.description)
        log.info(f"[{workflow_id[:8]}] Scaffold output: {len(scaffold_output)} chars")
        self._emit_message(workflow_id, AgentRole.DEVOPS, scaffold_output)
        self._storage.set_workflow_context(workflow_id, "scaffold_output", scaffold_output)

        # Extract and persist clonePath for downstream agents
        try:
            data = json.loads(scaffold_output)
            if isinstance(data, dict) and data.get("clonePath"):
                self._storage.set_workflow_context(workflow_id, "clone_path", data["clonePath"])
                log.info(f"[{workflow_id[:8]}] Stored clone_path: {data['clonePath']}")
        except (json.JSONDecodeError, TypeError):
            # clonePath will be extracted from raw output by later stages if needed
            clone_match = re.search(r'"clonePath"\s*:\s*"([^"]+)"', scaffold_output)
            if clone_match:
                self._storage.set_workflow_context(workflow_id, "clone_path", clone_match.group(1))
                log.info(f"[{workflow_id[:8]}] Stored clone_path (regex): {clone_match.group(1)}")

        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.SDD_SETUP_IN_PROGRESS)
        log.info(f"[{workflow_id[:8]}] Scaffold complete -> SDD_SETUP_IN_PROGRESS")
        return scaffold_output

    def run_sdd_setup(
        self,
        workflow_id: str,
        sdd_callback: Callable[[str, str], str],
    ) -> str:
        """Run SDD template overlay via callback.

        Args:
            sdd_callback: (workflow_id, scaffold_output) -> sdd setup output
        """
        scaffold_output = self._storage.get_workflow_context(workflow_id, "scaffold_output") or ""
        log.info(f"[{workflow_id[:8]}] SDD Setup: opening lane for DEVOPS")
        self._pm.open_lane(workflow_id, "sdd_setup", [AgentRole.DEVOPS])
        sdd_output = sdd_callback(workflow_id, scaffold_output)
        log.info(f"[{workflow_id[:8]}] SDD setup output: {len(sdd_output)} chars")
        self._emit_message(workflow_id, AgentRole.DEVOPS, sdd_output)
        self._storage.set_workflow_context(workflow_id, "sdd_output", sdd_output)
        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.DISCOVERY_IN_PROGRESS)
        log.info(f"[{workflow_id[:8]}] SDD Setup complete -> DISCOVERY_IN_PROGRESS")
        return sdd_output

    def run_discovery(
        self,
        workflow_id: str,
        discovery_callback: Callable[[str, str], str],
    ) -> str:
        """Run API discovery via callback, store findings for spec generation.

        Args:
            discovery_callback: (workflow_id, context_so_far) -> discovery output
        """
        scaffold_output = self._storage.get_workflow_context(workflow_id, "scaffold_output") or ""
        sdd_output = self._storage.get_workflow_context(workflow_id, "sdd_output") or ""
        context = f"## Scaffold Output\n\n{scaffold_output}\n\n## SDD Output\n\n{sdd_output}"
        log.info(f"[{workflow_id[:8]}] Discovery: opening lane for DEVOPS")
        self._pm.open_lane(workflow_id, "discovery", [AgentRole.DEVOPS])
        discovery_output = discovery_callback(workflow_id, context)
        log.info(f"[{workflow_id[:8]}] Discovery output: {len(discovery_output)} chars")
        self._emit_message(workflow_id, AgentRole.DEVOPS, discovery_output)
        self._storage.set_workflow_context(workflow_id, "discovery_output", discovery_output)
        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.SPEC_IN_PROGRESS)
        log.info(f"[{workflow_id[:8]}] Discovery complete -> SPEC_IN_PROGRESS")
        return discovery_output

    # ── Spec / Plan / Task generation ─────────────────────────────────

    def run_spec_generation(
        self,
        workflow_id: str,
        generate_callback: Callable[[str, str], str],
    ) -> str:
        """Generate a spec artifact via callback.

        Args:
            generate_callback: (workflow_id, description) -> spec content
        """
        workflow = self._storage.get_workflow(workflow_id)
        log.info(f"[{workflow_id[:8]}] Spec generation: opening lane for PRODUCT")
        self._pm.open_lane(workflow_id, "spec_generation", [AgentRole.PRODUCT])
        log.info(f"[{workflow_id[:8]}] Calling spec generator callback...")
        spec_content = generate_callback(workflow_id, workflow.description)
        log.info(f"[{workflow_id[:8]}] Spec generated: {len(spec_content)} chars")
        self._artifacts.save_artifact(workflow_id, ArtifactType.SPEC, spec_content)
        self._emit_message(workflow_id, AgentRole.PRODUCT, spec_content)
        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.SPEC_UNDER_REVIEW)
        log.info(f"[{workflow_id[:8]}] Spec generation complete -> SPEC_UNDER_REVIEW")
        return spec_content

    def run_spec_review(
        self,
        workflow_id: str,
        reviewer_callback: Callable[[list[dict]], str],
        defender_callback: Callable[[list[dict]], str],
    ) -> bool:
        """Run paired spec review between architect (reviewer) and product (defender).

        If approved, the defender revises the spec one final time.
        """
        log.info(f"[{workflow_id[:8]}] Starting spec review (Architect reviews, Product defends)")
        self._pm.open_lane(
            workflow_id, "spec_review", [AgentRole.ARCHITECT, AgentRole.PRODUCT]
        )
        history = self._discussion.run_paired_discussion(
            workflow_id,
            reviewer_agent=AgentRole.ARCHITECT,
            defender_agent=AgentRole.PRODUCT,
            reviewer_callback=reviewer_callback,
            defender_callback=defender_callback,
        )

        approved = any(
            DiscussionEngine.is_approved(m["content"])
            for m in history
            if m["agent"] == AgentRole.ARCHITECT.value
        )

        log.info(f"[{workflow_id[:8]}] Spec review result: approved={approved}")
        if approved:
            self._pm.close_lane(workflow_id)
            self._pm.advance_stage(workflow_id, WorkflowStage.PLAN_IN_PROGRESS)
        else:
            self._pm.close_lane(workflow_id)
            self._pm.advance_stage(workflow_id, WorkflowStage.SPEC_IN_PROGRESS)
        return approved

    def run_plan_generation(
        self,
        workflow_id: str,
        generate_callback: Callable[[str, str], str],
    ) -> str:
        """Generate a plan artifact via callback.

        Args:
            generate_callback: (workflow_id, spec_content) -> plan content
        """
        spec_content = self._artifacts.read_artifact(workflow_id, ArtifactType.SPEC)
        self._pm.open_lane(workflow_id, "plan_generation", [AgentRole.ARCHITECT])
        plan_content = generate_callback(workflow_id, spec_content or "")
        self._artifacts.save_artifact(workflow_id, ArtifactType.PLAN, plan_content)
        self._emit_message(workflow_id, AgentRole.ARCHITECT, plan_content)
        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.PLAN_UNDER_REVIEW)
        return plan_content

    def run_plan_review(
        self,
        workflow_id: str,
        reviewer_callback: Callable[[list[dict]], str],
        defender_callback: Callable[[list[dict]], str],
    ) -> bool:
        """Run paired plan review between dev (reviewer) and architect (defender).

        If approved, the defender revises the plan one final time.
        """
        log.info(f"[{workflow_id[:8]}] Starting plan review (Dev reviews, Architect defends)")
        self._pm.open_lane(
            workflow_id, "plan_review", [AgentRole.DEV, AgentRole.ARCHITECT]
        )
        history = self._discussion.run_paired_discussion(
            workflow_id,
            reviewer_agent=AgentRole.DEV,
            defender_agent=AgentRole.ARCHITECT,
            reviewer_callback=reviewer_callback,
            defender_callback=defender_callback,
        )

        approved = any(
            DiscussionEngine.is_approved(m["content"])
            for m in history
            if m["agent"] == AgentRole.DEV.value
        )

        log.info(f"[{workflow_id[:8]}] Plan review result: approved={approved}")
        if approved:
            self._pm.close_lane(workflow_id)
            self._pm.advance_stage(workflow_id, WorkflowStage.TASKS_GENERATED)
        else:
            self._pm.close_lane(workflow_id)
            self._pm.advance_stage(workflow_id, WorkflowStage.PLAN_IN_PROGRESS)
        return approved

    def run_task_generation(
        self,
        workflow_id: str,
        generate_callback: Callable[[str, str], str],
    ) -> list[dict]:
        """Generate tasks from the plan via callback.

        Args:
            generate_callback: (workflow_id, plan_content) -> JSON array string
                Each element: {"phase": str, "phase_order": int, "tasks": [{"title": str, "description": str, "assigned_to": str}]}

        Returns:
            Parsed list of phase/task dicts.
        """
        log.info(f"[{workflow_id[:8]}] Starting task generation (PM)")
        plan_content = self._artifacts.read_artifact(workflow_id, ArtifactType.PLAN)
        self._pm.open_lane(workflow_id, "task_generation", [AgentRole.PM])
        log.info(f"[{workflow_id[:8]}] Calling task generator callback...")
        raw = generate_callback(workflow_id, plan_content or "")
        phases_data = self._extract_json_array(workflow_id, raw)

        log.info(f"[{workflow_id[:8]}] Task generation returned {len(phases_data)} phases")
        for phase_info in phases_data:
            title = phase_info.get("phase") or phase_info.get("phase_title") or f"Phase {phase_info.get('phase_order', 0)}"
            phase = PhaseRun(
                workflow_id=workflow_id,
                phase_title=title,
                phase_order=phase_info.get("phase_order", 0),
            )
            self._storage.save_phase(phase)
            for task_info in phase_info.get("tasks", []):
                assigned_raw = task_info.get("assigned_to", "dev").lower().strip()
                try:
                    assigned = AgentRole(assigned_raw)
                except ValueError:
                    log.warning(f"[{workflow_id[:8]}] Unknown role '{assigned_raw}', defaulting to dev")
                    assigned = AgentRole.DEV
                task = TaskNode(
                    phase_id=phase.id,
                    workflow_id=workflow_id,
                    title=task_info.get("title", "Untitled task"),
                    description=task_info.get("description", ""),
                    assigned_to=assigned,
                    status=TaskStatus.PENDING,
                )
                self._storage.save_task(task)

        self._artifacts.save_artifact(workflow_id, ArtifactType.TASKS, raw)
        task_summary = "\n".join(
            f"**Phase {p.get('phase_order', '?')}: {p.get('phase', 'Untitled')}** — "
            + ", ".join(t.get("title", "?") for t in p.get("tasks", []))
            for p in phases_data
        )
        self._emit_message(
            workflow_id, AgentRole.PM,
            f"Task breakdown generated ({len(phases_data)} phases):\n\n{task_summary}",
        )
        self._pm.close_lane(workflow_id)
        self._pm.advance_stage(workflow_id, WorkflowStage.TASKS_UNDER_REVIEW)
        return phases_data

    def run_task_review(
        self,
        workflow_id: str,
        product_callback: Callable[[list[dict]], str],
        architect_callback: Callable[[list[dict]], str],
        dev_callback: Callable[[list[dict]], str],
    ) -> bool:
        """Run multi-agent task review with product, architect, and dev.

        All three must approve for the review to pass.
        """
        self._pm.open_lane(
            workflow_id,
            "tasks_review",
            [AgentRole.PRODUCT, AgentRole.ARCHITECT, AgentRole.DEV],
        )
        history = self._discussion.run_multi_agent_review(
            workflow_id,
            reviewers=[
                (AgentRole.PRODUCT, product_callback),
                (AgentRole.ARCHITECT, architect_callback),
                (AgentRole.DEV, dev_callback),
            ],
        )

        # Check that all three reviewers approved in their final messages
        final_by_agent: dict[str, str] = {}
        for msg in history:
            final_by_agent[msg["agent"]] = msg["content"]

        all_approved = all(
            DiscussionEngine.is_approved(final_by_agent.get(role.value, ""))
            for role in [AgentRole.PRODUCT, AgentRole.ARCHITECT, AgentRole.DEV]
        )

        self._pm.close_lane(workflow_id)
        if all_approved:
            self._pm.advance_stage(workflow_id, WorkflowStage.EXECUTION_IN_PROGRESS)
        else:
            self._pm.advance_stage(workflow_id, WorkflowStage.TASKS_GENERATED)
        return all_approved

    # ── Execution-phase orchestration (CHK-017 through CHK-022) ───────

    def run_execution_phase(
        self,
        workflow_id: str,
        dev_implement_callback: Callable[[str, TaskNode, str], tuple[bool, str]],
        qa_test_callback: Callable[[str, TaskNode, str], tuple[bool, str]],
        max_fix_attempts: int = 5,
    ) -> None:
        """Run dev implementation + QA testing for every phase/task in the workflow.

        For each phase (in order):
          - Activate the phase
          - For each pending task:
              * Dev implements (with bounce-back on QA failure up to max_fix_attempts)
              * QA validates
          - Complete or fail the phase

        After all phases: advance workflow to QUALITY_ASSURANCE.

        Args:
            dev_implement_callback: (workflow_id, task, artifacts_dir) -> (success, output)
            qa_test_callback: (workflow_id, task, dev_output) -> (passed, feedback)
            max_fix_attempts: max dev retries per task before marking blocked
        """
        phases = self._storage.get_phases(workflow_id)
        phases.sort(key=lambda p: p.phase_order)
        log.info(f"[{workflow_id[:8]}] Execution phase: {len(phases)} phases to process")
        artifacts_dir = self._artifacts.get_artifact_path(
            workflow_id, ArtifactType.IMPLEMENTATION
        )

        for phase in phases:
            # Skip phases that already completed or failed — but check for
            # inconsistencies (completed phase with non-terminal tasks).
            if phase.status in (PhaseStatus.COMPLETED, PhaseStatus.FAILED):
                phase_tasks = self._storage.get_tasks(phase.id)
                has_interrupted = any(
                    t.status not in (TaskStatus.PASSED, TaskStatus.BLOCKED)
                    for t in phase_tasks
                )
                if has_interrupted:
                    log.warning(
                        f"[{workflow_id[:8]}] Phase '{phase.phase_title}' is "
                        f"{phase.status.value} but has non-terminal tasks — reopening"
                    )
                    phase.status = PhaseStatus.ACTIVE
                    phase.completed_at = None
                    self._storage.save_phase(phase)
                else:
                    log.info(f"[{workflow_id[:8]}] Skipping phase '{phase.phase_title}' (already {phase.status.value})")
                    continue

            # Activate phase
            if phase.status == PhaseStatus.PENDING:
                phase = transition_phase(phase, PhaseStatus.ACTIVE)
                phase.started_at = _now()
                self._storage.save_phase(phase)
            self._event_log.append(
                create_event(workflow_id, EventType.PHASE_STARTED, AgentRole.PM, {
                    "phase_id": phase.id,
                    "phase_title": phase.phase_title,
                })
            )

            has_blocked = False
            tasks = self._storage.get_tasks(phase.id)

            for task in tasks:
                # Terminal states: skip
                if task.status in (TaskStatus.PASSED, TaskStatus.BLOCKED):
                    if task.status == TaskStatus.BLOCKED:
                        has_blocked = True
                    log.info(f"[{workflow_id[:8]}] Skipping task '{task.title}' (already {task.status.value})")
                    continue

                # Interrupted states (IN_PROGRESS, READY_FOR_QA, QA_FAILED): reset for retry
                if task.status != TaskStatus.PENDING:
                    log.info(f"[{workflow_id[:8]}] Resuming interrupted task '{task.title}' (was {task.status.value})")
                    task.status = TaskStatus.PENDING
                    self._storage.save_task(task)

                passed = self._run_task_dev_qa_loop(
                    workflow_id,
                    task,
                    artifacts_dir,
                    dev_implement_callback,
                    qa_test_callback,
                    max_fix_attempts,
                )
                if not passed:
                    has_blocked = True

            # Complete or fail the phase
            target_status = PhaseStatus.FAILED if has_blocked else PhaseStatus.COMPLETED
            phase = transition_phase(phase, target_status)
            phase.completed_at = _now()
            self._storage.save_phase(phase)
            self._event_log.append(
                create_event(workflow_id, EventType.PHASE_COMPLETED, AgentRole.PM, {
                    "phase_id": phase.id,
                    "status": target_status.value,
                })
            )

        self._pm.advance_stage(workflow_id, WorkflowStage.QUALITY_ASSURANCE)

    def _emit_message(
        self, workflow_id: str, agent: AgentRole, content: str, **extra: object,
    ) -> None:
        """Emit a MESSAGE_EMITTED event so it shows in the conversation panel."""
        self._event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.MESSAGE_EMITTED,
                agent=agent,
                payload={"content": content, **extra},
            )
        )
        if self._on_message_cb:
            try:
                self._on_message_cb(workflow_id, agent.value, content)
            except Exception:
                pass

    def _run_task_dev_qa_loop(
        self,
        workflow_id: str,
        task: TaskNode,
        artifacts_dir: str,
        dev_implement_callback: Callable[[str, TaskNode, str], tuple[bool, str]],
        qa_test_callback: Callable[[str, TaskNode, str], tuple[bool, str]],
        max_fix_attempts: int,
    ) -> bool:
        """Run a single task through dev->QA loop, returning True if passed."""
        task_id = task.id
        attempt = 0
        log.info(f"[{workflow_id[:8]}] Dev/QA loop for task '{task.title}' (max_fix={max_fix_attempts})")
        while True:
            attempt += 1
            task = self._storage.get_task(task_id)
            if task.status != TaskStatus.IN_PROGRESS:
                task = self._pm.update_task_status(task_id, TaskStatus.IN_PROGRESS)
            self._pm.open_lane(workflow_id, "dev_implement", [AgentRole.DEV])

            dev_success, dev_output = dev_implement_callback(
                workflow_id, task, artifacts_dir
            )
            task = self._storage.get_task(task_id)
            task.output = dev_output
            self._storage.save_task(task)

            prefix = f"**Task: {task.title}**"
            if attempt > 1:
                prefix += f" (fix attempt {attempt})"
            self._emit_message(
                workflow_id, AgentRole.DEV,
                f"{prefix}\n\n{dev_output[:1500]}",
                task_id=task_id, attempt=attempt,
            )

            if not dev_success:
                self._emit_message(
                    workflow_id, AgentRole.DEV,
                    f"**BLOCKED**: Task '{task.title}' — implementation failed.\n\n{dev_output[:500]}",
                    task_id=task_id,
                )
                self._pm.close_lane(workflow_id)
                self._pm.update_task_status(task_id, TaskStatus.BLOCKED)
                return False

            self._pm.update_task_status(task_id, TaskStatus.READY_FOR_QA)
            self._pm.close_lane(workflow_id)

            self._pm.open_lane(workflow_id, "qa_test", [AgentRole.QA])
            qa_passed, qa_feedback = qa_test_callback(workflow_id, task, dev_output)

            if qa_passed:
                self._emit_message(
                    workflow_id, AgentRole.QA,
                    f"**QA PASSED**: Task '{task.title}'\n\n{qa_feedback[:1500]}",
                    task_id=task_id, result="passed",
                )
                self._pm.update_task_status(task_id, TaskStatus.PASSED)
                self._pm.close_lane(workflow_id)
                return True

            # Check if QA needs human intervention (infra/config issue)
            needs_human = "HUMAN ACTION REQUIRED" in qa_feedback.upper()
            if needs_human:
                self._emit_message(
                    workflow_id, AgentRole.QA,
                    f"**QA NEEDS HUMAN HELP**: Task '{task.title}'\n\n{qa_feedback[:2000]}",
                    task_id=task_id, result="human_required",
                )
                self._pm.close_lane(workflow_id)
                self._storage.set_workflow_context(
                    workflow_id, "qa_escalation_detail", qa_feedback[:5000]
                )
                gate = self._approval.request_approval(workflow_id, "qa_human_escalation")
                log.info(
                    f"[{workflow_id[:8]}] QA escalated to human for task '{task.title}' "
                    f"(gate={gate.id[:8]})"
                )
                if self._on_approval_required_cb:
                    try:
                        self._on_approval_required_cb(
                            workflow_id, "qa_human_escalation",
                            f"QA needs human help with task: {task.title}",
                        )
                    except Exception:
                        pass
                from app.core.models import ApprovalStatus
                import time
                while True:
                    refreshed = self._approval.get_pending_approval(workflow_id)
                    if refreshed is None or refreshed.id != gate.id:
                        resolved = self._approval._find_approval(gate.id)
                        if resolved.status == ApprovalStatus.APPROVED:
                            log.info(f"[{workflow_id[:8]}] Human resolved QA escalation — retrying task")
                            self._pm.update_task_status(task_id, TaskStatus.IN_PROGRESS)
                            break
                        else:
                            log.info(f"[{workflow_id[:8]}] Human rejected QA escalation — blocking task")
                            self._pm.update_task_status(task_id, TaskStatus.IN_PROGRESS)
                            self._pm.update_task_status(task_id, TaskStatus.BLOCKED)
                            return False
                    time.sleep(2)
                continue

            self._emit_message(
                workflow_id, AgentRole.QA,
                f"**QA FAILED**: Task '{task.title}' — sending back to Dev for fix\n\n{qa_feedback[:1500]}",
                task_id=task_id, result="failed", attempt=attempt,
            )
            self._pm.update_task_status(task_id, TaskStatus.QA_FAILED)
            self._pm.close_lane(workflow_id)

            task = self._storage.get_task(task_id)
            task.fix_attempts += 1
            self._storage.save_task(task)

            if task.fix_attempts >= max_fix_attempts:
                self._emit_message(
                    workflow_id, AgentRole.QA,
                    f"**BLOCKED**: Task '{task.title}' — exhausted {max_fix_attempts} fix attempts",
                    task_id=task_id,
                )
                self._pm.update_task_status(task_id, TaskStatus.IN_PROGRESS)
                self._pm.update_task_status(task_id, TaskStatus.BLOCKED)
                return False

            self._pm.update_task_status(task_id, TaskStatus.IN_PROGRESS)

    def run_final_qa(
        self,
        workflow_id: str,
        qa_callback: Callable[[str, list[TaskNode], str], bool],
    ) -> bool:
        """Run final QA pass over the entire workflow.

        Args:
            qa_callback: (workflow_id, all_tasks, artifacts_dir) -> passed

        Returns:
            True if QA passed (advances to FINALIZATION), False otherwise.
        """
        all_tasks = self._storage.get_tasks_by_workflow(workflow_id)
        artifacts_dir = self._artifacts.get_artifact_path(
            workflow_id, ArtifactType.IMPLEMENTATION
        )

        self._pm.open_lane(workflow_id, "final_qa", [AgentRole.QA])
        passed = qa_callback(workflow_id, all_tasks, artifacts_dir)
        result_label = "PASSED" if passed else "FAILED"
        self._emit_message(
            workflow_id, AgentRole.QA,
            f"**Final QA Review: {result_label}**",
        )
        self._pm.close_lane(workflow_id)

        if passed:
            self._pm.advance_stage(workflow_id, WorkflowStage.FINALIZATION)
        return passed

    def run_finalization(
        self,
        workflow_id: str,
        product_callback: Callable[[list[dict]], str],
        qa_callback: Callable[[list[dict]], str],
    ) -> bool:
        """Run final signoff discussion between product and QA.

        If approved: advance to DONE.
        If not approved: bounce back to EXECUTION_IN_PROGRESS.

        Returns:
            True if approved, False if bounced back.
        """
        self._pm.open_lane(
            workflow_id,
            "finalization_signoff",
            [AgentRole.PRODUCT, AgentRole.QA],
        )
        history = self._discussion.run_paired_discussion(
            workflow_id,
            reviewer_agent=AgentRole.PRODUCT,
            defender_agent=AgentRole.QA,
            reviewer_callback=product_callback,
            defender_callback=qa_callback,
        )

        approved = any(
            DiscussionEngine.is_approved(m["content"])
            for m in history
            if m["agent"] == AgentRole.PRODUCT.value
        )

        self._pm.close_lane(workflow_id)
        if approved:
            self._pm.advance_stage(workflow_id, WorkflowStage.DONE)
        else:
            self._pm.advance_stage(workflow_id, WorkflowStage.EXECUTION_IN_PROGRESS)
        return approved

    def run_architect_review(
        self,
        workflow_id: str,
        phase_id: str,
        architect_callback: Callable[[list[dict]], str],
        dev_callback: Callable[[list[dict]], str],
    ) -> bool:
        """Run architect review of a phase with dev present.

        Opens a review lane with architect (reviewer) and dev (defender).
        If approved: return True (phase can complete).
        If changes requested: return False (bounce back to implementation).

        Returns:
            True if architect approves, False otherwise.
        """
        self._pm.open_lane(
            workflow_id,
            "architect_review",
            [AgentRole.ARCHITECT, AgentRole.DEV],
        )
        history = self._discussion.run_paired_discussion(
            workflow_id,
            reviewer_agent=AgentRole.ARCHITECT,
            defender_agent=AgentRole.DEV,
            reviewer_callback=architect_callback,
            defender_callback=dev_callback,
        )

        approved = any(
            DiscussionEngine.is_approved(m["content"])
            for m in history
            if m["agent"] == AgentRole.ARCHITECT.value
        )

        self._pm.close_lane(workflow_id)
        return approved

    # ── Query helpers ────────────────────────────────────────────────

    def get_conversation(self, workflow_id: str) -> list[dict]:
        """Return all message_emitted events as a conversation list.

        Checks in-memory first, falls back to DB for durability across restarts.
        """
        events = self._event_log.get_events_by_type(
            workflow_id, EventType.MESSAGE_EMITTED
        )
        if not events:
            all_db_events = self._storage.get_events(workflow_id)
            events = [e for e in all_db_events if e.event_type == EventType.MESSAGE_EMITTED]

        return [
            {
                "agent": e.agent.value if e.agent else None,
                "content": e.payload.get("content", ""),
                "timestamp": e.timestamp.isoformat(),
            }
            for e in events
        ]

    def get_approval_context(self, workflow_id: str, gate_type: str) -> dict:
        """Return full artifact content and related files for a human approval gate.

        Gate types map to which artifacts the human needs to review:
          - spec_approval: spec.md + discovery context
          - plan_approval: plan.md + spec.md
          - tasks_approval: tasks.md + plan.md + spec.md
          - qa_human_escalation: all artifacts + QA report
        """
        artifacts: dict[str, str | None] = {}
        related: list[dict[str, str]] = []

        spec = self._artifacts.read_artifact(workflow_id, ArtifactType.SPEC)
        plan = self._artifacts.read_artifact(workflow_id, ArtifactType.PLAN)
        tasks = self._artifacts.read_artifact(workflow_id, ArtifactType.TASKS)

        discovery = self._storage.get_workflow_context(workflow_id, "discovery_output")

        if gate_type == "spec_approval":
            artifacts["spec"] = spec
            if discovery:
                related.append({"name": "discovery-context", "content": discovery[:50000]})

        elif gate_type == "plan_approval":
            artifacts["plan"] = plan
            if spec:
                related.append({"name": "spec.md", "content": spec[:50000]})
            if discovery:
                related.append({"name": "discovery-context", "content": discovery[:50000]})

        elif gate_type == "tasks_approval":
            artifacts["tasks"] = tasks
            if plan:
                related.append({"name": "plan.md", "content": plan[:50000]})
            if spec:
                related.append({"name": "spec.md", "content": spec[:50000]})

        elif gate_type == "qa_human_escalation":
            artifacts["spec"] = spec
            artifacts["plan"] = plan
            artifacts["tasks"] = tasks
            qa_context = self._storage.get_workflow_context(workflow_id, "qa_escalation_detail")
            if qa_context:
                related.append({"name": "qa-escalation", "content": qa_context[:50000]})

        else:
            artifacts["spec"] = spec
            artifacts["plan"] = plan
            artifacts["tasks"] = tasks

        return {"artifacts": artifacts, "related_files": related}

    def get_workflow_overview(self, workflow_id: str) -> dict:
        """Return current stage, active lane, pending approval, phase/task counts."""
        workflow = self._storage.get_workflow(workflow_id)
        lane = self._pm.get_active_lane(workflow_id)
        pending = self._approval.get_pending_approval(workflow_id)
        phases = self._storage.get_phases(workflow_id)
        tasks = self._storage.get_tasks_by_workflow(workflow_id)

        return {
            "workflow_id": workflow_id,
            "title": workflow.title if workflow else None,
            "stage": workflow.stage.value if workflow else None,
            "active_lane": {
                "lane_type": lane.lane_type,
                "participants": [p.value for p in lane.participants],
                "round_count": lane.round_count,
            }
            if lane
            else None,
            "pending_approval": {
                "id": pending.id,
                "gate_type": pending.gate_type,
            }
            if pending
            else None,
            "phase_count": len(phases),
            "task_count": len(tasks),
        }
