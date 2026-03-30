"""Core domain models for the multi-agent workflow system."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4


def new_id() -> str:
    return str(uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── Enums ──────────────────────────────────────────────────────────────


class AgentRole(str, Enum):
    DEVOPS = "devops"
    PRODUCT = "product"
    ARCHITECT = "architect"
    PM = "pm"
    DEV = "dev"
    QA = "qa"


class WorkflowStage(str, Enum):
    SCAFFOLD_IN_PROGRESS = "scaffold_in_progress"
    SDD_SETUP_IN_PROGRESS = "sdd_setup_in_progress"
    DISCOVERY_IN_PROGRESS = "discovery_in_progress"
    SPEC_IN_PROGRESS = "spec_in_progress"
    SPEC_UNDER_REVIEW = "spec_under_review"
    PLAN_IN_PROGRESS = "plan_in_progress"
    PLAN_UNDER_REVIEW = "plan_under_review"
    TASKS_GENERATED = "tasks_generated"
    TASKS_UNDER_REVIEW = "tasks_under_review"
    EXECUTION_IN_PROGRESS = "execution_in_progress"
    QUALITY_ASSURANCE = "quality_assurance"
    FINALIZATION = "finalization"
    DONE = "done"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"


class PhaseStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    READY_FOR_QA = "ready_for_qa"
    PASSED = "passed"
    QA_FAILED = "qa_failed"
    BLOCKED = "blocked"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ArtifactType(str, Enum):
    SPEC = "spec"
    PLAN = "plan"
    TASKS = "tasks"
    TEST_DESIGN = "test_design"
    IMPLEMENTATION = "implementation"


# ── Dataclasses ────────────────────────────────────────────────────────


@dataclass
class WorkflowRun:
    title: str
    description: str
    id: str = field(default_factory=new_id)
    stage: WorkflowStage = WorkflowStage.DISCOVERY_IN_PROGRESS
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


@dataclass
class PhaseRun:
    workflow_id: str
    phase_title: str
    phase_order: int
    id: str = field(default_factory=new_id)
    status: PhaseStatus = PhaseStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class TaskNode:
    phase_id: str
    workflow_id: str
    title: str
    description: str
    assigned_to: AgentRole
    id: str = field(default_factory=new_id)
    status: TaskStatus = TaskStatus.PENDING
    fix_attempts: int = 0
    output: Optional[str] = None


@dataclass
class ApprovalGate:
    workflow_id: str
    gate_type: str
    id: str = field(default_factory=new_id)
    status: ApprovalStatus = ApprovalStatus.PENDING
    reviewer: Optional[str] = None
    comment: Optional[str] = None
    created_at: datetime = field(default_factory=_now)


@dataclass
class ActiveDialogueLease:
    workflow_id: str
    lane_type: str
    participants: list[AgentRole] = field(default_factory=list)
    id: str = field(default_factory=new_id)
    opened_at: datetime = field(default_factory=_now)
    closed_at: Optional[datetime] = None
    round_count: int = 0


@dataclass
class ArtifactRecord:
    workflow_id: str
    artifact_type: ArtifactType
    file_path: str
    id: str = field(default_factory=new_id)
    version: int = 1
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
