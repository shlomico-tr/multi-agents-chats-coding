# Implementation Plan: Hello World Python Script

**1 phase, 5 tasks** — clean repo state, TDD red step, write the file, verify all acceptance criteria, confirm no dependency manifests.

---

## Architecture Overview

Single-file Python script at the project root. No imports, no configuration, no dependencies. Two executable lines inside a `__main__` guard.

---

## Technology Choices

- **`print(f'Hello, World!')`** — f-string literal, not a plain string. Rationale: f-strings are a Python 3.6+ syntax feature; any interpreter below 3.6 raises `SyntaxError` before execution. This satisfies Story 2 (Python 2 invocation must fail) deterministically, without relying on the caller to have Python 2 available. A plain string `print("Hello, World!")` is valid Python 2 and would silently succeed under a Python 2 interpreter, violating Story 2's expected behavior. The f-string imposes no runtime cost and no readability penalty for this use case.
- **`if __name__ == '__main__':` guard** — standard Python idiom; makes the script safe to import without side effects, consistent with AC-1 (output only on direct invocation).
- **No imports** — stdlib `print()` is a built-in; no `import` statement is needed or allowed (AC-5, AC-3).

---

## Implementation

```python
if __name__ == '__main__':
    print(f'Hello, World!')
```

Two executable lines. NFR-3 limit is 10 lines; this is well within bounds.

---

## Risk Notes

| Risk | Resolution |
|------|-----------|
| Python 2 compatibility (Story 2) | **Resolved by f-string choice.** `print(f'...')` raises `SyntaxError` on any Python < 3.6, including all Python 2.x interpreters. Story 2's expected failure is guaranteed, not incidental. |
| Python 3.8 minimum (NFR-1 / AC-7) | f-strings are supported from Python 3.6+; the minimum spec version (3.8) is well above that threshold. Verified in Task 4 version matrix step. |
| Cross-platform output (NFR-4 / AC-7) | `print()` uses the platform line separator, but stdout diff in Task 4 uses `echo` which outputs `\n`. On Windows, `echo` in bash/WSL also outputs `\n`. Script output is `Hello, World!\n` on all platforms. Explicit multi-platform run is noted as a stretch goal; CI enforcement is out of scope per spec. |
| Stale `.py` artifacts (AC-2) | Task 1 removes `hello_world.py` with `rm -f` (no error if absent) and audits for any other `.py` files at the project root before implementation begins. |
