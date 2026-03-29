# Implementation Plan: Hello World Python Script

## Architecture Overview

A single-file Python script with no runtime dependencies, no I/O beyond stdout, and no external state. The "system" is one function call wrapped in a `__main__` guard.

```
hello_world.py
└── __main__ guard
    └── print(f"Hello, World!")
```

No components interact. No build step. No deployment artifact beyond the file itself.

---

## Technology Choices

| Choice | Rationale |
|--------|-----------|
| **Python 3.8+ (stdlib only)** | Spec mandates Python 3.8+ with zero third-party dependencies. `print()` is a built-in; no imports needed. Python 3.8 is the oldest supported release that is still broadly available on LTS distributions as of 2026. |
| **`print()` built-in** | Writes to `sys.stdout` by default, appends `\n`, and is cross-platform. No manual `sys.stdout.write` + `flush` required — `print` handles the newline and the implicit flush on normal exit. |
| **f-string literal** | `f"Hello, World!"` is semantically identical to `"Hello, World!"` at runtime on Python 3.6+. On Python 2 it is a `SyntaxError` at parse time, satisfying Story 2's requirement for a clear failure when invoked under Python 2. Zero runtime cost; no import required. |
| **`if __name__ == "__main__":` guard** | Makes the file importable without side effects. Although the spec does not require importability, the guard is a zero-cost Python idiom that prevents surprising behaviour if the file is ever imported rather than executed directly. |
| **No `#!/usr/bin/env python3` shebang** | The spec mandates invocation via `python3 hello_world.py`, not direct execution. A shebang would be harmless but out of scope per NFR-3 (keep it minimal). |

---

## Component Breakdown

### `hello_world.py`

| Attribute | Detail |
|-----------|--------|
| **Responsibility** | Emit `Hello, World!\n` to stdout and exit `0`. |
| **Interfaces** | Input: none. Output: stdout string `Hello, World!\n`. Exit code: `0`. |
| **Dependencies** | None (stdlib only). |
| **Constraints** | ≤ 10 executable lines (NFR-3). Compatible with CPython 3.8–3.12+ (NFR-1). Raises `SyntaxError` on Python 2 (Story 2). |

---

## Implementation Phases

### Phase 1 — Deliver the script

**Goal**: Produce a correct, spec-compliant `hello_world.py`.

| Task | Description | Acceptance |
|------|-------------|------------|
| T-1.0 | Remove the existing `hello_world.py` from the project root (`rm hello_world.py`). This clears the pre-existing non-compliant file (no `__main__` guard, no f-string) so the TDD sequence starts from a known-absent state. | `hello_world.py` does not exist at project root; `ls hello_world.py` exits non-zero. |
| T-1.1 | Run the shell assertion before the file exists: `python3 hello_world.py \| diff - <(echo 'Hello, World!')`. Confirm the command exits non-zero. | Assertion fails — file absent, `python3` exits non-zero. TDD red step confirmed. |
| T-1.2 | Write `hello_world.py` with a `__main__` guard and `print(f"Hello, World!")`. | File exists at project root; content matches template below. |
| T-1.3 | Run the shell assertion from T-1.1: `python3 hello_world.py \| diff - <(echo 'Hello, World!')`. | Command exits `0`; diff reports no differences. Covers AC-1, AC-4. |
| T-1.4 | Confirm no dependency manifests exist in the repository. | AC-3 |

**Deliverable**: `hello_world.py` at the project root.

---

## Data Models / Schemas

Not applicable. The script holds no state and manages no data.

---

## API Design

Not applicable. The script has no network interface, no CLI flags, and no programmatic API surface.

---

## File Template

```python
if __name__ == "__main__":
    print(f"Hello, World!")
```

Executable line count: **2** (well within the 10-line NFR-3 limit).

---

## Risk Considerations

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| **Line-ending divergence on Windows** | Low | `print()` uses the platform's default line ending. The spec requires identical *stdout content* (`Hello, World!\n`) — on Windows, Python's text mode translates `\n` to `\r\n` in the terminal but this is transparent to any downstream pipe or redirect. If strict `\n` is required in binary comparison, invoke with `PYTHONIOENCODING=utf-8` or open stdout in binary mode — but this is out of scope per the spec. |
| **Python 2 invoked accidentally** | Low | The f-string literal `f"Hello, World!"` is a `SyntaxError` on Python 2, producing a clear failure at parse time. Story 2 is satisfied without any runtime version check or additional import. |
| **Trailing whitespace or BOM in file** | Low | Ensure the file is saved as UTF-8 without BOM and without trailing spaces. Any standard editor default is sufficient. |
