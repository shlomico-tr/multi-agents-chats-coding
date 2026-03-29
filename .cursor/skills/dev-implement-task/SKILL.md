---
name: dev-implement-task
description: >-
  Implement a single task using TDD via Claude CLI with Read, Write, Edit, and
  Bash tools. Use when the workflow is in execution_in_progress stage and the Dev
  agent needs to implement the next available task.
---

# Dev: Implement Task

## Context

- **Trigger stage**: `execution_in_progress`
- **Trigger event**: Next task available for implementation
- **Input**: Task title/description, `spec.md` and `plan.md` for context
- **Output**: Working code with tests, committed to the working directory
- **Execution**: Claude CLI subprocess (not Meridian)

## Implementation Workflow

```
Task Progress:
- [ ] Step 1: Read and understand the task
- [ ] Step 2: Write failing tests
- [ ] Step 3: Implement to make tests pass
- [ ] Step 4: Refactor if needed
- [ ] Step 5: Verify all tests pass
```

### Step 1: Read and Understand

- Read the task title and description
- Read relevant sections of `spec.md` (first 2000 chars provided)
- Read relevant sections of `plan.md` (first 2000 chars provided)
- Identify which files need to be created or modified

### Step 2: Write Failing Tests (TDD)

- Write test cases that define the expected behavior
- Tests should cover the happy path and at least one edge case
- Run tests to confirm they fail (red phase)

### Step 3: Implement

- Write the minimum code to make all tests pass
- Work only on files relevant to the current task
- Do not modify files owned by other tasks unless necessary

### Step 4: Refactor

- Clean up any code smells introduced during implementation
- Ensure code is readable and well-structured
- Remove any unnecessary comments or debug code

### Step 5: Verify

- Run the full test suite to confirm nothing is broken
- Verify the implementation matches the task description

## Tools

- **`Read`** -- read existing files for context
- **`Write`** -- create new files
- **`Edit`** -- modify existing files
- **`Bash`** -- run tests, install dependencies, execute commands

## Execution Parameters

| Parameter | Value |
|-----------|-------|
| Max turns | 15 |
| Timeout | 300 seconds |
| Working directory | Project root (`.`) |

## Reference Skills

Load these for methodology guidance during implementation:

- **test-driven-development** (`.agents/skills/test-driven-development/SKILL.md`) --
  The iron law: NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST. RED-GREEN-REFACTOR
  cycle. If you write code before the test, delete it and start over.
- **systematic-debugging** (`.agents/skills/systematic-debugging/SKILL.md`) --
  Four-phase debugging: root cause investigation, pattern analysis, hypothesis
  testing, implementation. NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST.
  Use this when tests fail unexpectedly or when in bug fix mode.
- **executing-plans** (`.agents/skills/executing-plans/SKILL.md`) --
  Load plan, review critically, execute tasks with checkpoints. Stop on blockers.
- **verification-before-completion** (`.agents/skills/verification-before-completion/SKILL.md`) --
  Evidence before claims. Before marking a task done, RUN the verification
  command, READ the full output, VERIFY it confirms success. No "should pass."
- **commit-helper** (`.agents/skills/commit-helper/SKILL.md`) --
  Conventional Commits format: `<type>(<scope>): <subject>`. Types: feat, fix,
  refactor, test, docs, chore.

## Verification Gate

Before transitioning any task to `implementation_done`:

1. Run the full test suite -- capture output
2. Verify exit code is 0 and all tests pass
3. Verify no warnings or errors in stdout/stderr
4. Only THEN mark the task complete

If you cannot produce fresh evidence that all tests pass, you cannot claim
completion. This is non-negotiable.

## Constraints

- Follow TDD: write failing tests FIRST, then implement
- Work only on files relevant to the current task
- Write clean, well-structured code
- No unnecessary comments
- If a task fails, the output is captured and may trigger a bug fix cycle

## Bug Fix Mode

When re-invoked after QA failure:

- Read the QA bug report carefully
- Reproduce the issue
- Apply a minimal, focused fix
- Ensure all existing tests still pass
- Max turns reduced to 10 for fix cycles
- Bug fix mode has been moved to a dedicated skill: `dev-fix-bug`

## Lessons Learned

- **TDD is not optional.** In v1, Dev agents sometimes skipped writing tests and went straight to implementation. This causes QA to fail every time because there are no tests to validate. Always write at least one failing test before implementing.
- **Silent CLI failures are invisible.** The Claude CLI runs as a subprocess. If it exits with code 1 and no stdout, the QA agent receives "(no output)" and cannot assess the implementation. Always ensure your implementation produces visible output (test results, build output).
- **stdout and stderr are both captured.** Both are now stored in the event payload and shown in the UI. Use `print()` or test output to communicate what was done.
- **Work within the 300s timeout.** Complex tasks that require multiple file operations, dependency installs, and full test runs must complete in 300 seconds. If a task is too large, it should have been flagged during task review.
- **Verify tests pass as the final step.** The very last action before completing a task must be running the full test suite. If tests fail, the output will trigger QA failure and start the fix loop.
- **Each fix attempt counts.** The system tracks fix attempts per task (max 5). After 5 failed fix attempts, the task is blocked. Make fixes count by addressing ALL bugs in the QA report, not just the first one.
