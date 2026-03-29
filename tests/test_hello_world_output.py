"""Tests for hello_world.py stdout output verification."""
import subprocess
import sys


def test_stdout_is_exactly_hello_world():
    """AC-1: stdout must be exactly 'Hello, World!\n'."""
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True,
        text=True,
    )
    assert result.stdout == "Hello, World!\n"


def test_stderr_is_empty():
    """AC-1: nothing on stderr."""
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True,
        text=True,
    )
    assert result.stderr == ""


def test_exit_code_is_zero():
    """AC-4: exit code 0."""
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
