<!-- Recovered from agent transcript 37e2d3e8-52b9-4f03-808c-c167580c0344; source: file:///Users/shlomico/.cursor/plans/fix_execution_and_improve_skills_4f6f242e.plan.md -->

---
name: Fix Execution and Improve Skills
overview: Fix 5 execution-phase bugs (Untitled tasks, silent CLI failures, missing QA context, missing task_id on QA events, infinite retry loop) with a retry cap of 5 and full transparency in the UI, then update all 12 existing skills and create a new dev-fix-bug skill with lessons learned from the failures.
todos:
  - id: fix-json-keys
    content: "Bug 1: Update PM prompts with strict JSON schema and add title validation in task_generation.py"
    status: pending
  - id: fix-cli-flags
    content: "Bug 2: Add --yes flag to cli_runner.py and show stderr in UI messages"
    status: pending
  - id: fix-qa-payload
    content: "Bug 3: Store stdout in task_implementation_completed event payload"
    status: pending
  - id: fix-qa-taskid
    content: "Bug 4: Add task_id parameter to _emit_message and pass it in QA/Dev events"
    status: pending
  - id: fix-retry-cap
    content: "Bug 5: Add fix_attempts to TaskNode, MAX_FIX_ATTEMPTS=5, block after max, transparent counters"
    status: pending
  - id: update-review-skills
    content: Update 7 review skills (architect-review-spec, product-defend-spec, dev-review-plan, architect-defend-plan, product-review-tasks, architect-review-tasks, dev-review-tasks) with lessons learned
    status: pending
  - id: update-gen-skills
    content: Update 3 generation skills (product-spec-generation, architect-plan-generation, pm-task-generation) with lessons learned
    status: pending
  - id: update-exec-skills
    content: Update 2 execution skills (dev-implement-task, qa-test-task) with lessons learned
    status: pending
  - id: create-fix-skill
    content: Create new .cursor/skills/dev-fix-bug/SKILL.md with full bug-fix workflow
    status: pending
  - id: update-workflow-config
    content: Add dev-fix-bug to workflow-config.yaml skills registry and dev agent skills list
    status: pending
isProject: false
---

# Fix Execution Phase Bugs and Improve Agent Skills

## Part 1: Fix 5 Execution-Phase Bugs

### Bug 1: "Untitled" tasks from PM JSON schema drift

**Root cause**: PM prompt in `[agent_prompts.py](app/core/agent_prompts.py)` says `phase_title` but LLM sometimes outputs `title`. The fallback in `[task_generation.py](app/core/lanes/task_generation.py)` line 62 already has `task_def.get("title", "Untitled")`, but the outer `tasks` key inside each phase object sometimes comes as a different shape.

**Fix**: Update `PM_SYSTEM` and `build_tasks_prompt` in `agent_prompts.py` to include a strict JSON schema example with all 4 required keys (`phase_title`, `phase_order`, `tasks[].title`, `tasks[].description`). Add a post-parse validation in `task_generation.py` that rejects phases where no task has a title.

### Bug 2: Claude CLI silently failing (no `-y` flag, stderr hidden)

**Root cause**: `[cli_runner.py](app/core/cli_runner.py)` line 62 builds `["claude", "--print", ...]` but does not pass `--yes` to auto-accept tool permissions. The CLI prompts interactively and immediately exits with code 1. Stderr is captured but never shown in the UI message at lines 499-502 of `agent_handlers.py`.

**Fix**:

- Add `"--yes"` flag to the command in `cli_runner.py` `build_command()` method (after `"--print"`)
- In `agent_handlers.py`, include `result.stderr` in the UI messages for both Dev implement (line 499-502) and QA test results (line 660-663). Format: show exit code, then stdout summary, then stderr if non-empty

### Bug 3: QA gets empty implementation output

**Root cause**: The `task_implementation_completed` event payload at `agent_handlers.py` line 510 only stores `success` and `exit_code` -- no `stdout`. The QA handler at line 632 does `impl_events[-1].payload.get("stdout", "")` and always gets empty string.

**Fix**: Add `"stdout": result.stdout[:3000]` to the `task_implementation_completed` event payload at line 510.

### Bug 4: QA agent_message events missing task_id

**Root cause**: `_emit_message()` at line 58-64 does NOT accept a `task_id` parameter. QA results emitted at line 662 therefore have `task_id=None`. But the dev bug-fix handler at line 548 filters by `ev.task_id == task_id`, which never matches.

**Fix**: 

- Add an optional `task_id` parameter to `_emit_message()` helper
- Pass `task_id=task_id` in both QA message emissions (lines 636 and 662)
- Also pass `task_id` in the Dev fix messages (lines 571-572)

### Bug 5: Infinite QA-fail/dev-fix loop, no retry cap

**Root cause**: No counter tracks how many fix attempts have been made for a task. Each `qa_failed` event triggers a dev-fix, which re-submits for QA, which fails again -- forever.

**Fix**:

