"""Tests for CHK-012: ApprovalService — request and resolve approval gates."""

import pytest

from app.core.approval import ApprovalService
from app.core.events import EventLog, EventType
from app.core.models import ApprovalStatus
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


@pytest.fixture
def approval_svc(storage, event_log):
    return ApprovalService(storage, event_log)


class TestApprovalService:
    def test_request_approval(self, approval_svc, pm, event_log):
        run = pm.create_workflow("W", "desc")
        gate = approval_svc.request_approval(run.id, "spec_review")

        assert gate.status == ApprovalStatus.PENDING
        assert gate.gate_type == "spec_review"
        assert gate.workflow_id == run.id

        events = event_log.get_events_by_type(run.id, EventType.APPROVAL_REQUESTED)
        assert len(events) == 1

    def test_resolve_approval_approved(self, approval_svc, pm, event_log):
        run = pm.create_workflow("W", "desc")
        gate = approval_svc.request_approval(run.id, "spec_review")

        resolved = approval_svc.resolve_approval(
            gate.id, approved=True, reviewer="architect", comment="LGTM"
        )
        assert resolved.status == ApprovalStatus.APPROVED
        assert resolved.reviewer == "architect"
        assert resolved.comment == "LGTM"

        events = event_log.get_events_by_type(run.id, EventType.APPROVAL_RESOLVED)
        assert len(events) == 1
        assert events[0].payload["approved"] is True

    def test_resolve_approval_rejected(self, approval_svc, pm, event_log):
        run = pm.create_workflow("W", "desc")
        gate = approval_svc.request_approval(run.id, "spec_review")

        resolved = approval_svc.resolve_approval(
            gate.id, approved=False, comment="Needs more detail"
        )
        assert resolved.status == ApprovalStatus.REJECTED

    def test_get_pending_approval(self, approval_svc, pm):
        run = pm.create_workflow("W", "desc")
        gate = approval_svc.request_approval(run.id, "spec_review")

        pending = approval_svc.get_pending_approval(run.id)
        assert pending is not None
        assert pending.id == gate.id

    def test_no_pending_after_resolve(self, approval_svc, pm):
        run = pm.create_workflow("W", "desc")
        gate = approval_svc.request_approval(run.id, "spec_review")
        approval_svc.resolve_approval(gate.id, approved=True)

        pending = approval_svc.get_pending_approval(run.id)
        assert pending is None

    def test_resolve_nonexistent_raises(self, approval_svc):
        with pytest.raises(ValueError, match="not found"):
            approval_svc.resolve_approval("nonexistent", approved=True)

    def test_rejected_spec_allows_rework(self, approval_svc, pm, event_log):
        """Exit criteria: rejected spec reopens the correct lane."""
        run = pm.create_workflow("W", "desc")

        # Request and reject spec approval
        gate = approval_svc.request_approval(run.id, "spec_review")
        approval_svc.resolve_approval(gate.id, approved=False, comment="Incomplete")

        # After rejection, PM can request a new approval (rework cycle)
        gate2 = approval_svc.request_approval(run.id, "spec_review")
        assert gate2.status == ApprovalStatus.PENDING
        assert gate2.id != gate.id

        # Can then approve the reworked version
        resolved = approval_svc.resolve_approval(gate2.id, approved=True)
        assert resolved.status == ApprovalStatus.APPROVED
