Plan written to `artifacts/cc62680f-17c3-44bd-89df-bcdad8533b21/plan.md`.

**Summary of decisions:**

- **Single phase, 5 tasks** — creation + 4 verification steps. No phase can depend on a later one because there is only one.
- **No `__main__` guard** — excluded because importability and testing are explicitly out of scope, and the guard would add a line with zero functional benefit for this spec.
- **No shebang** — would introduce platform inconsistency (path to `python3` differs on Linux vs macOS vs Windows), conflicting with NFR-4.
- **`print()` built-in** — the only correct tool; handles the trailing newline and cross-platform stdout behavior automatically.

The entire implementation is one line of code. The plan's substance is in the verification tasks (T1.2–T1.5), which map directly to acceptance criteria AC-1 through AC-5.