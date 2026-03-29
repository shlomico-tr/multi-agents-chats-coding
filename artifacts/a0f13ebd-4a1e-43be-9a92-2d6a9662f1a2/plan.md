Plan saved to `artifacts/f2d5c165-c00e-4b66-91b5-6c5e698e8f1a/plan.md`.

The plan is intentionally minimal to match the spec — the architecture is a single file, one `print()` call, and one implementation phase with three concrete tasks. Key decisions:

- **`print()` over `sys.stdout.write()`** — handles the trailing `\n` automatically, no import needed.
- **`if __name__ == "__main__"` guard** — zero runtime cost, correct convention, future-safe if ever imported.
- **No `__future__` imports** — spec explicitly accepts Python 2 failure; no compatibility shim warranted.
- **Single phase** — no ordering problem exists when there is only one deliverable.

The risk table flags the Windows line-ending nuance as the only non-trivial concern, and explains why `print()` is still the right call for this scope.