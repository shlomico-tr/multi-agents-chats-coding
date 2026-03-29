"""CHK-012: Approval service — request and resolve approval gates."""

from __future__ import annotations

from app.core.events import EventLog, EventType, create_event
from app.core.models import ApprovalGate, ApprovalStatus, AgentRole, _now
from app.core.storage import SQLiteStorage


class ApprovalService:
    """Manages approval gates for workflow checkpoints."""

    def __init__(self, storage: SQLiteStorage, event_log: EventLog) -> None:
        self.storage = storage
        self.event_log = event_log

    def request_approval(
        self, workflow_id: str, gate_type: str
    ) -> ApprovalGate:
        gate = ApprovalGate(workflow_id=workflow_id, gate_type=gate_type)
        self.storage.save_approval(gate)
        self.event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.APPROVAL_REQUESTED,
                agent=AgentRole.PM,
                payload={
                    "approval_id": gate.id,
                    "gate_type": gate_type,
                },
            )
        )
        return gate

    def resolve_approval(
        self,
        approval_id: str,
        approved: bool,
        reviewer: str | None = None,
        comment: str | None = None,
    ) -> ApprovalGate:
        # Find the approval gate across all workflows
        gate = self._find_approval(approval_id)
        gate.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
        if reviewer is not None:
            gate.reviewer = reviewer
        if comment is not None:
            gate.comment = comment
        self.storage.save_approval(gate)
        self.event_log.append(
            create_event(
                workflow_id=gate.workflow_id,
                event_type=EventType.APPROVAL_RESOLVED,
                agent=AgentRole.PM,
                payload={
                    "approval_id": approval_id,
                    "approved": approved,
                    "reviewer": reviewer,
                    "comment": comment,
                },
            )
        )
        return gate

    def get_pending_approval(self, workflow_id: str) -> ApprovalGate | None:
        approvals = self.storage.get_approvals(workflow_id)
        pending = [a for a in approvals if a.status == ApprovalStatus.PENDING]
        return pending[-1] if pending else None

    def _find_approval(self, approval_id: str) -> ApprovalGate:
        """Search all workflows for a specific approval gate."""
        for wf in self.storage.list_workflows():
            for gate in self.storage.get_approvals(wf.id):
                if gate.id == approval_id:
                    return gate
        raise ValueError(f"Approval {approval_id} not found")
