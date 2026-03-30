"""CHK-011/012: Discussion engine — paired and multi-agent review conversations."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable

from app.core.events import EventLog, EventType, create_event
from app.core.models import AgentRole
from app.core.pm_control import PMControlPlane
from app.core.storage import SQLiteStorage

log = logging.getLogger("discussion")


class DiscussionEngine:
    """Runs structured discussions between agents with approval detection."""

    def __init__(
        self,
        pm: PMControlPlane,
        storage: SQLiteStorage,
        event_log: EventLog,
        max_rounds: int = 6,
    ) -> None:
        self.pm = pm
        self.storage = storage
        self.event_log = event_log
        self.max_rounds = max_rounds

    @staticmethod
    def is_approved(message: str) -> bool:
        """Check if the reviewer signalled approval.

        Scans the first few meaningful lines for a word-boundary match of
        APPROVED (not preceded by NOT/NOT_).
        """
        import re
        stripped = message.strip()
        if not stripped:
            return False

        first_word = stripped.split()[0].rstrip(".:,;!?*#>-")
        if first_word.upper() == "APPROVED":
            return True
        if first_word.upper() in ("NOT", "NOT_APPROVED"):
            return False

        for line in stripped.splitlines()[:10]:
            clean = line.strip().lstrip("#*>- ").strip()
            if not clean:
                continue
            if re.search(r'\bAPPROVED\b', clean, re.IGNORECASE):
                if re.search(r'\bNOT\s+APPROVED\b', clean, re.IGNORECASE):
                    return False
                return True
        return False

    def _emit(self, workflow_id: str, agent: AgentRole, content: str, round_num: int) -> dict:
        """Create a history entry and emit the corresponding event."""
        entry = {
            "agent": agent.value,
            "content": content,
            "round": round_num,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.event_log.append(
            create_event(
                workflow_id=workflow_id,
                event_type=EventType.MESSAGE_EMITTED,
                agent=agent,
                payload={"content": content, "round": round_num},
            )
        )
        return entry

    def run_paired_discussion(
        self,
        workflow_id: str,
        reviewer_agent: AgentRole,
        defender_agent: AgentRole,
        reviewer_callback: Callable[[list[dict]], str],
        defender_callback: Callable[[list[dict]], str],
    ) -> list[dict]:
        """Run alternating turns between reviewer and defender.

        Round flow:
          1. Reviewer speaks (checklist + APPROVED/NOT APPROVED)
          2. If APPROVED -> defender gets one final response, then stop
          3. If NOT APPROVED -> defender responds with revisions, loop continues
        """
        history: list[dict] = []
        log.info(
            f"Paired discussion: {reviewer_agent.value} reviews, "
            f"{defender_agent.value} defends (max {self.max_rounds} rounds)"
        )

        for round_num in range(1, self.max_rounds + 1):
            self.pm.update_lease_round(workflow_id)

            log.info(f"Round {round_num}: {reviewer_agent.value} reviewing...")
            reviewer_msg = reviewer_callback(list(history))
            approved = self.is_approved(reviewer_msg)
            log.info(
                f"Round {round_num}: {reviewer_agent.value} said {len(reviewer_msg)} chars. "
                f"Approved={approved}"
            )
            history.append(self._emit(workflow_id, reviewer_agent, reviewer_msg, round_num))

            if approved:
                log.info(f"Paired discussion approved at round {round_num}")
                return history

            log.info(f"Round {round_num}: {defender_agent.value} responding to feedback...")
            defender_msg = defender_callback(list(history))
            log.info(f"Round {round_num}: {defender_agent.value} said {len(defender_msg)} chars")
            history.append(self._emit(workflow_id, defender_agent, defender_msg, round_num))

        log.warning(f"Paired discussion ended without approval after {self.max_rounds} rounds")
        return history

    def run_multi_agent_review(
        self,
        workflow_id: str,
        reviewers: list[tuple[AgentRole, Callable[[list[dict]], str]]],
        max_rounds: int = 3,
    ) -> list[dict]:
        """Run multi-agent review where all reviewers speak each round.

        Stops when ALL reviewers' latest messages start with 'APPROVED'.
        """
        history: list[dict] = []
        reviewer_names = ", ".join(r[0].value for r in reviewers)
        log.info(f"Multi-agent review: reviewers=[{reviewer_names}] (max {max_rounds} rounds)")

        for round_num in range(1, max_rounds + 1):
            all_approved = True
            for agent, callback in reviewers:
                log.info(f"Multi-review round {round_num}: {agent.value} reviewing...")
                msg = callback(list(history))
                is_appr = self.is_approved(msg)
                log.info(
                    f"Multi-review round {round_num}: {agent.value} said {len(msg)} chars. "
                    f"Approved={is_appr}"
                )
                history.append(self._emit(workflow_id, agent, msg, round_num))
                if not is_appr:
                    all_approved = False

            if all_approved:
                log.info(f"Multi-agent review: all approved at round {round_num}")
                return history

        log.warning(f"Multi-agent review ended without full approval after {max_rounds} rounds")
        return history
