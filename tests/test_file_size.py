from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

MAX_BYTES = 5120


def test_index_html_exists():
    assert INDEX.is_file(), f"{INDEX.name} must exist"


def test_file_size_within_budget():
    size = INDEX.stat().st_size
    assert size <= MAX_BYTES, (
        f"{INDEX.name} is {size} bytes, exceeds {MAX_BYTES}-byte budget"
    )
