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


def test_charset_meta():
    _, parser = _parse()
    meta_tags = [t for t in parser.tags if isinstance(t, tuple) and t[0] == "meta"]
    assert any(t[1].get("charset") == "UTF-8" for t in meta_tags), \
        '<meta charset="UTF-8"> not found in <head>'


def test_viewport_meta():
    _, parser = _parse()
    meta_tags = [t for t in parser.tags if isinstance(t, tuple) and t[0] == "meta"]
    assert any(
        t[1].get("name") == "viewport" and
        t[1].get("content") == "width=device-width, initial-scale=1"
        for t in meta_tags
    ), '<meta name="viewport" content="width=device-width, initial-scale=1"> not found in <head>'


class _TitleCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self._in_head = False
        self._in_title = False
        self.title_text = None

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self._in_head = True
        elif tag == "title" and self._in_head:
            self._in_title = True
            self.title_text = ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "head":
            self._in_head = False

    def handle_data(self, data):
        if self._in_title:
            self.title_text = (self.title_text or "") + data


def test_title_exists_in_head():
    content = INDEX.read_text()
    parser = _TitleCollector()
    parser.feed(content)
    assert parser.title_text is not None, "<title> element must exist inside <head>"


def test_title_non_empty():
    content = INDEX.read_text()
    parser = _TitleCollector()
    parser.feed(content)
    assert parser.title_text and parser.title_text.strip(), "<title> must have non-empty text"


def test_title_text_matches():
    content = INDEX.read_text()
    parser = _TitleCollector()
    parser.feed(content)
    assert parser.title_text == "Hello, World!", \
        f'<title> text must be "Hello, World!", got "{parser.title_text}"'
