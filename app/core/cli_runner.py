"""CHK-017: CLI runner — subprocess wrapper for executing claude CLI commands per agent role."""

from __future__ import annotations

import subprocess
import time
from typing import Optional

from app.core.models import AgentRole

# Default allowed tools per role when invoking claude CLI.
_DEFAULT_ROLE_TOOLS: dict[AgentRole, list[str]] = {
    AgentRole.DEVOPS: [],  # No restriction — needs MCP tools (Port, API discovery)
    AgentRole.DEV: ["Read", "Write", "Edit", "Bash"],
    AgentRole.QA: ["Read", "Bash"],
    AgentRole.PRODUCT: ["Read", "Write", "Edit", "Bash"],
    AgentRole.ARCHITECT: [],  # No restriction — needs MCP tools for API discovery
    AgentRole.PM: ["Read", "Write", "Edit", "Bash"],
}

REVIEW_TOOLS: list[str] = ["Read", "Bash"]


class CLIRunner:
    """Runs subprocess commands with role-based tool restrictions.

    Wraps ``subprocess.run`` and provides a convenience method for invoking
    the ``claude`` CLI with ``--allowedTools`` flags scoped to each agent role.
    """

    def __init__(
        self,
        allowed_tools: Optional[dict[AgentRole, list[str]]] = None,
        timeout: Optional[int] = None,
    ) -> None:
        self.allowed_tools: dict[AgentRole, list[str]] = (
            allowed_tools if allowed_tools is not None else dict(_DEFAULT_ROLE_TOOLS)
        )
        self.timeout = timeout

    def run(self, command: str, role: AgentRole) -> dict:
        """Execute a shell command and return structured output.

        Args:
            command: Shell command string.
            role: The agent role executing the command (for audit trail).

        Returns:
            dict with keys: stdout, stderr, exit_code, duration_ms
        """
        start = time.monotonic()
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            duration_ms = int((time.monotonic() - start) * 1000)
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode,
                "duration_ms": duration_ms,
            }
        except subprocess.TimeoutExpired:
            duration_ms = int((time.monotonic() - start) * 1000)
            return {
                "stdout": "",
                "stderr": f"Command timed out after {self.timeout}s",
                "exit_code": -1,
                "duration_ms": duration_ms,
            }

    def run_claude(
        self,
        prompt: str,
        role: AgentRole,
        context_files: Optional[list[str]] = None,
        tools_override: Optional[list[str]] = None,
        cwd: Optional[str] = None,
    ) -> dict:
        """Build and execute a ``claude -p`` command with role-scoped tools.

        Uses subprocess with list args and stdin to avoid shell escaping issues
        with complex prompts.

        Args:
            prompt: The prompt string to pass to claude.
            role: Agent role — determines which tools are allowed.
            context_files: Optional list of file paths to include as context.
            tools_override: If provided, overrides the role's default tool list.
            cwd: If provided, run the claude process in this directory.

        Returns:
            dict with keys: stdout, stderr, exit_code, duration_ms
        """
        import logging
        log = logging.getLogger("cli_runner")

        args: list[str] = ["claude", "-p", "--output-format", "text", "--dangerously-skip-permissions"]

        tools = tools_override or self.allowed_tools.get(role)
        if tools:
            tools_csv = ",".join(tools)
            args.extend(["--allowedTools", tools_csv])

        if context_files:
            for fpath in context_files:
                args.extend(["--file", fpath])

        log.info(f"CLI exec: {' '.join(args[:6])}... (prompt={len(prompt)} chars, cwd={cwd})")

        start = time.monotonic()
        try:
            result = subprocess.run(
                args,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=cwd,
            )
            duration_ms = int((time.monotonic() - start) * 1000)
            log.info(f"CLI done: exit={result.returncode}, duration={duration_ms}ms, stdout={len(result.stdout)} chars")
            if result.returncode != 0:
                log.warning(f"CLI stderr: {result.stderr[:500]}")
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode,
                "duration_ms": duration_ms,
            }
        except subprocess.TimeoutExpired:
            duration_ms = int((time.monotonic() - start) * 1000)
            log.error(f"CLI timed out after {self.timeout}s")
            return {
                "stdout": "",
                "stderr": f"Command timed out after {self.timeout}s",
                "exit_code": -1,
                "duration_ms": duration_ms,
            }
        except FileNotFoundError:
            duration_ms = int((time.monotonic() - start) * 1000)
            log.error("Claude CLI not found — is 'claude' installed and in PATH?")
            return {
                "stdout": "",
                "stderr": "claude CLI not found in PATH",
                "exit_code": -1,
                "duration_ms": duration_ms,
            }
