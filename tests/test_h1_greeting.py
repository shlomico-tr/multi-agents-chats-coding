from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


class _BodyCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self._in_body = False
        self._in_h1 = False
        self.body_children = []
        self.h1_texts = []

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self._in_body = True
        elif self._in_body:
            self.body_children.append(tag)
            if tag == "h1":
                self._in_h1 = True
                self.h1_texts.append("")

    def handle_endtag(self, tag):
        if tag == "body":
            self._in_body = False
        elif tag == "h1":
            self._in_h1 = False

    def handle_data(self, data):
        if self._in_h1:
            self.h1_texts[-1] += data


def _parse():
    content = INDEX.read_text()
    parser = _BodyCollector()
    parser.feed(content)
    return parser


def test_exactly_one_h1():
    parser = _parse()
    assert len(parser.h1_texts) == 1, (
        f"Expected exactly one <h1>, found {len(parser.h1_texts)}"
    )


def test_h1_text_content():
    parser = _parse()
    assert parser.h1_texts and parser.h1_texts[0] == "Hello, World!", (
        f'Expected <h1> text "Hello, World!", got "{parser.h1_texts[0] if parser.h1_texts else ""}"'
    )


def test_body_sole_child_is_h1():
    parser = _parse()
    assert parser.body_children == ["h1"], (
        f"Expected <body> to have exactly one child <h1>, got {parser.body_children}"
    )
