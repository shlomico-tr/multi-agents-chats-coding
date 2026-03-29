[
  {
    "phase_title": "Phase 1: Deliver the script",
    "phase_order": 0,
    "tasks": [
      {
        "title": "Clean repo state — remove stale hello_world.py and audit for other .py files",
        "description": "Run `rm -f hello_world.py` to remove any pre-existing file without failing if it is absent. Then run `ls *.py 2>/dev/null` and confirm the output is empty — no `.py` files should remain at the project root before implementation begins. If any unexpected `.py` file is found, remove it or raise a blocker before proceeding. This establishes the clean starting state required for the TDD red step and satisfies the AC-2 precondition.",
        "assigned_to": "dev"
      },
      {
        "title": "Confirm TDD red step — assertion fails before file exists",
        "description": "Run `python3 hello_world.py | diff - <(echo 'Hello, World!')` before the file has been written. Verify the command exits non-zero (python3 errors because the file is absent). Record the non-zero exit as confirmation that the red step is valid. This step must be completed by Dev and confirmed complete before Task 3 begins — it is a hard prerequisite, not a parallel activity.",
        "assigned_to": "dev"
      },
      {
        "title": "Write spec-compliant hello_world.py",
        "description": "Create `hello_world.py` at the project root with exactly the following content:\n\n```python\nif __name__ == '__main__':\n    print(f'Hello, World!')\n```\n\nThe f-string is intentional and required (see plan.md): it guarantees a SyntaxError on any Python < 3.6, making Story 2's expected failure deterministic. The file must be UTF-8 without BOM, with a single trailing newline, no trailing whitespace, and no imports. This is 2 executable lines — well within the 10-line NFR-3 limit.",
        "assigned_to": "dev"
      },
      {
        "title": "Verify all acceptance criteria",
        "description": "Run each check in order and confirm it passes before marking this task complete:\n\n**AC-1 / AC-4 (correct output, exit code 0):**\n`python3 hello_world.py | diff - <(echo 'Hello, World!')` — must exit 0 with no diff output.\n\n**AC-2 (exactly one .py file at project root):**\n`ls *.py` — output must be exactly `hello_world.py` and nothing else.\n\n**AC-5 (no third-party import statements in file):**\n`grep -n '^import\\|^from' hello_world.py` — must return empty (no matches).\n\n**AC-6 (execution under 1 second):**\n`time python3 hello_world.py` — wall-clock time must be < 1 second.\n\n**AC-7 (Python 3.8, 3.11, 3.12 compatibility):**\nRun `python3.8 hello_world.py | diff - <(echo 'Hello, World!')`, `python3.11 hello_world.py | diff - <(echo 'Hello, World!')`, and `python3.12 hello_world.py | diff - <(echo 'Hello, World!')` — each must exit 0. If a specific version binary is unavailable in the environment, document which versions were tested and flag the missing one as a known gap.\n\n**Story 2 (Python 2 failure):**\nIf `python` resolves to a Python 2 interpreter, run `python hello_world.py` and confirm it exits non-zero with a SyntaxError. If Python 2 is not available, note this and confirm the f-string syntax guarantee covers the requirement by construction.",
        "assigned_to": "qa"
      },
      {
        "title": "Confirm no dependency manifests exist",
        "description": "Inspect the repository root and any sub-directories for dependency manifest files: `requirements.txt`, `Pipfile`, `Pipfile.lock`, `pyproject.toml`, `setup.py`, `setup.cfg`, `poetry.lock`. Confirm none are present, or that any present files declare zero third-party packages. This satisfies AC-3 (stdlib only, zero external dependencies).",
        "assigned_to": "qa"
      }
    ]
  }
]
