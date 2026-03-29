---
name: qa-test-task
description: >-
  Run QA tests on a completed task via Claude CLI, verifying correctness,
  edge cases, and acceptance criteria. Use when a task reaches ready_for_qa
  status and the QA agent needs to validate the implementation.
---

# QA: Test Task Implementation

## Context

- **Trigger**: Task status changes to `ready_for_qa`
- **Input**: Task title/description, implementation output summary
- **Output**: PASS or FAIL with detailed bug report
- **Execution**: Claude CLI subprocess (not Meridian)

## Testing Workflow

```
QA Progress:
- [ ] Step 1: Understand the task requirements
- [ ] Step 2: Run existing test suite
- [ ] Step 3: Verify implementation matches description
- [ ] Step 4: Check edge cases
- [ ] Step 5: Validate acceptance criteria
- [ ] Step 6: Report results
```

### Step 1: Understand Requirements

- Read the task title and description
- Identify the acceptance criteria (explicit or implied)
- Note which files were modified by the implementation

### Step 2: Run Test Suite

- Execute the project's test runner (`pytest`, `npm test`, etc.)
- Capture all test output including failures and errors
- Note any skipped or xfailed tests

### Step 3: Verify Implementation

- Read the modified files to confirm they match the task description
- Check that the implementation is complete (not partially done)
- Verify code quality basics (no debug code left, no hardcoded test values)

### Step 4: Edge Cases

- Test boundary conditions relevant to the task
- Test error handling paths
- Test with empty/null/invalid inputs where applicable

### Step 5: Acceptance Criteria

- Cross-reference the implementation against each acceptance criterion
- Verify expected behaviors produce correct results

### Step 6: Report

- Aggregate all findings into a clear PASS/FAIL verdict

## Tools

- **`Read`** -- read source files, test files, configuration
- **`Bash`** -- run tests, check outputs, verify behavior

## Execution Parameters

| Parameter | Value |
|-----------|-------|
| Max turns | 10 |
| Timeout | 300 seconds |
| Working directory | Project root (`.`) |

## Output Format

For PASS:
```
PASS
All tests pass. Implementation matches task description. Edge cases handled correctly.
Summary: [brief description of what was verified]
```

For FAIL:
```
FAIL

BUG-1: [Title]
- Severity: critical/major/minor
- Steps to reproduce: [specific steps]
- Expected: [what should happen]
- Actual: [what happens instead]
- Affected file(s): [file paths]

BUG-2: [Title]
...
```

## Reference Skills

Load these for methodology guidance during testing:

- **qa-expert** (`.agents/skills/qa-expert/SKILL.md`) -- Risk-based testing
  strategy and testing pyramid. Prioritize: Critical (money, security, data)
  gets 100% automation; High (core features) gets full E2E + integration + unit;
  Medium gets integration + unit; Low gets unit only.
- **webapp-testing** (`.agents/skills/webapp-testing/SKILL.md`) -- Playwright-based
  web app testing with server lifecycle management. Use when testing frontend
  or API endpoints that need a running server.
- **playwright-best-practices** (`.agents/skills/playwright-best-practices/SKILL.md`) --
  Playwright anti-patterns, CI/CD config, flaky test prevention, Page Object
  Model patterns.

## Risk-Based Test Prioritization

Before testing, classify the task by risk level:

| Risk Level | Focus Areas | Minimum Coverage |
|------------|-------------|------------------|
| Critical (security, data, money) | Full boundary testing, error injection | Every code path |
| High (core features) | Happy path + error paths + edge cases | All acceptance criteria |
| Medium (secondary features) | Happy path + key error paths | Primary acceptance criteria |
| Low (utility, formatting) | Happy path verification | Basic functionality |

## Constraints

- Be thorough but constructive in reports
- FAIL verdict requires specific, actionable bug reports
- Do not fix bugs -- only report them (Dev handles fixes)
- The word "FAIL" in output triggers the QA failure flow
- The word "PASS" (without "FAIL") indicates success

## Lessons Learned

- **Never report "(no output)."** In v1, QA agents received empty implementation output and reported generic failures. If the implementation output is empty, that itself is the bug: "Implementation produced no output -- likely a CLI execution failure or missing --yes flag." Be specific about what is actually wrong.
- **Bug reports must be actionable.** "QA FAILED" with no details gives the Dev agent nothing to fix. Every FAIL must include at least one numbered BUG entry with steps to reproduce, expected vs actual behavior, and affected files.
- **task_id tracking matters.** QA messages now include the task_id so the Dev bug-fix handler can find the bug report. This is handled by the system, but the QA agent must ensure its output is structured and parseable.
- **Attempt awareness.** QA results now show the fix attempt number (e.g., "attempt 2/5"). If you see a task on attempt 3+ and the same bug persists, provide more detailed reproduction steps and suggest a specific fix approach.
- **Run the actual test suite.** Do not just read the code and guess. Use the Bash tool to run `pytest`, `npm test`, or whatever test runner the project uses. Capture and report the full test output.
- **Check for regressions.** When testing a fix attempt, verify not only that the reported bug is fixed but also that no new bugs were introduced. Run the full test suite, not just the specific test for the task.
