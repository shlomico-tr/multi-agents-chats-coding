---
name: dev-review-plan
description: >-
  Review an architectural plan for implementability, unclear requirements,
  missing edge cases, and developer experience concerns. Use when the workflow
  is in plan_under_review stage and the Dev agent reviews the plan in a paired
  discussion with the Architect.
---

# Dev: Review Implementation Plan

## Context

- **Trigger stage**: `plan_under_review`
- **Input**: `artifacts/{workflow_id}/plan.md`
- **Output**: Discussion messages (APPROVED or list of concerns)
- **Paired with**: Architect agent (defender)
- **Discussion type**: Two-agent paired discussion via DiscussionEngine

## Review Checklist

- [ ] **Implementability** -- can each task be built with the specified tech stack?
- [ ] **Unclear requirements** -- are any tasks vague enough to cause implementation guesswork?
- [ ] **Missing edge cases** -- does the plan address error handling, empty states, boundaries?
- [ ] **Unrealistic estimates** -- are any phases or tasks disproportionately complex?
- [ ] **Developer experience** -- is the dev workflow (build, test, debug) considered?
- [ ] **Testing strategy** -- is it clear how each component will be tested?
- [ ] **Local development** -- can the system be run and tested locally?
- [ ] **Dependencies** -- are external library/service dependencies pinned and available?
- [ ] **Migration path** -- if there's existing data or state, is migration addressed?

## Process

1. Read the full `plan.md` artifact
2. Evaluate each phase and task against the checklist -- state pass/fail for each item
3. If ALL checks pass with zero issues: respond with "APPROVED" as the first word
4. If ANY issue found: list each as a CONCERN -- do NOT say APPROVED
5. Engage in discussion with the Architect to resolve concerns
6. Do NOT combine approval with a list of concerns -- that is a contradiction

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/plan.md`, `spec.md`

## Output Format

For approval:
```
APPROVED
Plan is implementable. Notes: [any implementation considerations]
```

For issues:
```
CONCERN: Phase 2 task "Build real-time sync" lacks WebSocket implementation details
CONCERN: No testing strategy specified for the data migration in Phase 1
CONCERN: The plan assumes PostgreSQL but doesn't specify connection pooling strategy
```

## Reference Skills

- **executing-plans** (`.agents/skills/executing-plans/SKILL.md`) -- Understand
  how plans are executed to review for executability. A good plan has bite-sized
  steps with verification commands and expected output at each step.
- **requesting-code-review** (`.agents/skills/requesting-code-review/SKILL.md`) --
  Plan should enable incremental code review after each task. Verify the plan
  supports review checkpoints.

## Lessons Learned

- **Never approve with caveats.** In v1, agents listed "non-blocking notes" and "minor gaps" then approved anyway. These ARE issues -- raise them, do not approve with qualifications.
- **Think about TDD feasibility.** For each phase, ask: "Can I write a failing test for every task here?" If not, the plan lacks enough detail for TDD-based implementation.
- **Plan detail determines task quality.** Vague plans produce vague tasks, which produce "Untitled" implementations. Push for specificity here to prevent downstream failures.
