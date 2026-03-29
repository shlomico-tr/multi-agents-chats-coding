"""Agent handler callbacks — connects LLM calls (Meridian proxy / Claude CLI) to workflow stages."""

from __future__ import annotations

import json
import logging
import uuid as _uuid
from dataclasses import dataclass, field
from typing import Callable

import time as _time

import httpx


class _RateLimitError(Exception):
    pass

from app.core.agent_prompts import AgentPrompts, STAGE_PROMPT_MAP
from app.core.cli_runner import CLIRunner, REVIEW_TOOLS
from app.core.memory import MemoryManager
from app.core.models import AgentRole, TaskNode, WorkflowStage
from app.core.traffic_store import TrafficStore

log = logging.getLogger("handlers")
meridian_log = logging.getLogger("meridian.traffic")

_REVIEW_FORMAT_INSTRUCTION = (
    "\n\nCRITICAL RULES FOR REVIEWING:\n"
    "1. Go through EVERY item in your review checklist — state PASS or FAIL for each with 1-2 sentences.\n"
    "2. If you find Critical or Major issues, start with 'NOT APPROVED' then list issues with severity.\n"
    "3. If only Minor issues exist that don't block implementation, you MAY approve: 'APPROVED' with notes.\n"
    "4. When ALL items genuinely pass, say 'APPROVED' with your checklist summary.\n"
    "5. Do NOT rubber-stamp — always show your checklist evaluation. But DO approve when the artifact is sound.\n"
    "6. Focus on real technical issues, not style nitpicks. If the project is simple, the review can be concise."
)

_REVIEW_REMINDER = (
    "\n\n[REMINDER: Start with APPROVED or NOT APPROVED as the very first word. "
    "Show your checklist evaluation. Approve when sound — reject only for Critical/Major issues.]"
)


@dataclass
class AgentHandlerConfig:
    """Configuration for agent handler connections."""

    meridian_url: str = "http://localhost:3456"
    meridian_model: str = "claude-sonnet-4-6"
    claude_cli_timeout: int = 300


