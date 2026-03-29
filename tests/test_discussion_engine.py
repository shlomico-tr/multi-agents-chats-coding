"""Tests for CHK-011/012: DiscussionEngine — paired and multi-agent reviews."""

import pytest

from app.core.discussion_engine import DiscussionEngine
from app.core.events import EventLog, EventType
from app.core.models import AgentRole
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
def engine(pm, storage, event_log):
    return DiscussionEngine(pm, storage, event_log, max_rounds=5)


class TestIsApproved:
    def test_approved_message(self):
        assert DiscussionEngine.is_approved("APPROVED — looks good") is True

    def test_approved_lowercase(self):
        assert DiscussionEngine.is_approved("approved with comments") is True

    def test_approved_mixed_case(self):
        assert DiscussionEngine.is_approved("Approved: no issues") is True

    def test_not_approved(self):
        assert DiscussionEngine.is_approved("needs changes") is False

    def test_empty_string(self):
        assert DiscussionEngine.is_approved("") is False

    def test_approved_only(self):
        assert DiscussionEngine.is_approved("APPROVED") is True


class TestPairedDiscussion:
    def test_immediate_approval(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "review", [AgentRole.ARCHITECT, AgentRole.PRODUCT])

        history = engine.run_paired_discussion(
            run.id,
            AgentRole.ARCHITECT,
            AgentRole.PRODUCT,
            reviewer_callback=lambda h: "APPROVED — great spec",
            defender_callback=lambda h: "Thanks!",
        )
        assert len(history) == 1  # only reviewer spoke
        assert history[0]["agent"] == "architect"
        assert "APPROVED" in history[0]["content"]

    def test_multi_round_then_approval(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "review", [AgentRole.ARCHITECT, AgentRole.PRODUCT])

        call_count = {"reviewer": 0}

        def reviewer_cb(h):
            call_count["reviewer"] += 1
            if call_count["reviewer"] >= 3:
                return "APPROVED — after revisions"
            return "Needs work on section 2"

        history = engine.run_paired_discussion(
            run.id,
            AgentRole.ARCHITECT,
            AgentRole.PRODUCT,
            reviewer_callback=reviewer_cb,
            defender_callback=lambda h: "Updated section 2",
        )
        # 2 full rounds (reviewer+defender) + 1 reviewer approval = 5 entries
        assert len(history) == 5
        assert DiscussionEngine.is_approved(history[-1]["content"])

    def test_max_rounds_reached(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "review", [AgentRole.ARCHITECT, AgentRole.PRODUCT])

        history = engine.run_paired_discussion(
            run.id,
            AgentRole.ARCHITECT,
            AgentRole.PRODUCT,
            reviewer_callback=lambda h: "Still not good enough",
            defender_callback=lambda h: "Here's my update",
        )
        # 5 rounds * 2 messages = 10 entries
        assert len(history) == 10

    def test_events_emitted(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "review", [AgentRole.ARCHITECT, AgentRole.PRODUCT])

        engine.run_paired_discussion(
            run.id,
            AgentRole.ARCHITECT,
            AgentRole.PRODUCT,
            reviewer_callback=lambda h: "APPROVED",
            defender_callback=lambda h: "ok",
        )
        msg_events = event_log.get_events_by_type(run.id, EventType.MESSAGE_EMITTED)
        assert len(msg_events) >= 1

    def test_history_has_round_and_timestamp(self, engine, pm):
        run = pm.create_workflow("W", "desc")
        pm.open_lane(run.id, "review", [AgentRole.ARCHITECT, AgentRole.PRODUCT])

        history = engine.run_paired_discussion(
            run.id,
            AgentRole.ARCHITECT,
            AgentRole.PRODUCT,
            reviewer_callback=lambda h: "APPROVED",
            defender_callback=lambda h: "ok",
        )
        assert history[0]["round"] == 1
        assert "timestamp" in history[0]


class TestMultiAgentReview:
    def test_all_approve_immediately(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")

        reviewers = [
            (AgentRole.ARCHITECT, lambda h: "APPROVED"),
            (AgentRole.QA, lambda h: "APPROVED"),
        ]
        history = engine.run_multi_agent_review(run.id, reviewers, max_rounds=5)
        assert len(history) == 2
        assert all(DiscussionEngine.is_approved(e["content"]) for e in history)

    def test_partial_approval_continues(self, engine, pm, event_log):
        run = pm.create_workflow("W", "desc")

        arch_calls = {"n": 0}

        def arch_cb(h):
            arch_calls["n"] += 1
            if arch_calls["n"] >= 2:
                return "APPROVED"
            return "Needs more detail"

        reviewers = [
            (AgentRole.ARCHITECT, arch_cb),
            (AgentRole.QA, lambda h: "APPROVED"),
        ]
        history = engine.run_multi_agent_review(run.id, reviewers, max_rounds=5)
        # Round 1: arch says no, qa says yes → continue
        # Round 2: arch says yes, qa says yes → stop
        assert len(history) == 4

    def test_max_rounds_no_consensus(self, engine, pm):
        run = pm.create_workflow("W", "desc")

        reviewers = [
            (AgentRole.ARCHITECT, lambda h: "Not good"),
            (AgentRole.QA, lambda h: "Missing tests"),
        ]
        history = engine.run_multi_agent_review(run.id, reviewers, max_rounds=3)
        assert len(history) == 6  # 3 rounds * 2 reviewers
