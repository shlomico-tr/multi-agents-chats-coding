"""CHK-043: Stale lease and phase detection tests.

Covers lease freshness checks, simulated time passage for stale detection,
and phase staleness via long-running active phases.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.events import EventLog
from app.core.models import (
    ActiveDialogueLease,
    AgentRole,
    PhaseRun,
    PhaseStatus,
    WorkflowRun,
    WorkflowStage,
    _now,
)
from app.core.pm_control import PMControlPlane
from app.core.storage import SQLiteStorage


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


# ── Stale detection helpers ───────────────────────────────────────────


STALE_LEASE_THRESHOLD = timedelta(minutes=30)
STALE_PHASE_THRESHOLD = timedelta(hours=2)


def is_lease_stale(lease: ActiveDialogueLease, threshold: timedelta = STALE_LEASE_THRESHOLD) -> bool:
    """Check if a lease has been open longer than the threshold without closing."""
    if lease.closed_at is not None:
        return False
    age = datetime.now(timezone.utc) - lease.opened_at
    return age > threshold


def is_phase_stale(phase: PhaseRun, threshold: timedelta = STALE_PHASE_THRESHOLD) -> bool:
    """Check if an active phase has been running longer than the threshold."""
    if phase.status != PhaseStatus.ACTIVE:
        return False
    if phase.started_at is None:
        return False
    age = datetime.now(timezone.utc) - phase.started_at
    return age > threshold


# ── Lease stale detection ────────────────────────────────────────────


class TestLeaseStaleDetection:
    def test_fresh_lease_not_stale(self, pm):
        """A newly created lease should not be stale."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "spec_review", [AgentRole.PRODUCT])
        assert not is_lease_stale(lease)

    def test_lease_becomes_stale_after_threshold(self, pm):
        """Simulate time passage by backdating opened_at."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "spec_review", [AgentRole.PRODUCT])

        # Backdate opened_at to simulate 1 hour ago
        lease.opened_at = datetime.now(timezone.utc) - timedelta(hours=1)
        assert is_lease_stale(lease)

    def test_closed_lease_never_stale(self, pm):
        """A closed lease should never report as stale, regardless of age."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "spec_review", [AgentRole.PRODUCT])
        lease.opened_at = datetime.now(timezone.utc) - timedelta(hours=2)
        pm.close_lane(wf.id)
        # Refetch to get closed_at set
        lease = pm.storage.get_leases(wf.id)[0]
        assert not is_lease_stale(lease)

    def test_lease_just_under_threshold_not_stale(self, pm):
        """Lease at 29 minutes should not be stale (threshold is 30)."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "lane", [AgentRole.DEV])
        lease.opened_at = datetime.now(timezone.utc) - timedelta(minutes=29)
        assert not is_lease_stale(lease)

    def test_lease_just_over_threshold_is_stale(self, pm):
        """Lease at 31 minutes should be stale."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "lane", [AgentRole.DEV])
        lease.opened_at = datetime.now(timezone.utc) - timedelta(minutes=31)
        assert is_lease_stale(lease)

    def test_custom_threshold(self, pm):
        """Verify custom threshold works."""
        wf = pm.create_workflow("W", "d")
        lease = pm.open_lane(wf.id, "lane", [AgentRole.DEV])
        lease.opened_at = datetime.now(timezone.utc) - timedelta(minutes=5)

        assert not is_lease_stale(lease, threshold=timedelta(minutes=10))
        assert is_lease_stale(lease, threshold=timedelta(minutes=3))


# ── Phase stale detection ────────────────────────────────────────────


class TestPhaseStaleDetection:
    def test_pending_phase_not_stale(self):
        """A pending phase is never stale."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0)
        assert not is_phase_stale(phase)

    def test_fresh_active_phase_not_stale(self):
        """An active phase that just started should not be stale."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0,
                         status=PhaseStatus.ACTIVE)
        phase.started_at = _now()
        assert not is_phase_stale(phase)

    def test_active_phase_becomes_stale(self):
        """An active phase running for 3 hours should be stale."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0,
                         status=PhaseStatus.ACTIVE)
        phase.started_at = datetime.now(timezone.utc) - timedelta(hours=3)
        assert is_phase_stale(phase)

    def test_completed_phase_not_stale(self):
        """A completed phase is never stale regardless of duration."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0,
                         status=PhaseStatus.COMPLETED)
        phase.started_at = datetime.now(timezone.utc) - timedelta(hours=10)
        assert not is_phase_stale(phase)

    def test_failed_phase_not_stale(self):
        """A failed phase is not stale."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0,
                         status=PhaseStatus.FAILED)
        phase.started_at = datetime.now(timezone.utc) - timedelta(hours=10)
        assert not is_phase_stale(phase)

    def test_active_phase_no_started_at_not_stale(self):
        """Active phase with no started_at should not be stale."""
        phase = PhaseRun(workflow_id="w", phase_title="P", phase_order=0,
                         status=PhaseStatus.ACTIVE)
        assert not is_phase_stale(phase)


# ── Storage-backed stale scan ────────────────────────────────────────


class TestStaleScan:
    def test_find_stale_leases_across_workflows(self, storage, pm):
        """Scan multiple workflows for stale leases."""
        wf1 = pm.create_workflow("W1", "d")
        wf2 = pm.create_workflow("W2", "d")

        # wf1: fresh lease
        fresh = pm.open_lane(wf1.id, "lane1", [AgentRole.DEV])

        # wf2: stale lease (backdated)
        stale = pm.open_lane(wf2.id, "lane2", [AgentRole.QA])
        stale.opened_at = datetime.now(timezone.utc) - timedelta(hours=1)
        storage.save_lease(stale)

        # Scan all active workflows for stale leases
        stale_leases = []
        for wf in storage.list_workflows():
            lease = storage.get_active_lease(wf.id)
            if lease and is_lease_stale(lease):
                stale_leases.append(lease)

        assert len(stale_leases) == 1
        assert stale_leases[0].workflow_id == wf2.id

    def test_find_stale_phases_across_workflows(self, storage, pm):
        """Scan for stale active phases."""
        wf = pm.create_workflow("W", "d")

        fresh = PhaseRun(workflow_id=wf.id, phase_title="Fresh", phase_order=0,
                         status=PhaseStatus.ACTIVE)
        fresh.started_at = _now()
        storage.save_phase(fresh)

        stale = PhaseRun(workflow_id=wf.id, phase_title="Stale", phase_order=1,
                         status=PhaseStatus.ACTIVE)
        stale.started_at = datetime.now(timezone.utc) - timedelta(hours=3)
        storage.save_phase(stale)

        phases = storage.get_phases(wf.id)
        stale_phases = [p for p in phases if is_phase_stale(p)]
        assert len(stale_phases) == 1
        assert stale_phases[0].phase_title == "Stale"
