---
name: pm-task-generation
description: >-
  Break an approved implementation plan into actionable, phased task definitions
  as a JSON array. Use when the workflow enters tasks_generated stage and the PM
  agent needs to produce the task breakdown from plan.md.
---

# PM: Generate Task Breakdown

## Context

- **Trigger stage**: `tasks_generated`
- **Input**: Approved `plan.md` from `artifacts/{workflow_id}/plan.md`
- **Output**: JSON array of phase definitions, saved as task records
- **Next stage**: `tasks_under_review` (automatic on completion)

## Task Structure

Each phase in the output array must have:

```json
{
  "phase_title": "descriptive name matching plan phases",
  "phase_order": 0,
  "tasks": [
    {
      "title": "short, actionable title",
      "description": "detailed description with clear scope and acceptance criteria"
    }
  ]
}
```

## Generation Checklist

- [ ] Every phase in the plan maps to a phase in the output
- [ ] Phase ordering matches the dependency order from the plan
- [ ] Each task is small enough for one developer to complete in isolation
- [ ] Task titles are specific and actionable (not "do backend stuff")
- [ ] Task descriptions include enough context to implement without rereading the plan
- [ ] No task has hidden dependencies on other tasks in the same phase
- [ ] Cross-cutting concerns (setup, config, testing infrastructure) are in early phases
- [ ] Total task count is reasonable (not too granular, not too coarse)

## Quality Gates

- [ ] Output is valid JSON -- no markdown, no explanation, no code fences
- [ ] `phase_order` starts at 0 and increments sequentially
- [ ] Every task has both `title` and `description` fields (never empty, never "Untitled")
- [ ] No duplicate task titles across phases
- [ ] Descriptions are 2-5 sentences each (not one-liners, not essays)
- [ ] Uses EXACT key names: `phase_title`, `phase_order`, `tasks`, `title`, `description`
- [ ] Does NOT use alternative keys like `name`, `phase_name`, `order`, `task_title`

## Process

1. Read the approved `plan.md` from artifacts
2. Identify the implementation phases and their ordering
3. For each phase, break down into individual developer-assignable tasks
4. Verify cross-phase dependencies are respected by ordering
5. Self-validate the JSON structure before output
6. Output ONLY the valid JSON array

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/plan.md`

## Output Format

Raw JSON array. No markdown code fences. No explanatory text before or after.

```json
[
  {
    "phase_title": "Phase 1: Project Setup",
    "phase_order": 0,
    "tasks": [
      {
        "title": "Initialize project structure",
        "description": "Create the project directory layout, initialize package manager, and configure linting and formatting tools."
      }
    ]
  }
]
```

## Reference Skills

Load these for methodology guidance when generating tasks:

- **planning-with-files** (`.agents/skills/planning-with-files/SKILL.md`) --
  Manus-style persistent markdown planning. Use the 3-file pattern (task_plan,
  findings, progress) to track task generation state for complex breakdowns.
- **long-task-coordinator** (`.agents/skills/long-task-coordinator/SKILL.md`) --
  Multi-phase coordination and progress tracking across complex task sets.

## Task Quality Criteria (INVEST)

Each generated task should satisfy:

- **I**ndependent -- completable without waiting on same-phase tasks
- **N**egotiable -- description leaves room for implementation choices
- **V**aluable -- delivers a testable increment of functionality
- **E**stimable -- concrete enough to estimate effort
- **S**mall -- one developer, within the 300s CLI timeout
- **T**estable -- clear what "done" means, expressible as a failing test

## Constraints

- Output ONLY valid JSON -- the response is parsed directly by `json.loads()`
- Do NOT wrap in markdown code fences (``` are stripped but should not be present)
- Do NOT include any text outside the JSON array

## Lessons Learned

- **JSON key names must be exact.** In v1, the PM agent sometimes used `title` instead of `phase_title` or `name` instead of `title`. The parser expects `phase_title`, `phase_order`, and `tasks[].title`/`tasks[].description`. Alternative key names cause "Untitled" tasks and broken execution.
- **Empty task titles cause infinite loops.** Dev agents cannot implement a task named "Untitled." QA fails it, Dev tries to fix it, QA fails it again -- forever. Every task MUST have a meaningful, actionable title.
- **Self-validate before output.** Parse your own JSON mentally before outputting. Check: are all keys present? Are all titles non-empty? Is `phase_order` sequential? A malformed output wastes an entire review cycle.
- **Descriptions are implementation instructions.** The Dev agent sees only the task title and description. If the description says "implement the thing," the Dev has no guidance. Include what to build, which files to create/modify, and how to verify success.
