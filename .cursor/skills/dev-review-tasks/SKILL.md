---
name: dev-review-tasks
description: >-
  Review the task breakdown for clarity, proper scoping, and sensible dependencies
  from a developer's perspective. Use when the workflow is in tasks_under_review
  stage and the Dev agent participates in multi-agent task review.
---

# Dev: Review Task Breakdown

## Context

- **Trigger stage**: `tasks_under_review`
- **Input**: Task definitions (from PM), `plan.md` and `spec.md` for reference
- **Output**: APPROVED or list of developer concerns
- **Review type**: Multi-agent review with Product and Architect

## Review Checklist

- [ ] Each task is clear enough to start implementing without guesswork
- [ ] Tasks are properly scoped for one developer (not too large, not trivially small)
- [ ] Dependencies between tasks are sensible and correctly ordered
- [ ] Task descriptions include enough context (no "implement the thing")
- [ ] No hidden complexity -- tasks that look simple but require significant work
- [ ] Test tasks or test expectations are included where appropriate
- [ ] Setup/infrastructure tasks are early enough in the phase order
- [ ] No task requires knowledge that isn't available at that point in the sequence

## Process

1. Read the task breakdown alongside the plan and spec
2. For each task, assess: "Could I start implementing this right now with just this description?"
3. Flag any tasks that are ambiguous, too large, or have hidden dependencies
4. If ALL checks pass with zero concerns: respond with "APPROVED" as the first word
5. If ANY concern found: list each with the affected task -- do NOT say APPROVED
6. Do NOT combine approval with a list of concerns -- that is a contradiction

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/plan.md`, `spec.md`, `tasks.md`

## Output Format

For approval:
```
APPROVED
Tasks are well-scoped and implementable. Ready to execute.
```

For concerns:
```
CONCERN: "Implement authentication" is too broad -- should split into token generation, middleware, and session management
CONCERN: "Write API tests" depends on "Setup test infrastructure" but they're in the same phase with no ordering
CONCERN: "Build dashboard" description says "create the UI" -- needs specific component breakdown
```

## Reference Skills

- **test-driven-development** (`.agents/skills/test-driven-development/SKILL.md`) --
  For each task, apply the "can I write a failing test?" check. If the task
  description does not support writing a concrete failing test, the task is
  insufficiently specified.
- **verification-before-completion** (`.agents/skills/verification-before-completion/SKILL.md`) --
  Verify each task has a clear verification command or criteria that can produce
  evidence of completion.

## Lessons Learned

- **Never approve with caveats.** In v1, Dev approved tasks while noting that descriptions were vague "but probably fine." Vague descriptions produce "Untitled" implementations and infinite QA-fail loops.
- **Test the "right now" test rigorously.** For each task, if you cannot immediately write a failing test from just the description, the task is not clear enough.
- **Task scope matters.** Tasks that are too large cause implementation timeouts (300s). Tasks that are too small create unnecessary QA overhead. Push for proper sizing.
