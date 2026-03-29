import re
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


class _StyleCollector(HTMLParser):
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


def _hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    hex_color = hex_color.lstrip("#")
    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    return r, g, b


def _linearize(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb(hex_color)
    return 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)


def _contrast_ratio(color1: str, color2: str) -> float:
    l1 = _relative_luminance(color1)
    l2 = _relative_luminance(color2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def test_contrast_ratio_meets_wcag_aa():
    css = _get_style_css()

    h1_match = re.search(r"h1\s*\{[^}]*color\s*:\s*(#[0-9a-fA-F]{6})", css)
    assert h1_match, "h1 must have a hex color defined"
    h1_color = h1_match.group(1)

    bg_match = re.search(r"body\s*\{[^}]*background(?:-color)?\s*:\s*(#[0-9a-fA-F]{6})", css)
    bg_color = bg_match.group(1) if bg_match else "#ffffff"

    ratio = _contrast_ratio(h1_color, bg_color)
    assert ratio >= 4.5, (
        f"WCAG AA requires contrast ratio >= 4.5:1, got {ratio:.2f}:1 "
        f"for {h1_color} on {bg_color}"
    )


def test_contrast_ratio_edge_case_pure_black():
    ratio = _contrast_ratio("#000000", "#ffffff")
    assert abs(ratio - 21.0) < 0.01, f"Expected 21.0:1, got {ratio:.4f}:1"