- Add `fix_attempts` field to `TaskNode` model in `[models.py](app/core/models.py)` (default 0)
- Set `MAX_FIX_ATTEMPTS = 5` constant in `agent_handlers.py`
- In the dev bug-fix loop (line 521-580):
  1. Read the task's `fix_attempts` count
  2. If `fix_attempts >= MAX_FIX_ATTEMPTS`, block the task instead of retrying. Emit a visible "BLOCKED: Max fix attempts (5) reached for task X" message
  3. Otherwise, increment `fix_attempts`, save it, and proceed with the fix
- Show the attempt number transparently: `"Fix attempt 2/5 for task: Build login page"`
- Add `update_task_fix_attempts` method to `[store.py](app/core/store.py)`
- In QA messages, include attempt context: `"QA FAILED for **Task X** (attempt 3/5)"`

### Transparency Additions (across all fixes)

All execution-phase messages will include:

- **Exit code and stderr**: Shown in Dev implementation results
- **Attempt counter**: `(attempt N/5)` on every QA result and dev-fix message
- **Blocked notification**: Clear "BLOCKED" message when max retries hit
- **Full CLI output**: stdout + stderr excerpts in both Dev and QA messages
- **Task title always shown**: Never "Untitled" due to the JSON schema enforcement

---

## Part 2: Update All 12 Existing Skills with Lessons Learned

Each SKILL.md gets a new `## Lessons Learned` section at the bottom, plus inline updates to relevant sections.

### Review skills (6 files): architect-review-spec, product-defend-spec, dev-review-plan, architect-defend-plan, product-review-tasks, architect-review-tasks, dev-review-tasks

- Add lesson: "Agents approved too quickly in v1. The APPROVED keyword must only appear as the first word when ALL checklist items pass. Listing concerns followed by APPROVED is prohibited."
- Add lesson: "Minor observations ARE issues. Do not approve with caveats."
- Reinforce in Process section: "Do NOT combine approval with a list of concerns."

### Generation skills (3 files): product-spec-generation, architect-plan-generation, pm-task-generation

- `pm-task-generation`: Add strict JSON schema with exact key names. Add validation step: "Before outputting, verify every phase has `phase_title`, `phase_order`, and at least one task with `title` and `description`."
- `product-spec-generation`: Add lesson: "Spec must be specific enough for downstream agents. Vague specs cause cascading failures in planning and execution."
- `architect-plan-generation`: Add lesson: "Plan phases must map 1:1 to task breakdown phases. Include enough detail for the PM to generate unambiguous tasks."

### Execution skills (2 files): dev-implement-task, qa-test-task

- `dev-implement-task`: Add lessons about TDD enforcement, report both stdout and stderr, always verify tests pass before declaring done
- `qa-test-task`: Add lessons about structured bug reports, task_id tracking, attempt awareness, never report "(no output)" -- always give specifics

---

## Part 3: Create New `dev-fix-bug` Skill

Create `[.cursor/skills/dev-fix-bug/SKILL.md](.cursor/skills/dev-fix-bug/SKILL.md)`:

```yaml
---
name: dev-fix-bug
description: >-
  Fix bugs found by QA using a focused, minimal-change approach.
  Triggered when a task enters qa_failed status. Reads the QA bug report,
  reproduces the issue, applies a targeted fix, and verifies all tests pass.
---
```

Key sections:

- **Trigger**: `task_status_changed` to `qa_failed`
- **Input**: QA bug report, original task description, implementation output
- **Bug Fix Workflow**: Read report -> Reproduce -> Fix -> Verify -> Re-submit
- **Retry awareness**: Skill includes guidance on escalating to blocked after max attempts
- **Constraints**: Minimal changes only, must not break existing tests, must address all bugs in report
- **Tools**: Read, Write, Edit, Bash
- **Max turns**: 10

---

## Part 4: Update `workflow-config.yaml`

- Add `dev-fix-bug` to the skills registry
- Add it to the dev agent's skill list
- Reference it in `task_statuses.qa_failed.trigger_skill`

---

## Files Modified (Summary)


| File                                  | Changes                                                                      |
| ------------------------------------- | ---------------------------------------------------------------------------- |
| `app/core/agent_prompts.py`           | Stricter PM JSON schema, add attempt context to exec prompts                 |
| `app/core/cli_runner.py`              | Add `--yes` flag to command builder                                          |
| `app/core/agent_handlers.py`          | Store stdout in events, pass task_id to QA messages, retry cap, transparency |
| `app/core/models.py`                  | Add `fix_attempts` field to `TaskNode`                                       |
| `app/core/store.py`                   | Add `update_task_fix_attempts` method                                        |
| `app/core/lanes/task_generation.py`   | Add validation for empty task titles                                         |
| `workflow-config.yaml`                | Add dev-fix-bug skill, update references                                     |
| `.cursor/skills/*/SKILL.md` (x12)     | Add lessons learned sections                                                 |
| `.cursor/skills/dev-fix-bug/SKILL.md` | New skill file                                                               |


