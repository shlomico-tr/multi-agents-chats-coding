import subprocess
import sys


def test_hello_world_output():
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True, text=True
    )
    assert result.stdout == "Hello World\n"
    assert result.returncode == 0


def test_hello_world_no_stderr():
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True, text=True
    )
    assert result.stderr == ""


def test_hello_world_file_content():
    with open("hello_world.py", "r", encoding="utf-8") as f:
        content = f.read()
    assert content.strip() == 'print("Hello World")'


def test_hello_world_no_bom():
    with open("hello_world.py", "rb") as f:
        first_bytes = f.read(3)
    assert first_bytes != b"\xef\xbb\xbf", "File must not have UTF-8 BOM"


def test_exit_code_is_zero():
    """AC-2: process exits with code 0 and no exception is raised."""
    result = subprocess.run(
        [sys.executable, "hello_world.py"],
        capture_output=True, text=True
    )
    assert result.returncode == 0, f"Expected exit code 0, got {result.returncode}"
    assert "Traceback" not in result.stderr, "No exception should be raised"
    assert "Error" not in result.stderr, "No error output expected"


def test_stdout_redirect_single_line(tmp_path):
    """AC-6: stdout redirect produces file with exactly 'Hello World' and single trailing newline."""
    out_file = tmp_path / "out.txt"
    with open(out_file, "w") as f:
        result = subprocess.run(
            [sys.executable, "hello_world.py"],
            stdout=f, stderr=subprocess.PIPE, text=True
        )
    assert result.returncode == 0

    content = out_file.read_text(encoding="utf-8")
    # Exactly "Hello World\n" — no leading/trailing whitespace beyond the newline
    assert content == "Hello World\n", f"Expected 'Hello World\\n', got {content!r}"
    # Single line only
    lines = content.splitlines()
    assert len(lines) == 1, f"Expected 1 line, got {len(lines)}: {lines}"
    assert lines[0] == "Hello World", f"Expected 'Hello World', got {lines[0]!r}"
