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

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.core.storage import SQLiteStorage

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
        storage: "SQLiteStorage | None" = None,
    ) -> None:
        self._config = config
        self._prompts = prompts
        self._cli = cli_runner
        self._memory = memory
        self._traffic = traffic_store or TrafficStore()
        self._storage = storage
        self._on_thinking: Callable[[str | None, str | None, str | None], None] | None = None

    def set_on_thinking(self, cb: Callable[[str | None, str | None, str | None], None]) -> None:
        """Register callback(workflow_id, agent, step) fired when an LLM call starts.

        step is one of: None (legacy), "generating_prompt", "executing", "summarizing".
        """
        self._on_thinking = cb

    # ── Meridian HTTP helper (Anthropic SSE streaming) ──────────────

    def _is_meridian_reachable(self) -> bool:
        """Quick connectivity check to the Meridian LLM proxy."""
        url = self._config.meridian_url.rstrip("/")
        try:
            resp = httpx.get(f"{url}/v1/models", timeout=3.0)
            return resp.status_code < 500
        except Exception:
            return False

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

    def _get_clone_path(self, workflow_id: str | None) -> str | None:
        """Retrieve the clone_path from workflow context if available."""
        if self._storage and workflow_id:
            return self._storage.get_workflow_context(workflow_id, "clone_path") or None
        return None

    @staticmethod
    def _ensure_mcp_config(directory: str) -> None:
        """Register MCP servers for the target directory in ~/.claude.json."""
        import json
        from pathlib import Path

        claude_json = Path.home() / ".claude.json"
        mcp_servers = {
            "user-port-eu": {
                "type": "http",
                "url": "https://mcp.port.io/v1",
            },
            "user-api-discovery": {
                "type": "http",
                "url": "http://int-etoro-services-mcp.dev.local/",
            },
            "user-infra-nugets": {
                "type": "http",
                "url": "http://int-etoro-infrastructure-nugets-mcp.dev.local/",
            },
        }
        mcp_perms = [
            "mcp__user-port-eu__*",
            "mcp__user-api-discovery__*",
            "mcp__user-infra-nugets__*",
        ]

        data: dict = {}
        if claude_json.exists():
            try:
                data = json.loads(claude_json.read_text())
            except (json.JSONDecodeError, OSError):
                pass

        projects = data.setdefault("projects", {})
        proj = projects.setdefault(directory, {})
        proj.setdefault("mcpServers", {}).update(mcp_servers)
        proj.setdefault("hasTrustDialogAccepted", True)

        allowed = proj.setdefault("allowedTools", [])
        for perm in mcp_perms:
            if perm not in allowed:
                allowed.append(perm)

        claude_json.write_text(json.dumps(data, indent=2) + "\n")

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
        cwd: str | None = None,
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
            cwd: If provided, run claude in this directory.

        Returns:
            (success, output) tuple.
        """
        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, "executing")
            except Exception:
                pass

        tools_used = tools_override or self._cli.allowed_tools.get(role, [])
        log.info(f"CLI call: role={role.value}, prompt_len={len(prompt)}, files={context_files}, tools={tools_used}, cwd={cwd}")
        result = self._cli.run_claude(prompt, role, context_files, tools_override=tools_override, cwd=cwd)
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
        cwd: str | None = None,
    ) -> str:
        """Execute the 3-step Meridian->Claude Code->Meridian flow, with CLI-only fallback.

        When Meridian is reachable:
            Step 1: Meridian generates a focused prompt for Claude Code.
            Step 2: Claude Code executes with tool access.
            Step 3: Meridian summarizes Claude Code's output.
        When Meridian is unreachable:
            Runs Claude CLI directly with the full context as a single call.
        """
        group_id = str(_uuid.uuid4())
        tools_override = REVIEW_TOOLS if is_review else None
        meridian_up = self._is_meridian_reachable()

        if not meridian_up:
            log.warning(f"[{agent}] Meridian unreachable — falling back to CLI-only mode")
            return self._call_cli_only_fallback(
                system_prompt, messages, role,
                workflow_id=workflow_id, agent=agent,
                output_format=output_format, context_files=context_files,
                tools_override=tools_override, group_id=group_id, cwd=cwd,
            )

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

        try:
            claude_code_prompt = self._call_meridian(
                self._PROMPT_GEN_SYSTEM,
                prompt_gen_messages,
                workflow_id=workflow_id,
                agent=f"{agent}:prompt-gen",
                group_id=group_id,
            )
        except Exception as e:
            log.warning(f"[{agent}] Meridian step-1 failed ({e}), falling back to CLI-only")
            return self._call_cli_only_fallback(
                system_prompt, messages, role,
                workflow_id=workflow_id, agent=agent,
                output_format=output_format, context_files=context_files,
                tools_override=tools_override, group_id=group_id, cwd=cwd,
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
            cwd=cwd,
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

        try:
            summary = self._call_meridian(
                summary_system,
                summary_messages,
                workflow_id=workflow_id,
                agent=f"{agent}:summary",
                group_id=group_id,
            )
            log.info(f"[{agent}] Summary: {len(summary)} chars")
            return summary
        except Exception as e:
            log.warning(f"[{agent}] Meridian step-3 failed ({e}), returning raw CLI output")
            return claude_output

    def _call_cli_only_fallback(
        self,
        system_prompt: str,
        messages: list[dict],
        role: AgentRole,
        *,
        workflow_id: str | None = None,
        agent: str | None = None,
        output_format: str = "markdown",
        context_files: list[str] | None = None,
        tools_override: list[str] | None = None,
        group_id: str | None = None,
        cwd: str | None = None,
    ) -> str:
        """Fallback: run Claude CLI directly with the full context (no Meridian)."""
        if self._on_thinking:
            try:
                self._on_thinking(workflow_id, agent, "executing")
            except Exception:
                pass

        format_note = self._FORMAT_INSTRUCTIONS.get(output_format, "")
        conversation = "\n\n".join(
            f"[{m['role'].upper()}]: {m['content']}" for m in messages
        )
        prompt = (
            f"{system_prompt}\n\n"
            f"## Conversation\n\n{conversation}\n\n"
            f"## Output Instructions\n\n{format_note}"
        )

        _success, output = self._call_cli(
            prompt, role, context_files,
            tools_override=tools_override,
            workflow_id=workflow_id,
            agent=f"{agent}:cli-fallback",
            group_id=group_id,
            cwd=cwd,
        )
        log.info(f"[{agent}] CLI-only fallback output: {len(output)} chars, success={_success}")
        return output

    # ── DevOps: Scaffold (Claude CLI) ──────────────────────────────

    def make_scaffold_handler(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for AKS scaffold via Claude CLI.

        Returns:
            Callback matching (workflow_id, description) -> scaffold output (JSON with clonePath etc.).
        """

        def callback(wf_id: str, description: str) -> str:
            skill = self._prompts._get_skill("devops-scaffold")
            prompt = (
                f"{skill}\n\n"
                f"## Project Description\n\n{description}\n\n"
                f"Execute the scaffold stage now. Parse the service parameters from the "
                f"description above and run the scaffold-aks-service skill as instructed. "
                f"Return a JSON object with repoName, clonePath, pascalName, dllName, team, "
                f"and featureDescription."
            )
            _success, output = self._call_cli(
                prompt, AgentRole.DEVOPS, None,
                workflow_id=wf_id, agent="devops:scaffold",
            )
            return output

        return callback

    # ── DevOps: SDD Setup (Claude CLI) ───────────────────────────────

    def make_sdd_setup_handler(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for SDD template overlay via Claude CLI.

        Returns:
            Callback matching (workflow_id, scaffold_output) -> sdd setup output.
        """

        def callback(wf_id: str, scaffold_output: str) -> str:
            clone_path = self._get_clone_path(wf_id)
            skill = self._prompts._get_skill("devops-sdd-setup")
            prompt = (
                f"{skill}\n\n"
                f"## Scaffold Output\n\n{scaffold_output}\n\n"
                f"Execute the SDD setup stage now. Use the clonePath, team, and pascalName "
                f"from the scaffold output above. Overlay the SDD template, run team selection, "
                f"rename the service, verify the build, and commit."
            )
            _success, output = self._call_cli(
                prompt, AgentRole.DEVOPS, None,
                workflow_id=wf_id, agent="devops:sdd-setup",
                cwd=clone_path,
            )
            return output

        return callback

    # ── DevOps: API Discovery (Claude CLI) ───────────────────────────

    def make_discovery_handler(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for API discovery via Claude CLI (Architect agent).

        Returns:
            Callback matching (workflow_id, context_so_far) -> discovery output.
        """

        def callback(wf_id: str, context_so_far: str) -> str:
            clone_path = self._get_clone_path(wf_id)
            if clone_path:
                self._ensure_mcp_config(clone_path)
            skill = self._prompts._get_skill("devops-discovery")
            prompt = (
                f"{skill}\n\n"
                f"## Context from Previous Stages\n\n{context_so_far}\n\n"
                f"Execute the API discovery stage now. Use the MCP tools available to you "
                f"(port-eu, api-discovery) to research existing APIs and endpoints. "
                f"Write discovery-context.md with the findings. Return the discovery findings."
            )
            _success, output = self._call_cli(
                prompt, AgentRole.ARCHITECT, None,
                workflow_id=wf_id, agent="architect:discovery",
                cwd=clone_path,
            )
            return output

        return callback

    # ── Spec generation (Product) ────────────────────────────────────

    def make_spec_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_spec_generation.

        When clone_path exists (SDD project), runs speckit.specify + speckit.clarify
        via Claude CLI directly in the project directory.
        Otherwise falls back to the standard Meridian 3-step flow.

        Returns:
            Callback matching (workflow_id, description) -> spec_content.
        """

        def callback(wf_id: str, description: str) -> str:
            clone_path = self._get_clone_path(wf_id)

            if clone_path:
                # SDD mode: run speckit.specify then speckit.clarify in the project dir
                discovery_note = ""
                if self._storage:
                    disc = self._storage.get_workflow_context(wf_id, "discovery_output") or ""
                    if disc:
                        discovery_note = " Also read discovery-context.md for context on existing APIs this service should integrate with."

                specify_prompt = (
                    f"Read and follow the instructions in .claude/commands/speckit.specify.md. "
                    f"The feature description is: {description}{discovery_note}"
                )
                _ok1, specify_out = self._call_cli(
                    specify_prompt, AgentRole.PRODUCT, None,
                    workflow_id=wf_id, agent="product:speckit-specify",
                    cwd=clone_path,
                )
                log.info(f"[product] speckit.specify done: {len(specify_out)} chars, success={_ok1}")

                clarify_prompt = "Read and follow the instructions in .claude/commands/speckit.clarify.md"
                _ok2, clarify_out = self._call_cli(
                    clarify_prompt, AgentRole.PRODUCT, None,
                    workflow_id=wf_id, agent="product:speckit-clarify",
                    cwd=clone_path,
                )
                log.info(f"[product] speckit.clarify done: {len(clarify_out)} chars, success={_ok2}")

                return f"## speckit.specify output\n\n{specify_out}\n\n## speckit.clarify output\n\n{clarify_out}"

            # Fallback: standard Meridian 3-step flow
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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.ARCHITECT,
                workflow_id=workflow_id, agent="architect",
                output_format="review", is_review=True,
                cwd=clone_path,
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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.PRODUCT,
                workflow_id=workflow_id, agent="product",
                output_format="markdown", is_review=True,
                cwd=clone_path,
            )

        return callback

    # ── Plan generation (Architect) ──────────────────────────────────

    def make_plan_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_plan_generation.

        When clone_path exists (SDD project), runs speckit.plan via Claude CLI.
        Otherwise falls back to the standard Meridian 3-step flow.

        Returns:
            Callback matching (workflow_id, spec_content) -> plan_content.
        """

        def callback(wf_id: str, spec_content: str) -> str:
            clone_path = self._get_clone_path(wf_id)

            if clone_path:
                plan_prompt = "Read and follow the instructions in .claude/commands/speckit.plan.md"
                _ok, plan_out = self._call_cli(
                    plan_prompt, AgentRole.ARCHITECT, None,
                    workflow_id=wf_id, agent="architect:speckit-plan",
                    cwd=clone_path,
                )
                log.info(f"[architect] speckit.plan done: {len(plan_out)} chars, success={_ok}")
                return plan_out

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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.DEV,
                workflow_id=workflow_id, agent="dev",
                output_format="review", is_review=True,
                cwd=clone_path,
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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.ARCHITECT,
                workflow_id=workflow_id, agent="architect",
                output_format="markdown", is_review=True,
                cwd=clone_path,
            )

        return callback

    # ── Task generation (PM) ─────────────────────────────────────────

    def make_task_generator(
        self, workflow_id: str
    ) -> Callable[[str, str], str]:
        """Create callback for run_task_generation.

        When clone_path exists (SDD project), runs speckit.tasks + speckit.analyze
        via Claude CLI, then converts the tasks.md into the JSON format the engine expects.
        Otherwise falls back to the standard Meridian 3-step flow.

        Returns:
            Callback matching (workflow_id, plan_content) -> JSON task string.
        """

        def callback(wf_id: str, plan_content: str) -> str:
            clone_path = self._get_clone_path(wf_id)

            if clone_path:
                # SDD mode: run speckit.tasks then speckit.analyze
                tasks_prompt = "Read and follow the instructions in .claude/commands/speckit.tasks.md"
                _ok1, tasks_out = self._call_cli(
                    tasks_prompt, AgentRole.PM, None,
                    workflow_id=wf_id, agent="pm:speckit-tasks",
                    cwd=clone_path,
                )
                log.info(f"[pm] speckit.tasks done: {len(tasks_out)} chars, success={_ok1}")

                analyze_prompt = "Read and follow the instructions in .claude/commands/speckit.analyze.md"
                _ok2, analyze_out = self._call_cli(
                    analyze_prompt, AgentRole.PM, None,
                    workflow_id=wf_id, agent="pm:speckit-analyze",
                    cwd=clone_path,
                )
                log.info(f"[pm] speckit.analyze done: {len(analyze_out)} chars, success={_ok2}")

                # Convert speckit tasks.md to JSON — ONE dev task per phase.
                # The orchestrator processes phases sequentially (dev -> QA per task),
                # so one task per phase means: implement Phase N -> QA Phase N -> next.
                convert_prompt = (
                    "Read the tasks.md file in specs/*/tasks.md. "
                    "Convert it into a JSON array where EACH speckit phase becomes ONE element "
                    "with exactly ONE task for the dev agent.\n\n"
                    "Rules:\n"
                    "- Each phase element must have: \"phase\" (string like \"Phase 1: Title\"), "
                    "\"phase_order\" (int starting at 1), and \"tasks\" (array with ONE object).\n"
                    "- The single task per phase must have:\n"
                    "  - \"title\": \"Implement Phase N: <phase title>\"\n"
                    "  - \"description\": Combine ALL individual tasks from that phase into one description. "
                    "List every task that needs to be done in this phase.\n"
                    "  - \"assigned_to\": \"dev\"\n"
                    "- Do NOT split a phase into multiple tasks. Each phase = exactly 1 task.\n"
                    "- Include ALL phases from tasks.md.\n\n"
                    "Example output:\n"
                    "[{\"phase\": \"Phase 1: Foundation\", \"phase_order\": 1, \"tasks\": "
                    "[{\"title\": \"Implement Phase 1: Foundation\", \"description\": "
                    "\"Set up project structure, add models, configure DI...\", \"assigned_to\": \"dev\"}]}]\n\n"
                    "Output ONLY the raw JSON array — no preamble, no markdown fences."
                )
                _ok3, json_out = self._call_cli(
                    convert_prompt, AgentRole.PM, None,
                    workflow_id=wf_id, agent="pm:tasks-to-json",
                    cwd=clone_path,
                )
                log.info(f"[pm] tasks-to-json done: {len(json_out)} chars, success={_ok3}")
                return json_out

            # Fallback: standard Meridian 3-step flow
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
                clone_path = self._get_clone_path(workflow_id)
                return self._call_via_claude_code(
                    system, messages, role,
                    workflow_id=workflow_id, agent=role.value,
                    output_format="review", is_review=True,
                    cwd=clone_path,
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

        When clone_path exists (SDD project), runs speckit.implement for the
        task's phase, then verifies the build. Claude Code runs in the project dir.
        Otherwise falls back to the standard dev-implement-task skill.

        Returns:
            Callback matching (workflow_id, task, artifacts_dir) -> (success, output).
        """

        def callback(
            wf_id: str, task: TaskNode, artifacts_dir: str
        ) -> tuple[bool, str]:
            clone_path = self._get_clone_path(wf_id)

            if clone_path:
                # SDD mode: resolve phase number then run speckit.implement
                phase_num = 1
                if self._storage:
                    phase = self._storage.get_phase(task.phase_id)
                    if phase:
                        phase_num = phase.phase_order

                is_retry = task.fix_attempts > 0

                if is_retry:
                    # Fix attempt: QA report was written to specs/qa-phase-N-report.md
                    implement_prompt = (
                        f"The QA agent found issues with your Phase {phase_num} implementation.\n\n"
                        f"1. Read the QA report at specs/qa-phase-{phase_num}-report.md\n"
                        f"2. Fix ALL issues the QA agent reported.\n"
                        f"3. Run `dotnet build` to verify the build passes.\n"
                        f"4. Run `dotnet test` to verify all tests pass.\n"
                        f"5. If the QA report mentions failing HTTP endpoint tests, "
                        f"make sure the endpoints return correct responses.\n\n"
                        f"This is fix attempt {task.fix_attempts + 1}. "
                        f"Focus on the specific failures — do NOT re-implement the whole phase."
                    )
                    agent_label = f"dev:fix-phase-{phase_num}-attempt-{task.fix_attempts + 1}"
                else:
                    implement_prompt = (
                        f"Read and follow the instructions in .claude/commands/speckit.implement.md. "
                        f"Implement ONLY Phase {phase_num}.\n\n"
                        f"Phase details from task breakdown:\n"
                        f"**Title**: {task.title}\n"
                        f"**Description**: {task.description}\n\n"
                        f"IMPORTANT:\n"
                        f"- Implement ONLY the tasks listed for Phase {phase_num}.\n"
                        f"- Do NOT implement tasks from other phases.\n"
                        f"- After implementation, run `dotnet build` to verify the build passes.\n"
                        f"- Then run `dotnet test` to verify all tests pass.\n"
                        f"- If build or tests fail, fix the issues before finishing."
                    )
                    agent_label = f"dev:speckit-implement-phase-{phase_num}"

                success, output = self._call_cli(
                    implement_prompt, AgentRole.DEV, None,
                    workflow_id=wf_id, agent=agent_label,
                    cwd=clone_path,
                )
                log.info(f"[dev] Phase {phase_num} {'fix' if is_retry else 'implement'} done: {len(output)} chars, success={success}")
                return success, output

            # Fallback: standard dev-implement-task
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

        When clone_path exists (SDD project), runs the service locally and
        makes real HTTP calls to test endpoints. Claude Code runs in the
        project directory.
        Otherwise falls back to standard QA testing.

        Returns:
            Callback matching (workflow_id, task, dev_output) -> (passed, feedback).
        """

        def callback(
            wf_id: str, task: TaskNode, dev_output: str
        ) -> tuple[bool, str]:
            clone_path = self._get_clone_path(wf_id)

            if clone_path:
                # SDD mode: resolve phase info, run service locally, make real HTTP calls
                phase_num = 1
                phase_title = task.title
                if self._storage:
                    phase = self._storage.get_phase(task.phase_id)
                    if phase:
                        phase_num = phase.phase_order
                        phase_title = phase.phase_title

                prompt = (
                    f"You are the QA agent testing Phase {phase_num} ({phase_title}) "
                    f"of a .NET service.\n\n"
                    f"## Phase Under Test\n\n"
                    f"**Phase**: {phase_num} — {phase_title}\n"
                    f"**Tasks implemented**: {task.description}\n\n"
                    f"## Dev Implementation Output\n\n{dev_output[:3000]}\n\n"
                    f"## QA Instructions\n\n"
                    f"1. Run `dotnet build` — the project MUST compile.\n"
                    f"2. Run `dotnet test` — ALL unit and component tests MUST pass.\n"
                    f"3. Read specs/*/spec.md and specs/*/plan.md to understand what "
                    f"Phase {phase_num} should deliver.\n"
                    f"4. Start the service locally:\n"
                    f"   Find the .Api project and run it with `dotnet run`.\n"
                    f"   Wait for it to listen, then test with real HTTP calls.\n"
                    f"5. Test health: GET /api/healthcheck, GET /api/liveness\n"
                    f"6. Test every endpoint that Phase {phase_num} adds or modifies:\n"
                    f"   - Happy-path requests with valid data\n"
                    f"   - Invalid input (missing required fields, wrong types)\n"
                    f"   - Edge cases (empty strings, boundary values)\n"
                    f"7. Verify Swagger at /swagger/v1/swagger.json includes new endpoints.\n"
                    f"8. Stop the service when done.\n\n"
                    f"Write results to specs/qa-phase-{phase_num}-report.md.\n"
                    f"Start the file with a single word: PASS or FAIL.\n"
                    f"Every test MUST use actual curl commands — do NOT assume anything passes."
                )
                success, output = self._call_cli(
                    prompt, AgentRole.QA, None,
                    workflow_id=wf_id, agent=f"qa:phase-{phase_num}-test",
                    cwd=clone_path,
                )
                passed = "FAIL" not in output.upper()[:50] and success
                return passed, output

            # Fallback: standard QA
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
            clone_path = self._get_clone_path(wf_id)
            skill = self._prompts._get_skill("dev-fix-bug")

            prompt = (
                f"{skill}\n\n"
                f"## Task\n\n"
                f"**Title**: {task.title}\n"
                f"**Description**: {task.description}\n\n"
                f"## QA Bug Report\n\n{qa_feedback}\n\n"
                f"Fix the issue, then verify with `dotnet build` and `dotnet test`."
            )

            return self._call_cli(
                prompt, AgentRole.DEV,
                workflow_id=wf_id, agent="dev:fix",
                cwd=clone_path,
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
            clone_path = self._get_clone_path(wf_id)
            response = self._call_via_claude_code(
                system, messages, AgentRole.QA,
                workflow_id=wf_id, agent="qa",
                output_format="review", is_review=True,
                cwd=clone_path,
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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.PRODUCT,
                workflow_id=workflow_id, agent="product",
                output_format="review", is_review=True,
                cwd=clone_path,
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
            clone_path = self._get_clone_path(workflow_id)
            return self._call_via_claude_code(
                system, messages, AgentRole.QA,
                workflow_id=workflow_id, agent="qa",
                output_format="review", is_review=True,
                cwd=clone_path,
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
