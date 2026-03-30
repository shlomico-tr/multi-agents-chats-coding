"""Agent prompt builder — loads agent/skill definitions and builds stage-specific prompts."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from app.core.models import AgentRole, WorkflowStage

# ── Paths ────────────────────────────────────────────────────────────────

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_AGENTS_DIR = _PROJECT_ROOT / ".cursor" / "agents"
_SKILLS_DIR = _PROJECT_ROOT / ".cursor" / "skills"

# ── Agent config file names ──────────────────────────────────────────────

_AGENT_FILES: dict[AgentRole, str] = {
    AgentRole.DEVOPS: "devops-agent.md",
    AgentRole.PRODUCT: "product-agent.md",
    AgentRole.ARCHITECT: "architect-agent.md",
    AgentRole.PM: "pm-agent.md",
    AgentRole.DEV: "dev-agent.md",
    AgentRole.QA: "qa-agent.md",
}

# ── Stage -> prompt mapping ──────────────────────────────────────────────

STAGE_PROMPT_MAP: dict[WorkflowStage, dict] = {
    WorkflowStage.SCAFFOLD_IN_PROGRESS: {
        "agent": AgentRole.DEVOPS,
        "skill": "devops-scaffold",
        "action": "generate",
    },
    WorkflowStage.SDD_SETUP_IN_PROGRESS: {
        "agent": AgentRole.DEVOPS,
        "skill": "devops-sdd-setup",
        "action": "generate",
    },
    WorkflowStage.DISCOVERY_IN_PROGRESS: {
        "agent": AgentRole.ARCHITECT,
        "skill": "devops-discovery",
        "action": "generate",
    },
    WorkflowStage.SPEC_IN_PROGRESS: {
        "agent": AgentRole.PRODUCT,
        "skill": "product-spec-generation",
        "action": "generate",
    },
    WorkflowStage.SPEC_UNDER_REVIEW: {
        "agent": AgentRole.ARCHITECT,
        "skill": "architect-review-spec",
        "action": "review",
        "defender_agent": AgentRole.PRODUCT,
        "defender_skill": "product-defend-spec",
    },
    WorkflowStage.PLAN_IN_PROGRESS: {
        "agent": AgentRole.ARCHITECT,
        "skill": "architect-plan-generation",
        "action": "generate",
    },
    WorkflowStage.PLAN_UNDER_REVIEW: {
        "agent": AgentRole.DEV,
        "skill": "dev-review-plan",
        "action": "review",
        "defender_agent": AgentRole.ARCHITECT,
        "defender_skill": "architect-defend-plan",
    },
    WorkflowStage.TASKS_GENERATED: {
        "agent": AgentRole.PM,
        "skill": "pm-task-generation",
        "action": "generate",
    },
    WorkflowStage.TASKS_UNDER_REVIEW: {
        "agent": AgentRole.PRODUCT,
        "skill": "product-review-tasks",
        "action": "review",
        "extra_reviewers": [
            {"agent": AgentRole.ARCHITECT, "skill": "architect-review-tasks"},
            {"agent": AgentRole.DEV, "skill": "dev-review-tasks"},
        ],
    },
    WorkflowStage.EXECUTION_IN_PROGRESS: {
        "agent": AgentRole.DEV,
        "skill": "dev-implement-task",
        "action": "generate",
    },
    WorkflowStage.QUALITY_ASSURANCE: {
        "agent": AgentRole.QA,
        "skill": "qa-test-task",
        "action": "generate",
    },
}


# ── Loaders ──────────────────────────────────────────────────────────────


def _read_file(path: Path) -> str:
    """Read a file and return its contents, or empty string if missing."""
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError):
        return ""


def load_agent_config(role: AgentRole) -> str:
    """Load the full markdown content for an agent definition."""
    filename = _AGENT_FILES.get(role)
    if not filename:
        return ""
    return _read_file(_AGENTS_DIR / filename)


def load_skill_content(skill_name: str) -> str:
    """Load SKILL.md content for a given skill name."""
    return _read_file(_SKILLS_DIR / skill_name / "SKILL.md")


def load_all_skills() -> dict[str, str]:
    """Load all skill definitions, returning a map of skill_name -> content."""
    skills: dict[str, str] = {}
    if not _SKILLS_DIR.is_dir():
        return skills
    for entry in sorted(_SKILLS_DIR.iterdir()):
        skill_file = entry / "SKILL.md"
        if entry.is_dir() and skill_file.exists():
            skills[entry.name] = skill_file.read_text(encoding="utf-8")
    return skills


# ── Identity ─────────────────────────────────────────────────────────────


def get_agent_identity(role: AgentRole) -> str:
    """Return the agent's identity/personality prompt from its .md file.

    Extracts everything after the YAML frontmatter (after the closing ``---``).
    """
    raw = load_agent_config(role)
    if not raw:
        return f"You are the {role.value} agent."
    # Strip YAML frontmatter: content after second '---'
    parts = raw.split("---", 2)
    if len(parts) >= 3:
        return parts[2].strip()
    return raw.strip()


# ── Prompt builder ───────────────────────────────────────────────────────


class AgentPrompts:
    """Builds complete prompts by combining agent identity + skill instructions + context."""

    def __init__(self) -> None:
        self._agent_cache: dict[AgentRole, str] = {}
        self._skill_cache: dict[str, str] = {}

    def _get_identity(self, role: AgentRole) -> str:
        if role not in self._agent_cache:
            self._agent_cache[role] = get_agent_identity(role)
        return self._agent_cache[role]

    def _get_skill(self, skill_name: str) -> str:
        if skill_name not in self._skill_cache:
            self._skill_cache[skill_name] = load_skill_content(skill_name)
        return self._skill_cache[skill_name]

    def build_system_prompt(self, role: AgentRole, skill_name: str) -> str:
        """Build a system prompt combining agent identity and skill instructions."""
        identity = self._get_identity(role)
        skill = self._get_skill(skill_name)
        return f"{identity}\n\n---\n\n{skill}"

    def build_prompt(self, stage: WorkflowStage, context: dict) -> str:
        """Build a complete prompt for a given workflow stage.

        Args:
            stage: The current workflow stage.
            context: Dict that may contain:
                - workflow_id: str
                - description: str (project description)
                - artifact_content: str (spec/plan content)
                - conversation_history: list[dict]
                - task: dict (for execution stages)
                - qa_feedback: str (for fix cycles)

        Returns:
            Complete prompt string ready for LLM consumption.
        """
        mapping = STAGE_PROMPT_MAP.get(stage)
        if not mapping:
            return ""

        role: AgentRole = mapping["agent"]
        skill_name: str = mapping["skill"]

        system = self.build_system_prompt(role, skill_name)
        sections: list[str] = [system]

        # Inject context sections
        if context.get("description"):
            sections.append(f"## Project Description\n\n{context['description']}")

        if context.get("artifact_content"):
            sections.append(f"## Current Artifact\n\n{context['artifact_content']}")

        if context.get("task"):
            task = context["task"]
            sections.append(
                f"## Current Task\n\n"
                f"**Title**: {task.get('title', '')}\n\n"
                f"**Description**: {task.get('description', '')}"
            )

        if context.get("qa_feedback"):
            sections.append(f"## QA Feedback\n\n{context['qa_feedback']}")

        if context.get("conversation_history"):
            history_lines = []
            for msg in context["conversation_history"]:
                agent = msg.get("agent", "unknown")
                content = msg.get("content", "")
                history_lines.append(f"**{agent}**: {content}")
            sections.append(
                "## Conversation History\n\n" + "\n\n".join(history_lines)
            )

        return "\n\n".join(sections)

    def build_review_prompt(
        self,
        role: AgentRole,
        skill_name: str,
        context: dict,
    ) -> str:
        """Build a prompt for review/discussion callbacks.

        Similar to build_prompt but takes explicit role/skill instead of stage,
        used for defender and extra reviewer roles.
        """
        system = self.build_system_prompt(role, skill_name)
        sections: list[str] = [system]

        if context.get("artifact_content"):
            sections.append(f"## Current Artifact\n\n{context['artifact_content']}")

        if context.get("conversation_history"):
            history_lines = []
            for msg in context["conversation_history"]:
                agent = msg.get("agent", "unknown")
                content = msg.get("content", "")
                history_lines.append(f"**{agent}**: {content}")
            sections.append(
                "## Conversation History\n\n" + "\n\n".join(history_lines)
            )

        return "\n\n".join(sections)
