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

Use this EXACT structured format for each checklist item:

```
[PASS] Implementability — Phase 1-3: All tasks are buildable with .NET 8 + Cosmos DB as specified.
[FAIL] Testing strategy — Phase 2: No mention of how the caching layer will be tested. Need component test approach.
...

NOT APPROVED

CONCERN [Major]: Phase 2 "Build real-time sync" lacks WebSocket implementation details
  - Plan section: Phase 2, Task 3
  - Required change: Add specific WebSocket library, connection handling, and reconnect strategy
```

For approval (all items [PASS]):
```
[PASS] Implementability — ...
[PASS] Unclear requirements — ...
... (all 9 items)

APPROVED
Plan is implementable. Key notes: [brief summary]
```

## Reference Skills

- **executing-plans** (`.agents/skills/executing-plans/SKILL.md`) -- Understand
  how plans are executed to review for executability. A good plan has bite-sized
  steps with verification commands and expected output at each step.
- **requesting-code-review** (`.agents/skills/requesting-code-review/SKILL.md`) --
  Plan should enable incremental code review after each task. Verify the plan
  supports review checkpoints.

## Lessons Learned

- **Never approve with caveats.** "Non-blocking notes" and "minor gaps" ARE issues -- raise them, do not approve with qualifications.
- **Think about TDD feasibility.** For each phase, ask: "Can I write a failing test for every task here?" If not, the plan lacks enough detail.
- **Plan detail determines task quality.** Vague plans produce vague tasks, which produce failed implementations. Push for specificity here.
- **Human review follows.** After AI consensus, a human reviewer sees your evaluation. Your thoroughness directly determines whether the plan is ready for implementation.
- **Cite plan sections.** For each [FAIL], reference the specific phase and task that has the problem.
