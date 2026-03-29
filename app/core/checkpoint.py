"""Checkpoint snapshots and restore/resume logic (CHK-005, CHK-006)."""

from __future__ import annotations

from app.core.models import WorkflowRun, WorkflowStage
from app.core.storage import SQLiteStorage


class CheckpointManager:
    """Captures workflow snapshots and resumes active workflows on startup."""

    def __init__(self, storage: SQLiteStorage) -> None:
        self._storage = storage

    def capture(self, workflow_id: str) -> dict:
        """Read current workflow state and serialize into a snapshot dict."""
        workflow = self._storage.get_workflow(workflow_id)
        if workflow is None:
            raise ValueError(f"Workflow {workflow_id} not found")

        phases = self._storage.get_phases(workflow_id)
        tasks = self._storage.get_tasks_by_workflow(workflow_id)
        lease = self._storage.get_active_lease(workflow_id)
        events = self._storage.get_events(workflow_id)

        latest_event_ts = events[-1].timestamp.isoformat() if events else None

        snapshot = {
            "workflow": {
                "id": workflow.id,
                "title": workflow.title,
                "stage": workflow.stage.value,
            },
            "phases": [
                {
                    "id": p.id,
                    "phase_title": p.phase_title,
                    "phase_order": p.phase_order,
                    "status": p.status.value,
                }
                for p in phases
            ],
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "status": t.status.value,
                    "assigned_to": t.assigned_to.value,
                    "phase_id": t.phase_id,
                }
                for t in tasks
            ],
            "lease": None,
            "latest_event_timestamp": latest_event_ts,
        }

        if lease:
            snapshot["lease"] = {
                "id": lease.id,
                "lane_type": lease.lane_type,
                "participants": [p.value for p in lease.participants],
                "round_count": lease.round_count,
            }

        # Persist the checkpoint
        self._storage.save_checkpoint(workflow_id, workflow.stage, snapshot)

        return snapshot

    def restore(self, workflow_id: str) -> dict | None:
        """Load the latest checkpoint snapshot for a workflow."""
        cp = self._storage.get_latest_checkpoint(workflow_id)
        if cp is None:
            return None
        return cp["snapshot"]

    def resume_active_workflows(self) -> list[WorkflowRun]:
        """Return all workflows NOT in terminal states (done, cancelled, blocked)."""
        return self._storage.get_active_workflows()
