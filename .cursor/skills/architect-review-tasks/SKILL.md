---
name: architect-review-tasks
description: >-
  Review the task breakdown for architecture alignment, correct dependencies,
  and proper technical complexity estimation. Use when the workflow is in
  tasks_under_review stage and the Architect participates in multi-agent review.
---

# Architect: Review Task Breakdown

## Context

- **Trigger stage**: `tasks_under_review`
- **Input**: Task definitions (from PM), `plan.md` and `spec.md` for reference
- **Output**: APPROVED or list of architecture issues
- **Review type**: Multi-agent review with Product and Dev

## Review Checklist

- [ ] Tasks align with the architecture defined in `plan.md`
- [ ] Component boundaries are respected -- no task spans unrelated components
- [ ] Dependencies between tasks are correctly ordered
- [ ] Technical complexity is properly estimated (no task is too large or too vague)
- [ ] Data model tasks precede tasks that depend on those models
- [ ] API tasks align with the API design in the plan
- [ ] Infrastructure/setup tasks are in the earliest appropriate phase
- [ ] No architectural shortcuts that accumulate tech debt
- [ ] Cross-cutting concerns (auth, logging, error handling) are explicit tasks

## Process

1. Read the task breakdown alongside `plan.md` and `spec.md`
2. Map each task to its corresponding plan component or phase explicitly
3. Verify dependency ordering makes architectural sense
4. Flag any tasks that violate component boundaries or miss cross-cutting concerns
5. If ALL checks pass with zero issues: respond with "APPROVED" as the first word
6. If ANY issue found: list each with the affected task -- do NOT say APPROVED
7. Do NOT combine approval with a list of concerns -- that is a contradiction

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/plan.md`, `spec.md`, `tasks.md`

## Output Format

For approval:
```
APPROVED
Tasks align with the planned architecture. Key notes: [brief summary]
```

For issues:
```
ISSUE: Task "Build user API" spans both auth and user-profile components -- split into two tasks
ISSUE: Task "Setup database" should precede "Implement user repository" -- dependency missing
ISSUE: No task covers error handling middleware -- add as cross-cutting concern in Phase 1
```

## Reference Skills

- **security-auditor** (`.agents/skills/security-auditor/SKILL.md`) -- Verify
  that security-related tasks (input validation, auth, rate limiting) are present
  in the task breakdown. Cross-reference OWASP Top 10 for applicable items.

## Lessons Learned

- **Never approve with caveats.** In v1, Architect approved task breakdowns while noting architectural gaps as "observations." Every unaddressed gap becomes a bug during execution.
- **Verify task titles are specific.** Tasks named "Untitled" or "implement the thing" cause execution failures. Each task title must clearly indicate what is being built.
- **Cross-cutting concerns are non-negotiable.** Auth, logging, and error handling must appear as explicit tasks in early phases. "We'll add those later" is not acceptable.
