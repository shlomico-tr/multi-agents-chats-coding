"""Test that hello_world.py has exactly 1 non-blank, non-comment line (AC-5 / NFR-3)."""

import subprocess


def test_line_count_is_one():
    """Non-blank, non-comment line count must be exactly 1."""
    result = subprocess.run(
        ["grep", "-cEv", r"^\s*(#|$)", "hello_world.py"],
        capture_output=True,
        text=True,
    )
    count = int(result.stdout.strip())
    assert count == 1, f"Expected 1 non-blank non-comment line, got {count}"


def test_line_count_within_limit():
    """Non-blank, non-comment line count must be 10 or fewer (NFR-3)."""
    result = subprocess.run(
        ["grep", "-cEv", r"^\s*(#|$)", "hello_world.py"],
        capture_output=True,
        text=True,
    )
    count = int(result.stdout.strip())
    assert count <= 10, f"Expected ≤10 non-blank non-comment lines, got {count}"
