---
name: dev-fix-bug
description: >-
  Fix bugs found by QA using a focused, minimal-change approach via Claude CLI.
  Triggered when a task enters qa_failed status and the Dev agent needs to address
  specific bug reports. Includes retry awareness and escalation to blocked state
  after max attempts.
---

# Dev: Fix Bug from QA Report

## Context

- **Trigger**: `task_status_changed` to `qa_failed`
- **Input**: QA bug report, original task title/description, previous implementation output
- **Output**: Targeted fix with all tests passing
- **Execution**: Claude CLI subprocess (not Meridian)
- **Max fix attempts per task**: 5 (tracked by the system)

## Bug Fix Workflow

```
Fix Progress:
- [ ] Step 1: Read and understand the QA bug report
- [ ] Step 2: Reproduce the issue
- [ ] Step 3: Identify root cause
- [ ] Step 4: Apply minimal fix
- [ ] Step 5: Verify all tests pass
- [ ] Step 6: Verify the original bug is resolved
```

### Step 1: Read the QA Bug Report

- Read every numbered BUG entry in the report
- Identify the severity of each bug (critical/major/minor)
- Note the affected files and reproduction steps
- If the bug report says "(no output)" -- the previous implementation likely failed silently; check for missing files, syntax errors, or import failures

### Step 2: Reproduce the Issue

- Run the specific test or command that triggered the failure
- Confirm the bug exists (do not blindly fix based on the report alone)
- If you cannot reproduce it, read the affected files to understand the current state

### Step 3: Identify Root Cause

- Trace the failure from the symptom back to the source
- Distinguish between: implementation bugs, missing tests, configuration issues, and dependency problems
- If the bug is in the test itself (not the implementation), fix the test

### Step 4: Apply Minimal Fix

- Change ONLY what is necessary to fix the reported bugs
- Do not refactor, rename, or restructure unrelated code
- If multiple bugs are reported, fix ALL of them in this attempt
- Do not introduce new features or functionality

### Step 5: Verify All Tests Pass

- Run the FULL test suite, not just the specific failing test
- Confirm no regressions were introduced
- Capture and report the complete test output

### Step 6: Verify Original Bug is Resolved

- Re-run the exact reproduction steps from the QA report
- Confirm each reported bug is fixed

## Tools

- **`Read`** -- read source files, test files, QA reports
- **`Write`** -- create new files if needed
- **`Edit`** -- modify existing files (preferred for fixes)
- **`Bash`** -- run tests, check outputs, verify behavior

## Execution Parameters

| Parameter | Value |
|-----------|-------|
| Max turns | 10 |
| Timeout | 300 seconds |
| Working directory | Project root (`.`) |

## Retry Awareness

The system tracks how many fix attempts have been made for each task:

- **Attempt 1-2**: Standard fix approach. Follow the workflow above.
- **Attempt 3-4**: The bug is persistent. Re-read the full implementation from scratch. Consider whether the original approach is fundamentally flawed and needs a different strategy.
- **Attempt 5**: Last chance. If this fix fails, the task will be BLOCKED and require manual intervention. Be extra thorough -- address every possible failure mode.

## Output Expectations

The system captures both stdout and stderr from the CLI execution:

- stdout: Should contain test results showing all tests pass
- stderr: Should be empty or contain only warnings (not errors)
- Exit code 0: Fix succeeded
- Exit code non-zero: Fix failed -- the output will be shown to QA and may trigger another attempt

## Constraints

- Fix ALL bugs reported in the QA report, not just the first one
- Do not introduce new functionality -- only fix what is broken
- Do not modify files unrelated to the reported bugs
- Ensure the full test suite passes, not just the specific failing test
- If the fix requires a fundamentally different approach, document why in stdout
- The system has a max of 5 fix attempts -- make each one count

## Anti-Patterns to Avoid

- **Shotgun debugging**: Making random changes hoping something works
- **Partial fixes**: Fixing one bug but ignoring others in the same report
- **Test removal**: Deleting or skipping failing tests instead of fixing the code
- **Silent failures**: Not running tests and declaring the fix complete
- **Scope creep**: Adding features or refactoring while fixing bugs
