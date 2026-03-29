"""Test that hello_world.py exits with code 0 (AC-4)."""

import subprocess
import sys


def test_exit_code_is_zero():
    """Running hello_world.py should exit with code 0."""
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, f"Expected exit code 0, got {result.returncode}"


def test_exit_code_nonzero_on_missing_file():
    """Running a nonexistent script should exit with non-zero code (edge case)."""
    result = subprocess.run(
        [sys.executable, "nonexistent_script.py"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode != 0
