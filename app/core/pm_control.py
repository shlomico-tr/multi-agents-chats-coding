"""CHK-007 through CHK-010: PM control-plane, lease management, speaking guards, and handoff."""

from __future__ import annotations

import logging

from app.core.checkpoint import CheckpointManager

log = logging.getLogger("pm_control")
from app.core.events import EventLog, EventType, create_event
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    TaskNode,
    TaskStatus,
    WorkflowRun,
    WorkflowStage,
    _now,
)
from app.core.state_machine import transition_task, transition_workflow
from app.core.storage import SQLiteStorage


class PMControlPlane:
    """Central control-plane owned by the PM agent.

    Responsibilities:
    - Workflow creation and stage advancement  (CHK-007)
    - ActiveDialogueLease open/close/update    (CHK-008)
    - Speaking guards for lease participants   (CHK-009)
    - Lease handoff with event trail           (CHK-010)
    """

    def __init__(self, storage: SQLiteStorage, event_log: EventLog) -> None:
        self.storage = storage
        self.event_log = event_log
        self._checkpoint = CheckpointManager(storage)

    # ------------------------------------------------------------------
    # Workflow lifecycle (CHK-007)
    # ------------------------------------------------------------------

    def create_workflow(self, title: str, description: str) -> WorkflowRun:
        run = WorkflowRun(title=title, description=description)
        self.storage.save_workflow(run)
        self.event_log.append(
            create_event(
                workflow_id=run.id,
                event_type=EventType.WORKFLOW_CREATED,
                agent=AgentRole.PM,
                payload={"title": title, "description": description},
            )
        )
        return run

    def advance_stage(self, workflow_id: str, target: WorkflowStage) -> WorkflowRun:
        run = self._get_workflow_or_raise(workflow_id)
        previous_stage = run.stage
        log.info(f"[{workflow_id[:8]}] Stage transition: {previous_stage.value} -> {target.value}")
        run = transition_workflow(run, target)
        run.updated_at = _now()
        self.storage.save_workflow(run)
        self.event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.STAGE_CHANGED,
                agent=AgentRole.PM,
                payload={"from": previous_stage.value, "to": target.value},
            )
        )
        self._checkpoint.capture(workflow_id)
        return run

    # ------------------------------------------------------------------
    # Lane / Lease management (CHK-008)
    # ------------------------------------------------------------------

    def open_lane(
        self,
        workflow_id: str,
        lane_type: str,
        participants: list[AgentRole],
    ) -> ActiveDialogueLease:
        self._get_workflow_or_raise(workflow_id)
        existing = self.storage.get_active_lease(workflow_id)
        if existing is not None:
            log.warning(f"[{workflow_id[:8]}] Already has active lease '{existing.lane_type}', closing it first")
            self.close_lane(workflow_id)
        log.info(f"[{workflow_id[:8]}] Opening lane '{lane_type}' with {[p.value for p in participants]}")
        lease = ActiveDialogueLease(
            workflow_id=workflow_id,
            lane_type=lane_type,
            participants=participants,
        )
        self.storage.save_lease(lease)
        self.event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.LEASE_OPENED,
                agent=AgentRole.PM,
                payload={
                    "lease_id": lease.id,
                    "lane_type": lane_type,
                    "participants": [p.value for p in participants],
                },
            )
        )
        return lease

    def close_lane(self, workflow_id: str) -> ActiveDialogueLease:
        lease = self._get_active_lease_or_raise(workflow_id)
        lease.closed_at = _now()
        self.storage.save_lease(lease)
        self.event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.LEASE_CLOSED,
                agent=AgentRole.PM,
                payload={
                    "lease_id": lease.id,
                    "lane_type": lease.lane_type,
                },
            )
        )
        return lease

    def update_lease_round(self, workflow_id: str) -> ActiveDialogueLease:
        lease = self._get_active_lease_or_raise(workflow_id)
        lease.round_count += 1
        self.storage.save_lease(lease)
        return lease

    def get_active_lane(self, workflow_id: str) -> ActiveDialogueLease | None:
        return self.storage.get_active_lease(workflow_id)

    # ------------------------------------------------------------------
    # Speaking guards (CHK-009)
    # ------------------------------------------------------------------

    def can_speak(self, workflow_id: str, agent: AgentRole) -> bool:
        if agent is AgentRole.PM:
            return True
        lease = self.storage.get_active_lease(workflow_id)
        if lease is None:
            return False
        return agent in lease.participants

    def assert_can_speak(self, workflow_id: str, agent: AgentRole) -> None:
        if not self.can_speak(workflow_id, agent):
            raise PermissionError(
                f"Agent {agent.value} is not permitted to speak in workflow "
                f"{workflow_id}. Only lease participants and PM may emit messages."
            )

    # ------------------------------------------------------------------
    # Task management (CHK-007)
    # ------------------------------------------------------------------

    def assign_task(self, task_id: str, agent: AgentRole) -> TaskNode:
        task = self.storage.get_task(task_id)
        if task is None:
            raise ValueError(f"Task {task_id} not found")
        task.assigned_to = agent
        self.storage.save_task(task)
        return task

    def update_task_status(self, task_id: str, status: TaskStatus) -> TaskNode:
        task = self.storage.get_task(task_id)
        if task is None:
            raise ValueError(f"Task {task_id} not found")
        previous_status = task.status
        task = transition_task(task, status)
        self.storage.save_task(task)
        self.event_log.append(
            create_event(
                workflow_id=task.workflow_id,
                event_type=EventType.TASK_STATUS_CHANGED,
                agent=AgentRole.PM,
                payload={
                    "task_id": task_id,
                    "from": previous_status.value,
                    "to": status.value,
                },
            )
        )
        return task

    # ------------------------------------------------------------------
    # Handoff (CHK-010)
    # ------------------------------------------------------------------

    def handoff_lane(
        self,
        workflow_id: str,
        next_lane_type: str,
        next_participants: list[AgentRole],
    ) -> ActiveDialogueLease:
        self.close_lane(workflow_id)
        return self.open_lane(workflow_id, next_lane_type, next_participants)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_workflow_or_raise(self, workflow_id: str) -> WorkflowRun:
        run = self.storage.get_workflow(workflow_id)
        if run is None:
            raise ValueError(f"Workflow {workflow_id} not found")
        return run

    def _get_active_lease_or_raise(self, workflow_id: str) -> ActiveDialogueLease:
        lease = self.storage.get_active_lease(workflow_id)
        if lease is None:
            raise ValueError(f"No active lease for workflow {workflow_id}")
        return lease
