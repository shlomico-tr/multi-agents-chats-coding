import re
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


class _StyleCollector(HTMLParser):
    """Extract CSS text from <style> blocks inside <head>."""

    def __init__(self):
        super().__init__()
        self._in_head = False
        self._in_style = False
        self.style_text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self._in_head = True
        elif tag == "style" and self._in_head:
            self._in_style = True

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False
        elif tag == "head":
            self._in_head = False

    def handle_data(self, data):
        if self._in_style:
            self.style_text += data


def _get_style_css() -> str:
    content = INDEX.read_text()
    parser = _StyleCollector()
    parser.feed(content)
    return parser.style_text


def test_style_block_exists_in_head():
    css = _get_style_css()
    assert css.strip(), "<style> block must exist inside <head> with CSS content"


def test_universal_reset_margin():
    css = _get_style_css()
    assert re.search(r"\*\s*\{[^}]*margin\s*:\s*0", css), \
        "Universal reset must include margin: 0"


def test_universal_reset_padding():
    css = _get_style_css()
    assert re.search(r"\*\s*\{[^}]*padding\s*:\s*0", css), \
        "Universal reset must include padding: 0"


def test_universal_reset_box_sizing():
    css = _get_style_css()
    assert re.search(r"\*\s*\{[^}]*box-sizing\s*:\s*border-box", css), \
        "Universal reset must include box-sizing: border-box"


def test_body_display_flex():
    css = _get_style_css()
    assert re.search(r"body\s*\{[^}]*display\s*:\s*flex", css), \
        "body must have display: flex"


def test_body_justify_content_center():
    css = _get_style_css()
    assert re.search(r"body\s*\{[^}]*justify-content\s*:\s*center", css), \
        "body must have justify-content: center"


def test_body_align_items_center():
    css = _get_style_css()
    assert re.search(r"body\s*\{[^}]*align-items\s*:\s*center", css), \
        "body must have align-items: center"


def test_body_min_height_100vh():
    css = _get_style_css()
    assert re.search(r"body\s*\{[^}]*min-height\s*:\s*100vh", css), \
        "body must have min-height: 100vh"


def test_h1_system_font_stack():
    css = _get_style_css()
    assert re.search(
        r"h1\s*\{[^}]*font-family\s*:[^;]*(-apple-system|BlinkMacSystemFont|Segoe UI)", css
    ), "h1 must use a system font stack"


def test_h1_font_size():
    css = _get_style_css()
    assert re.search(r"h1\s*\{[^}]*font-size\s*:\s*2\.5rem", css), \
        "h1 must have font-size: 2.5rem"


def test_h1_font_weight():
    css = _get_style_css()
    assert re.search(r"h1\s*\{[^}]*font-weight\s*:\s*700", css), \
        "h1 must have font-weight: 700"


def test_h1_color():
    css = _get_style_css()
    assert re.search(r"h1\s*\{[^}]*color\s*:\s*#1a1a2e", css), \
        "h1 must have color: #1a1a2e"
