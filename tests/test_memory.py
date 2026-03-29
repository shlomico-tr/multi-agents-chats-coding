"""Tests for agent memory system (CHK-026 through CHK-029)."""

import tempfile

import pytest

from app.core.memory import MemoryEntry, MemoryManager
from app.core.models import AgentRole
from app.core.storage import SQLiteStorage


@pytest.fixture
def storage(tmp_path):
    s = SQLiteStorage(str(tmp_path / "test.db"))
    yield s
    s.close()


@pytest.fixture
def mm(storage):
    return MemoryManager(storage)


WF = "wf-001"


# ── CHK-026: MemoryEntry dataclass ───────────────────────────────────

class TestMemoryEntry:
    def test_defaults(self):
        entry = MemoryEntry(
            workflow_id=WF, agent=AgentRole.DEV, content="hello", memory_type="lane"
        )
        assert entry.id  # uuid generated
        assert entry.lane_id is None
        assert entry.promoted is False
        assert entry.created_at is not None


# ── CHK-027: Lane and role memory ────────────────────────────────────

class TestLaneMemory:
    def test_add_lane_memory(self, mm):
        entry = mm.add_lane_memory(WF, AgentRole.DEV, "lane-1", "context for lane")
        assert entry.memory_type == "lane"
        assert entry.lane_id == "lane-1"
        assert entry.promoted is False

        mems = mm.get_memories(WF, memory_type="lane")
        assert len(mems) == 1
        assert mems[0].content == "context for lane"

    def test_summarize_lane_promotes_originals(self, mm):
        mm.add_lane_memory(WF, AgentRole.DEV, "lane-1", "msg 1")
        mm.add_lane_memory(WF, AgentRole.DEV, "lane-1", "msg 2")

        summary = mm.summarize_lane(WF, "lane-1", "Lane summary")
        assert summary.memory_type == "semantic"
        assert summary.promoted is True

        # Original lane memories should now be promoted
        lane_mems = mm.get_memories(WF, memory_type="lane")
        assert all(m.promoted for m in lane_mems)

    def test_summarize_lane_no_prior_memories(self, mm):
        """Summarize a lane with no prior entries defaults agent to PM."""
        summary = mm.summarize_lane(WF, "lane-x", "empty lane summary")
        assert summary.agent == AgentRole.PM


class TestRoleMemory:
    def test_add_role_memory(self, mm):
        entry = mm.add_role_memory(WF, AgentRole.ARCHITECT, "design decision A")
        assert entry.memory_type == "role"
        assert entry.agent == AgentRole.ARCHITECT

        mems = mm.get_memories(WF, agent=AgentRole.ARCHITECT, memory_type="role")
        assert len(mems) == 1


# ── CHK-028: Workflow memory and wakeup context ──────────────────────

class TestWorkflowMemory:
    def test_add_workflow_memory(self, mm):
        entry = mm.add_workflow_memory(WF, "project goal established")
        assert entry.memory_type == "workflow"

        mems = mm.get_memories(WF, memory_type="workflow")
        assert len(mems) == 1

    def test_get_wakeup_context(self, mm):
        mm.add_workflow_memory(WF, "workflow context")
        mm.add_role_memory(WF, AgentRole.DEV, "role note")
        mm.add_lane_memory(WF, AgentRole.DEV, "lane-1", "lane note")

        ctx = mm.get_wakeup_context(WF, AgentRole.DEV, lane_id="lane-1")

        assert "Developer" in ctx["identity"]
        assert ctx["workflow_summary"] == ["workflow context"]
        assert ctx["role_memory"] == ["role note"]
        assert ctx["lane_context"] == ["lane note"]

    def test_wakeup_context_without_lane(self, mm):
        mm.add_workflow_memory(WF, "wf mem")
        ctx = mm.get_wakeup_context(WF, AgentRole.QA)
        assert ctx["lane_context"] == []
        assert "Quality" in ctx["identity"]


# ── CHK-029: Promote and deduplication ───────────────────────────────

class TestPromoteMemory:
    def test_promote_memory(self, mm):
        entry = mm.add_role_memory(WF, AgentRole.DEV, "important fact")
        promoted = mm.promote_memory(entry.id)
        assert promoted is not None
        assert promoted.promoted is True

    def test_promote_nonexistent(self, mm):
        result = mm.promote_memory("no-such-id")
        assert result is None

    def test_deduplication_substring(self, mm):
        """If a promoted entry is a substring of the new one, still marks promoted."""
        e1 = mm.add_role_memory(WF, AgentRole.DEV, "important fact")
        mm.promote_memory(e1.id)

        e2 = mm.add_role_memory(WF, AgentRole.DEV, "important fact extended")
        result = mm.promote_memory(e2.id)
        assert result.promoted is True

    def test_deduplication_reverse_substring(self, mm):
        """If the new content is a substring of an existing promoted entry."""
        e1 = mm.add_role_memory(WF, AgentRole.DEV, "important fact extended")
        mm.promote_memory(e1.id)

        e2 = mm.add_role_memory(WF, AgentRole.DEV, "important fact")
        result = mm.promote_memory(e2.id)
        assert result.promoted is True


# ── Filtering ────────────────────────────────────────────────────────

class TestGetMemories:
    def test_filter_by_agent_and_type(self, mm):
        mm.add_role_memory(WF, AgentRole.DEV, "dev note")
        mm.add_role_memory(WF, AgentRole.QA, "qa note")
        mm.add_lane_memory(WF, AgentRole.DEV, "lane-1", "dev lane")

        dev_role = mm.get_memories(WF, agent=AgentRole.DEV, memory_type="role")
        assert len(dev_role) == 1
        assert dev_role[0].content == "dev note"

        all_dev = mm.get_memories(WF, agent=AgentRole.DEV)
        assert len(all_dev) == 2

    def test_filter_workflow_only(self, mm):
        mm.add_role_memory(WF, AgentRole.DEV, "a")
        mm.add_role_memory("other-wf", AgentRole.DEV, "b")

        mems = mm.get_memories(WF)
        assert all(m.workflow_id == WF for m in mems)
