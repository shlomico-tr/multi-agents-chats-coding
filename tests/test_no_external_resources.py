import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


def _read_index():
    return INDEX.read_text()


def test_no_link_tags():
    content = _read_index()
    matches = re.findall(r"<link", content, re.IGNORECASE)
    assert len(matches) == 0, f"Found {len(matches)} <link> tag(s): file must have no external stylesheets"


def test_no_script_tags():
    content = _read_index()
    matches = re.findall(r"<script", content, re.IGNORECASE)
    assert len(matches) == 0, f"Found {len(matches)} <script> tag(s): file must have no JavaScript"


def test_no_img_tags():
    content = _read_index()
    matches = re.findall(r"<img", content, re.IGNORECASE)
    assert len(matches) == 0, f"Found {len(matches)} <img> tag(s): file must have no images"


def test_no_css_url_references():
    content = _read_index()
    matches = re.findall(r"url\(", content, re.IGNORECASE)
    assert len(matches) == 0, f"Found {len(matches)} url() reference(s): file must have no external CSS resources"


def test_no_external_tags_case_insensitive():
    content = _read_index()
    for pattern, label in [
        (r"<LINK", "<LINK>"),
        (r"<SCRIPT", "<SCRIPT>"),
        (r"<IMG", "<IMG>"),
        (r"<Link", "<Link>"),
        (r"<Script", "<Script>"),
        (r"<Img", "<Img>"),
    ]:
        assert re.search(pattern, content) is None, f"Found case-variant {label} tag in index.html"


def test_grep_count_is_zero():
    content = _read_index()
    count = len(re.findall(r"<link|<script|<img|url\(", content, re.IGNORECASE))
    assert count == 0, f"grep -cE equivalent found {count} match(es); expected 0"