class AgentHandlers:
    """Factory for stage-specific LLM callbacks used by the orchestrator.

    Meridian callbacks are used for text-generation / review stages.
    CLI callbacks are used for execution stages (dev implementation, QA testing).
    """

    def __init__(
        self,
        config: AgentHandlerConfig,
        prompts: AgentPrompts,
        cli_runner: CLIRunner,
        memory: MemoryManager,
        traffic_store: TrafficStore | None = None,
    ) -> None:
        self._config = config
        self._prompts = prompts
        self._cli = cli_runner
        self._memory = memory
        self._traffic = traffic_store or TrafficStore()
        self._on_thinking: Callable[[str | None, str | None, str | None], None] | None = None

    def set_on_thinking(self, cb: Callable[[str | None, str | None, str | None], None]) -> None:
        """Register callback(workflow_id, agent, step) fired when an LLM call starts.

        step is one of: None (legacy), "generating_prompt", "executing", "summarizing".
        """
        self._on_thinking = cb

    # ── Meridian HTTP helper (Anthropic SSE streaming) ──────────────

    def _call_meridian(
        self,
        system_prompt: str,
        messages: list[dict],
        max_retries: int = 3,
        *,
        workflow_id: str | None = None,
        agent: str | None = None,
        source: str = "meridian",
        group_id: str | None = None,
    ) -> str:
        """Send a messages request to the Meridian proxy (Anthropic API format).

        Handles SSE streaming responses and rate-limit retries.
        Traffic is recorded to the TrafficStore for UI inspection.
        """
        payload = {
            "model": self._config.meridian_model,
            "system": system_prompt,
            "messages": messages,
            "max_tokens": 4096,
        }
        log.info(f"Meridian call: model={self._config.meridian_model}, msgs={len(messages)}, system_len={len(system_prompt)}")

        _seq = getattr(self, "_call_seq", 0) + 1
        self._call_seq = _seq
        meridian_log.info(
            f"\n{'='*80}\n"
            f">>> MERIDIAN REQUEST #{_seq} [{agent or '?'}@{(workflow_id or '?')[:8]}]\n"
            f"{'='*80}\n"
            f"Model: {self._config.meridian_model}\n"
            f"--- SYSTEM PROMPT ({len(system_prompt)} chars) ---\n"
            f"{system_prompt}\n"
            f"--- MESSAGES ({len(messages)} items) ---\n"
            f"{json.dumps(messages, indent=2, ensure_ascii=False)}\n"
            f"{'='*80}"
        )

        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, None)
            except Exception:
                pass

        t_start = _time.monotonic()
        for attempt in range(1, max_retries + 1):
            try:
                content = self._stream_anthropic_sse(payload)
                duration_ms = int((_time.monotonic() - t_start) * 1000)
                log.info(f"Meridian response: {len(content)} chars, first 200: {content[:200]}")

                self._traffic.record(
                    workflow_id=workflow_id,
                    agent=agent,
                    model=self._config.meridian_model,
                    system_prompt=system_prompt,
                    messages=messages,
                    response=content,
                    duration_ms=duration_ms,
                    status="ok",
                    source=source,
                    group_id=group_id,
                )
                return content
            except _RateLimitError:
                wait = 10 * attempt
                log.warning(f"Rate limited (attempt {attempt}/{max_retries}), waiting {wait}s...")
                _time.sleep(wait)
            except Exception as e:
                duration_ms = int((_time.monotonic() - t_start) * 1000)
                log.error(f"Meridian call FAILED (attempt {attempt}): {e}")
                self._traffic.record(
                    workflow_id=workflow_id,
                    agent=agent,
                    model=self._config.meridian_model,
                    system_prompt=system_prompt,
                    messages=messages,
                    response="",
                    duration_ms=duration_ms,
                    status=f"error: {e}",
                    source=source,
                    group_id=group_id,
                )
                if attempt == max_retries:
                    raise
                _time.sleep(5)

        raise RuntimeError("Meridian call failed after all retries")

    def _stream_anthropic_sse(self, payload: dict) -> str:
        """Send request and collect SSE text deltas into a single string."""
        url = self._config.meridian_url.rstrip("/")
        if url.endswith("/v1"):
            url = url + "/messages"
        else:
            url = url + "/v1/messages"

        with httpx.stream(
            "POST",
            url,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": "x",
                "anthropic-version": "2023-06-01",
            },
            timeout=180.0,
        ) as response:
            if response.status_code == 429:
                raise _RateLimitError("Rate limited")
            response.raise_for_status()

            text_parts: list[str] = []
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                try:
                    data = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                if data.get("type") == "error":
                    err = data.get("error", {})
                    if err.get("type") == "rate_limit_error":
                        raise _RateLimitError(err.get("message", "Rate limited"))
                    raise RuntimeError(f"Anthropic error: {err}")

                if data.get("type") == "content_block_delta":
                    delta = data.get("delta", {})
                    if delta.get("type") == "text_delta":
                        text_parts.append(delta["text"])

            return "".join(text_parts)

    # ── Conversation history -> messages helper ──────────────────────

    @staticmethod
    def _history_to_messages(
        history: list[dict],
        current_role: AgentRole,
    ) -> list[dict]:
        """Convert workflow conversation history to OpenAI-style messages.

        Messages from the current role become 'assistant' messages;
        all others become 'user' messages.
        """
        messages: list[dict] = []
        for entry in history:
            role = "assistant" if entry.get("agent") == current_role.value else "user"
            messages.append({"role": role, "content": entry.get("content", "")})
        return messages

    # ── CLI helper ───────────────────────────────────────────────────

    def _call_cli(
        self,
        prompt: str,
        role: AgentRole,
        context_files: list[str] | None = None,
        *,
        tools_override: list[str] | None = None,
        workflow_id: str | None = None,
        agent: str | None = None,
        group_id: str | None = None,
    ) -> tuple[bool, str]:
        """Run a Claude CLI command and return (success, output).

        Args:
            prompt: Full prompt to pass to claude -p.
            role: Agent role (determines allowed tools).
            context_files: Optional files to include.
            tools_override: If provided, overrides the role's default tool list.
            workflow_id: For traffic recording.
            agent: For traffic recording.
            group_id: For linking to a 3-step chain.

        Returns:
            (success, output) tuple.
        """
        tools_used = tools_override or self._cli.allowed_tools.get(role, [])
        log.info(f"CLI call: role={role.value}, prompt_len={len(prompt)}, files={context_files}, tools={tools_used}")
        result = self._cli.run_claude(prompt, role, context_files, tools_override=tools_override)
        success = result["exit_code"] == 0
        output = result["stdout"] or result["stderr"] or "(no output)"
        log.info(f"CLI result: exit={result['exit_code']}, duration={result['duration_ms']}ms, output_len={len(output)}")
        if not success:
            log.warning(f"CLI FAILED: {output[:500]}")

        self._traffic.record(
            workflow_id=workflow_id,
            agent=agent,
            model="claude-code-cli",
            system_prompt=prompt,
            messages=[{"tools": tools_used, "role": role.value, "context_files": context_files or []}],
            response=output,
            duration_ms=result["duration_ms"],
            status="ok" if success else f"error: exit_code={result['exit_code']}",
            source="claude_code",
            group_id=group_id,
        )

        return success, output

    # ── 3-step flow: Meridian → Claude Code → Meridian ───────────────

    _PROMPT_GEN_SYSTEM = (
        "You are a prompt engineer. Your job is to take a task description and its full "
        "context, then write a precise, self-contained prompt for Claude Code — a CLI-based "
        "AI agent that can Read files, Write files, Edit files, and run Bash commands on the "
        "local codebase.\n\n"
        "Rules:\n"
        "1. Output ONLY the prompt text. No explanation, no meta-commentary.\n"
        "2. Embed all relevant context (specs, plans, messages) directly in the prompt so "
        "Claude Code can execute without external lookups.\n"
        "3. Be specific about what Claude Code should produce and in what format.\n"
        "4. If the task involves reviewing or analyzing, instruct Claude Code to read the "
        "relevant files and provide detailed findings."
    )

    _FORMAT_INSTRUCTIONS: dict[str, str] = {
        "markdown": (
            "Format your final response as clean, well-structured Markdown. "
            "Include all relevant sections with proper headings."
        ),
        "review": (
            "You MUST start your response with either APPROVED or NOT APPROVED as the very first word. "
            "Then provide your detailed checklist evaluation. "
            "Approve when sound — reject only for Critical/Major issues."
        ),
        "json": (
            "You MUST respond with ONLY a valid JSON array. No preamble, no explanation, "
            "no markdown fences. Just the raw JSON array starting with [ and ending with ]."
        ),
    }

    def _call_via_claude_code(
        self,
        system_prompt: str,
        messages: list[dict],
        role: AgentRole,
        *,
        workflow_id: str | None = None,
        agent: str | None = None,
        output_format: str = "markdown",
        context_files: list[str] | None = None,
        is_review: bool = False,
    ) -> str:
        """Execute the 3-step Meridian → Claude Code → Meridian flow.

        Step 1: Meridian generates a focused prompt for Claude Code.
        Step 2: Claude Code executes with tool access.
        Step 3: Meridian summarizes Claude Code's output.

        Args:
            system_prompt: Original agent system prompt (used for context and summarization).
            messages: Original message list (used as context for prompt generation).
            role: Agent role (determines CLI tool access).
            workflow_id: Workflow ID for tracing.
            agent: Agent name for tracing.
            output_format: "markdown", "review", or "json".
            context_files: Optional files to pass to Claude Code.
            is_review: If True, use read-only tools for Claude Code.
        """
        group_id = str(_uuid.uuid4())
        tools_override = REVIEW_TOOLS if is_review else None

        # ── Step 1: Meridian generates a prompt for Claude Code ──
        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, "generating_prompt")
            except Exception:
                pass

        context_parts = [f"## Agent Role & System Prompt\n\n{system_prompt}"]
        for msg in messages:
            context_parts.append(f"\n## {msg['role'].title()} Message\n\n{msg['content']}")

        format_note = self._FORMAT_INSTRUCTIONS.get(output_format, "")
        prompt_gen_messages = [{
            "role": "user",
            "content": (
                f"Write a prompt for Claude Code to accomplish the following task.\n\n"
                f"{''.join(context_parts)}\n\n"
                f"## Required Output Format\n\n{format_note}"
            ),
        }]

        claude_code_prompt = self._call_meridian(
            self._PROMPT_GEN_SYSTEM,
            prompt_gen_messages,
            workflow_id=workflow_id,
            agent=f"{agent}:prompt-gen",
            group_id=group_id,
        )
        log.info(f"[{agent}] Prompt generated for Claude Code: {len(claude_code_prompt)} chars")

        # ── Step 2: Claude Code executes ──
        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, "executing")
            except Exception:
                pass

        _success, claude_output = self._call_cli(
            claude_code_prompt,
            role,
            context_files,
            tools_override=tools_override,
            workflow_id=workflow_id,
            agent=f"{agent}:cli-exec",
            group_id=group_id,
        )
        log.info(f"[{agent}] Claude Code output: {len(claude_output)} chars, success={_success}")

        # ── Step 3: Meridian summarizes ──
        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, "summarizing")
            except Exception:
                pass

        summary_system = system_prompt
        format_instruction = self._FORMAT_INSTRUCTIONS.get(output_format, "")
        summary_messages = [{
            "role": "user",
            "content": (
                f"Claude Code was tasked with the following and produced the output below. "
                f"Synthesize this into your final response.\n\n"
                f"## Claude Code Output\n\n{claude_output}\n\n"
                f"## Required Format\n\n{format_instruction}"
            ),
        }]

        summary = self._call_meridian(
            summary_system,
            summary_messages,
            workflow_id=workflow_id,
            agent=f"{agent}:summary",
            group_id=group_id,
        )
        log.info(f"[{agent}] Summary: {len(summary)} chars")
        return summary

    # ── Spec generation (Product) ────────────────────────────────────

    def make_spec_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_spec_generation.

        Returns:
            Callback matching (workflow_id, description) -> spec_content.
        """

        def callback(wf_id: str, description: str) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.PRODUCT, "product-spec-generation"
            )
            wakeup = self._memory.get_wakeup_context(wf_id, AgentRole.PRODUCT)
            user_content = (
                f"Generate a complete specification for the following project.\n\n"
                f"## Project Description\n\n{description}"
            )
            if wakeup.get("workflow_summary"):
                user_content += (
                    f"\n\n## Workflow Context\n\n"
                    + "\n".join(wakeup["workflow_summary"])
                )
            messages = [{"role": "user", "content": user_content}]
            return self._call_via_claude_code(
                system, messages, AgentRole.PRODUCT,
                workflow_id=wf_id, agent="product",
                output_format="markdown",
            )

        return callback

    # ── Spec review (Architect reviewer) ─────────────────────────────

    def make_spec_reviewer(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for spec review — architect as reviewer.

        Returns:
            Callback matching (history) -> review_message.
        """

        def callback(history: list[dict]) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.ARCHITECT, "architect-review-spec"
            )
            system += _REVIEW_FORMAT_INSTRUCTION
            spec_content = self._get_artifact_content(workflow_id, "spec")
            messages = self._history_to_messages(history, AgentRole.ARCHITECT)
            if not messages:
                messages = [
                    {
                        "role": "user",
                        "content": (
                            f"Review the following specification against your full checklist. "
                            f"Go through EACH of these items and state PASS or FAIL with reasoning:\n"
                            f"1. Technical feasibility\n2. Scalability implications\n3. Performance constraints\n"
                            f"4. Data model implications\n5. API surface area\n6. Security considerations\n"
                            f"7. Infrastructure requirements\n8. Integration points\n"
                            f"9. Conflicting requirements\n10. Missing technical constraints\n\n"
                            f"## Specification\n\n{spec_content}"
                            + _REVIEW_REMINDER
                        ),
                    }
                ]
            else:
                messages[-1]["content"] += _REVIEW_REMINDER
            return self._call_via_claude_code(
                system, messages, AgentRole.ARCHITECT,
                workflow_id=workflow_id, agent="architect",
                output_format="review", is_review=True,
            )

        return callback

    # ── Spec defense (Product defender) ──────────────────────────────

    def make_spec_defender(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for spec review — product as defender.

        Returns:
            Callback matching (history) -> defense_message.
        """

        def callback(history: list[dict]) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.PRODUCT, "product-defend-spec"
            )
            messages = self._history_to_messages(history, AgentRole.PRODUCT)
            return self._call_via_claude_code(
                system, messages, AgentRole.PRODUCT,
                workflow_id=workflow_id, agent="product",
                output_format="markdown", is_review=True,
            )

        return callback

    # ── Plan generation (Architect) ──────────────────────────────────

    def make_plan_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_plan_generation.

        Returns:
            Callback matching (workflow_id, spec_content) -> plan_content.
        """

        def callback(wf_id: str, spec_content: str) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.ARCHITECT, "architect-plan-generation"
            )
            wakeup = self._memory.get_wakeup_context(wf_id, AgentRole.ARCHITECT)
            user_content = (
                f"Generate an implementation plan from the following specification.\n\n"
                f"## Specification\n\n{spec_content}"
            )
            if wakeup.get("role_memory"):
                user_content += (
                    f"\n\n## Prior Context\n\n"
                    + "\n".join(wakeup["role_memory"])
                )
            messages = [{"role": "user", "content": user_content}]
            return self._call_via_claude_code(
                system, messages, AgentRole.ARCHITECT,
                workflow_id=wf_id, agent="architect",
                output_format="markdown",
            )

        return callback

    # ── Plan review (Dev reviewer) ───────────────────────────────────

    def make_plan_reviewer(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for plan review — dev as reviewer.

        Returns:
            Callback matching (history) -> review_message.
        """

        def callback(history: list[dict]) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.DEV, "dev-review-plan"
            )
            system += _REVIEW_FORMAT_INSTRUCTION
            plan_content = self._get_artifact_content(workflow_id, "plan")
            messages = self._history_to_messages(history, AgentRole.DEV)
            if not messages:
                messages = [
                    {
                        "role": "user",
                        "content": (
                            f"Review the following implementation plan against your full checklist. "
                            f"Go through EACH of these items and state PASS or FAIL with reasoning:\n"
                            f"1. Implementability\n2. Unclear requirements\n3. Missing edge cases\n"
                            f"4. Unrealistic estimates\n5. Developer experience\n6. Testing strategy\n"
                            f"7. Local development\n8. Dependencies\n9. Migration path\n\n"
                            f"## Implementation Plan\n\n{plan_content}"
                            + _REVIEW_REMINDER
                        ),
                    }
                ]
            else:
                messages[-1]["content"] += _REVIEW_REMINDER
            return self._call_via_claude_code(
                system, messages, AgentRole.DEV,
                workflow_id=workflow_id, agent="dev",
                output_format="review", is_review=True,
            )

        return callback

    # ── Plan defense (Architect defender) ────────────────────────────

    def make_plan_defender(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for plan review — architect as defender.

        Returns:
            Callback matching (history) -> defense_message.
        """

        def callback(history: list[dict]) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.ARCHITECT, "architect-defend-plan"
            )
            messages = self._history_to_messages(history, AgentRole.ARCHITECT)
            return self._call_via_claude_code(
                system, messages, AgentRole.ARCHITECT,
                workflow_id=workflow_id, agent="architect",
                output_format="markdown", is_review=True,
            )

        return callback

    # ── Task generation (PM) ─────────────────────────────────────────

    def make_task_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_task_generation.

        Returns:
            Callback matching (workflow_id, plan_content) -> JSON task string.
        """

        def callback(wf_id: str, plan_content: str) -> str:
            system = self._prompts.build_system_prompt(
                AgentRole.PM, "pm-task-generation"
            )
            system += (
                "\n\nCRITICAL: You must respond with ONLY a JSON array. No preamble, no explanation, no markdown fences. "
                "Just the raw JSON array starting with [ and ending with ]."
            )
            user_content = (
                f"Break the following implementation plan into phased task definitions.\n"
                f'Output ONLY a valid JSON array. Each element must have: "phase" (string), "phase_order" (int), '
                f'and "tasks" (array of objects with "title", "description", "assigned_to" fields). '
                f'Valid assigned_to values: "dev", "qa".\n\n'
                f"## Plan\n\n{plan_content}"
            )
            messages = [{"role": "user", "content": user_content}]
            return self._call_via_claude_code(
                system, messages, AgentRole.PM,
                workflow_id=wf_id, agent="pm",
                output_format="json",
            )

        return callback

    # ── Task review (Product, Architect, Dev) ────────────────────────

    def make_task_reviewers(
        self, workflow_id: str
    ) -> tuple[
        Callable[[list[dict]], str],
        Callable[[list[dict]], str],
        Callable[[list[dict]], str],
    ]:
        """Create three callbacks for run_task_review.

        Returns:
            (product_callback, architect_callback, dev_callback)
        """

        def _make_reviewer(role: AgentRole, skill: str) -> Callable[[list[dict]], str]:
            def callback(history: list[dict]) -> str:
                system = self._prompts.build_system_prompt(role, skill)
                system += _REVIEW_FORMAT_INSTRUCTION
                tasks_content = self._get_artifact_content(workflow_id, "tasks")
                spec_content = self._get_artifact_content(workflow_id, "spec")
                messages = self._history_to_messages(history, role)
                if not messages:
                    messages = [
                        {
                            "role": "user",
                            "content": (
                                f"Review the following task breakdown against your role-specific checklist. "
                                f"Verify every spec requirement maps to at least one task. "
                                f"Check task ordering, dependencies, and completeness.\n\n"
                                f"## Task Breakdown\n\n{tasks_content}\n\n"
                                f"## Specification (for cross-reference)\n\n{(spec_content or '')[:1500]}"
                                + _REVIEW_REMINDER
                            ),
                        }
                    ]
                else:
                    messages[-1]["content"] += _REVIEW_REMINDER
                return self._call_via_claude_code(
                    system, messages, role,
                    workflow_id=workflow_id, agent=role.value,
                    output_format="review", is_review=True,
                )

            return callback

        return (
            _make_reviewer(AgentRole.PRODUCT, "product-review-tasks"),
            _make_reviewer(AgentRole.ARCHITECT, "architect-review-tasks"),
            _make_reviewer(AgentRole.DEV, "dev-review-tasks"),
        )

    # ── Dev implementation (Claude CLI) ──────────────────────────────

    def make_dev_implementer(
        self, workflow_id: str
    ) -> Callable[[str, TaskNode, str], tuple[bool, str]]:
        """Create callback for dev implementation via Claude CLI.

        Returns:
            Callback matching (workflow_id, task, artifacts_dir) -> (success, output).
        """

        def callback(
            wf_id: str, task: TaskNode, artifacts_dir: str
        ) -> tuple[bool, str]:
            skill = self._prompts._get_skill("dev-implement-task")
            spec_content = self._get_artifact_content(wf_id, "spec")
            plan_content = self._get_artifact_content(wf_id, "plan")

            prompt = (
                f"{skill}\n\n"
                f"## Task\n\n"
                f"**Title**: {task.title}\n"
                f"**Description**: {task.description}\n\n"
                f"## Specification (first 2000 chars)\n\n"
                f"{(spec_content or '')[:2000]}\n\n"
                f"## Plan (first 2000 chars)\n\n"
                f"{(plan_content or '')[:2000]}"
            )

            import os
            context_files = []
            if artifacts_dir and os.path.isfile(artifacts_dir):
                context_files.append(artifacts_dir)

            return self._call_cli(
                prompt, AgentRole.DEV, context_files or None,
                workflow_id=wf_id, agent="dev",
            )

        return callback

    # ── QA testing (Claude CLI) ──────────────────────────────────────

    def make_qa_tester(
        self, workflow_id: str
    ) -> Callable[[str, TaskNode, str], tuple[bool, str]]:
        """Create callback for QA testing via Claude CLI.

        Returns:
            Callback matching (workflow_id, task, dev_output) -> (passed, feedback).
        """

        def callback(
            wf_id: str, task: TaskNode, dev_output: str
        ) -> tuple[bool, str]:
            skill = self._prompts._get_skill("qa-test-task")

            prompt = (
                f"{skill}\n\n"
                f"## Task Under Test\n\n"
                f"**Title**: {task.title}\n"
                f"**Description**: {task.description}\n\n"
                f"## Dev Implementation Output\n\n{dev_output}"
            )

            success, output = self._call_cli(
                prompt, AgentRole.QA,
                workflow_id=wf_id, agent="qa",
            )
            passed = "FAIL" not in output.upper() and "PASS" in output.upper()
            return passed, output

        return callback

    # ── Dev bug fix (Claude CLI) ─────────────────────────────────────

    def make_dev_fixer(
        self, workflow_id: str
    ) -> Callable[[str, TaskNode, str], tuple[bool, str]]:
        """Create callback for dev bug fix via Claude CLI.

        Returns:
            Callback matching (workflow_id, task, qa_feedback) -> (success, output).
        """

        def callback(
            wf_id: str, task: TaskNode, qa_feedback: str
        ) -> tuple[bool, str]:
            skill = self._prompts._get_skill("dev-fix-bug")

            prompt = (
                f"{skill}\n\n"
                f"## Task\n\n"
                f"**Title**: {task.title}\n"
                f"**Description**: {task.description}\n\n"
                f"## QA Bug Report\n\n{qa_feedback}"
            )

            return self._call_cli(
                prompt, AgentRole.DEV,
                workflow_id=wf_id, agent="dev",
            )

        return callback

    # ── Finalization callbacks (Product + QA signoff) ───────────────

    def make_final_qa_callback(
        self, workflow_id: str
    ) -> Callable[[str, list, str], bool]:
        """Create callback for final QA pass over entire workflow."""

        def callback(wf_id: str, all_tasks: list, artifacts_dir: str) -> bool:
            spec_content = self._get_artifact_content(wf_id, "spec")
            task_summary = "\n".join(
                f"- {t.title}: status={t.status.value}, fix_attempts={t.fix_attempts}"
                for t in all_tasks
            )
            system = (
                "You are a QA engineer doing a final quality review of the entire workflow. "
                "Check that all tasks passed and the implementation meets the spec."
            )
            messages = [{
                "role": "user",
                "content": (
                    f"## Final QA Review\n\n"
                    f"Review whether all tasks passed and implementation meets requirements.\n\n"
                    f"### Task Summary\n{task_summary}\n\n"
                    f"### Specification (first 1500 chars)\n{(spec_content or '')[:1500]}\n\n"
                    f"Respond with PASS or FAIL as the first word, followed by your assessment."
                ),
            }]
            response = self._call_via_claude_code(
                system, messages, AgentRole.QA,
                workflow_id=wf_id, agent="qa",
                output_format="review", is_review=True,
            )
            return "FAIL" not in response.upper()[:20]

        return callback

    def make_product_signoff(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for Product final signoff."""

        def callback(history: list[dict]) -> str:
            spec_content = self._get_artifact_content(workflow_id, "spec")
            system = self._prompts.build_system_prompt(AgentRole.PRODUCT, "product-spec-generation")
            system += (
                "\n\nYou are doing final product signoff. Review that all spec requirements "
                "are met by the implementation. Start with APPROVED or NOT APPROVED."
            )
            messages = self._history_to_messages(history, AgentRole.PRODUCT)
            if not messages:
                messages = [{
                    "role": "user",
                    "content": (
                        f"All tasks completed. Review the implementation against the spec "
                        f"and provide final product signoff.\n\n"
                        f"## Specification\n\n{(spec_content or '')[:2000]}\n\n"
                        + _REVIEW_REMINDER
                    ),
                }]
            else:
                messages[-1]["content"] += _REVIEW_REMINDER
            return self._call_via_claude_code(
                system, messages, AgentRole.PRODUCT,
                workflow_id=workflow_id, agent="product",
                output_format="review", is_review=True,
            )

        return callback

    def make_qa_signoff(
        self, workflow_id: str
    ) -> Callable[[list[dict]], str]:
        """Create callback for QA final signoff."""

        def callback(history: list[dict]) -> str:
            system = (
                "You are a QA engineer confirming the workflow passed all quality checks. "
                "Respond to the Product agent's assessment."
            )
            messages = self._history_to_messages(history, AgentRole.QA)
            if not messages:
                messages = [{"role": "user", "content": "Provide your QA signoff assessment."}]
            return self._call_via_claude_code(
                system, messages, AgentRole.QA,
                workflow_id=workflow_id, agent="qa",
                output_format="review", is_review=True,
            )

        return callback

    # ── Artifact content helper ──────────────────────────────────────

    def _get_artifact_content(self, workflow_id: str, artifact_type: str) -> str:
        """Read an artifact's content from storage.

        Uses ArtifactManager path convention: artifacts/{workflow_id}/{type}.md
        """
        from app.core.models import ArtifactType
        from app.core.artifacts import ArtifactManager

        # Map string to ArtifactType enum
        type_map = {
            "spec": ArtifactType.SPEC,
            "plan": ArtifactType.PLAN,
            "tasks": ArtifactType.TASKS,
        }
        atype = type_map.get(artifact_type)
        if not atype:
            return ""

        path = f"artifacts/{workflow_id}/{artifact_type}.md"
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except (FileNotFoundError, OSError):
            return ""
