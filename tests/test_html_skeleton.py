from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


def test_index_html_exists():
    assert INDEX.is_file(), "index.html must exist at the project root"


class _SkeletonCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_decl(self, decl):
        self.tags.append(decl.lower())

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _parse():
    content = INDEX.read_text()
    parser = _SkeletonCollector()
    parser.feed(content)
    return content, parser


def test_doctype_present():
    content, _ = _parse()
    assert "<!doctype html>" in content.lower(), "<!DOCTYPE html> must be present"


def test_html_lang_en():
    _, parser = _parse()
    html_tags = [item for item in parser.tags if isinstance(item, tuple) and item[0] == "html"]
    assert html_tags, "<html> element must be present"
    assert html_tags[0][1].get("lang") == "en", '<html> must have lang="en"'


def test_head_element():
    _, parser = _parse()
    assert any(
        isinstance(t, tuple) and t[0] == "head" for t in parser.tags
    ), "<head> element must be present"


def test_body_element():
    _, parser = _parse()
    assert any(
        isinstance(t, tuple) and t[0] == "body" for t in parser.tags
    ), "<body> element must be present"


def test_no_script_tags():
    _, parser = _parse()
    assert not any(
        isinstance(t, tuple) and t[0] == "script" for t in parser.tags
    ), "No <script> tags are allowed (NFR-07)"
