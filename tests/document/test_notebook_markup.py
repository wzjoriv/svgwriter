import re

import svgwriter as svg
from svgwriter._internal._drawable import notebook_markup


def _drawing(color: str) -> svg.Document:
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal(color, "white"))
    dot = doc.circle(10, 10, 4, id="dot")
    dot.animate.fade_in(1)
    doc.circle(30, 10, 4).append(svg.Animate(attribute_name="r", from_=4, to=8, dur="1s", begin="dot.end"))
    return doc


def test_two_drawings_on_one_page_share_no_ids():
    first, second = _drawing("red")._repr_svg_(), _drawing("blue")._repr_svg_()
    assert not set(re.findall(r'id="([^"]+)"', first)) & set(re.findall(r'id="([^"]+)"', second))


def test_every_reference_follows_its_id():
    markup = _drawing("red")._repr_svg_()
    ids = set(re.findall(r'id="([^"]+)"', markup))
    assert set(re.findall(r"url\(#([^)]+)\)", markup)) <= ids
    assert re.search(r'begin="(s[0-9a-f]+-dot)\.end"', markup)


def test_saved_files_keep_their_ids():
    doc = _drawing("red")
    assert 'id="dot"' in doc.to_string() and 'id="dot"' not in doc._repr_svg_()


def test_markup_without_ids_is_only_made_ascii():
    assert notebook_markup('<svg><text>é</text></svg>') == "<svg><text>&#233;</text></svg>"


def test_theme_role_classes_are_scoped_per_drawing():
    def themed(name: str) -> str:
        doc = svg.Document(width=60, height=30, theme=name)
        doc.text("Hi", x=5, y=20).as_role("title")
        return doc._repr_svg_()

    dark, light = themed("dark"), themed("light")
    classes = [set(re.findall(r'class="([^"]+)"', markup)) for markup in (dark, light)]
    assert not classes[0] & classes[1]
    for markup, names in zip((dark, light), classes, strict=True):
        assert all(f".{name}" in markup for name in names)


def _without_css(markup: str) -> str:
    """The markup as a sanitizing viewer (GitHub's notebook preview) shows it: no sheets, no style attributes."""
    return re.sub(r'\sstyle="[^"]*"', "", re.sub(r"<style[^>]*>.*?</style>", "", markup, flags=re.S))


def test_theme_and_inline_styles_survive_viewers_that_strip_css():
    doc = svg.Document(width=60, height=30, theme="dark")
    doc.rect(0, 0, 60, 30).as_role("background")
    doc.text("Hi", x=5, y=20, style="fill:red;font-size:12px").as_role("title")
    markup = doc._repr_svg_()
    stripped = _without_css(markup)
    assert re.search(r'<rect[^>]* fill="#', stripped)
    assert re.search(r'<text[^>]* fill="red"', stripped) and 'font-size="12px"' in stripped
    assert "<style" in markup and 'style="fill:red' in markup


def test_hover_rules_stay_css_only():
    doc = svg.Document(width=20, height=20)
    group = doc.group(id="button")
    group.rect(0, 0, 20, 20, fill="red")
    markup = notebook_markup(doc.to_string().replace("<rect", "<style>#button:hover { opacity:0.5 }</style><rect", 1))
    assert ":hover" in markup and 'opacity="0.5"' not in markup
