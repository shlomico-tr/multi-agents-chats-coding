import subprocess
import sys


def test_stdout_output():
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True,
        text=True,
    )
    assert result.stdout == "Hello, World!\n"
    assert result.stderr == ""
    assert result.returncode == 0
