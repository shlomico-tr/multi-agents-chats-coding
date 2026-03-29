---
name: product-review-tasks
description: >-
  Review the task breakdown from a product perspective, verifying all spec
  requirements are covered and tasks deliver intended user value. Use when
  the workflow is in tasks_under_review stage and the Product agent participates
  in multi-agent task review.
---

# Product: Review Task Breakdown

## Context

- **Trigger stage**: `tasks_under_review`
- **Input**: Task definitions (from PM), `spec.md` for reference
- **Output**: APPROVED or list of gaps/concerns
- **Review type**: Multi-agent review with Architect and Dev

## Review Checklist

- [ ] Every functional requirement in the spec maps to at least one task
- [ ] No spec requirement is missing from the task breakdown
- [ ] Tasks align with the intended user value and user stories
- [ ] Task descriptions are clear from a product perspective
- [ ] Acceptance criteria from the spec are traceable to specific tasks
- [ ] Priority ordering reflects product importance
- [ ] No unnecessary tasks that go beyond scope

## Process

1. Read the task breakdown (from PM output or `tasks.md`)
2. Cross-reference EACH spec requirement against the task list explicitly
3. Identify any requirement gaps or misaligned priorities
4. If ALL checks pass with zero gaps: respond with "APPROVED" as the first word
5. If ANY gap found: list each gap -- do NOT say APPROVED
6. Do NOT combine approval with a list of concerns -- that is a contradiction

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/spec.md`, `tasks.md`

## Output Format

Start response with `APPROVED` if all checks pass. Otherwise, list specific gaps:

```
GAP: Spec requirement FR-3 (user authentication) has no corresponding task
GAP: Task "Setup database" does not map to any spec requirement -- verify scope
```

## Lessons Learned

- **Never approve with caveats.** In v1, Product approved tasks while noting missing requirements as "non-blocking." Every missing requirement becomes a bug in execution. If a requirement is missing, the tasks fail the review.
- **Trace each requirement explicitly.** List "FR-1 -> Task X, FR-2 -> Task Y" in your review. Implicit coverage is not sufficient.
- **Task descriptions matter.** Vague task descriptions (e.g., "implement the feature") produce implementations that miss acceptance criteria. Flag them.
