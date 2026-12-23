import re
import warnings

import numpy as np

import svgwriter as svg
from svgwriter._internal._pictured import notebook_markup


def _drawing(color: str) -> svg.Document:
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal(color, "white"))
    dot = doc.circle(10, 10, 4, id="dot")
    dot.animate.fade_in(1)
    doc.circle(30, 10, 4).add(svg.Animate(attribute_name="r", from_=4, to=8, dur="1s", begin="dot.end"))
    return doc


def test_two_drawings_on_one_page_share_no_ids():
    first, second = _drawing("red")._repr_svg_(), _drawing("blue")._repr_svg_()
    assert not set(re.findall(r'id="([^"]+)"', first)) & set(re.findall(r'id="([^"]+)"', second))


def test_every_reference_follows_its_id():
    markup = _drawing("red")._repr_svg_()
    ids = set(re.findall(r'id="([^"]+)"', markup))
    assert set(re.findall(r"url\(#([^)]+)\)", markup)) <= ids
    assert re.search(r'begin="(s[0-9a-f]+_dot)\.end"', markup)


def test_saved_files_keep_their_ids():
    doc = _drawing("red")
    assert 'id="dot"' in doc.to_string() and 'id="dot"' not in doc._repr_svg_()


def test_markup_without_ids_is_only_made_ascii():
    assert notebook_markup('<svg><text>é</text></svg>') == "<svg><text>&#233;</text></svg>"


def test_theme_role_classes_are_scoped_per_drawing():
    def themed(name: str | svg.Theme) -> str:
        doc = svg.Document(width=60, height=30, theme=name)
        doc.text("Hi", x=5, y=20).as_role("title")
        return doc._repr_svg_()

    dark, light = themed(svg.themes.get("default").dark), themed("default")
    classes = [set(re.findall(r'class="([^"]+)"', markup)) for markup in (dark, light)]
    assert not classes[0] & classes[1]
    for markup, names in zip((dark, light), classes, strict=True):
        assert all(f".{name}" in markup for name in names)


def _without_css(markup: str) -> str:
    """The markup as a sanitizing viewer (GitHub's notebook preview) shows it: no sheets, no style attributes."""
    return re.sub(r'\sstyle="[^"]*"', "", re.sub(r"<style[^>]*>.*?</style>", "", markup, flags=re.S))


def test_theme_and_inline_styles_survive_viewers_that_strip_css():
    doc = svg.Document(width=60, height=30, color_scheme="dark")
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


def _as_github_shows(markup: str) -> str:
    """The markup as GitHub's notebook preview keeps it: no sheets, empty filters, no animation from/to."""
    markup = re.sub(r"<style[^>]*>.*?</style>", "", markup, flags=re.S)
    markup = re.sub(r"</?fe\w+[^>]*>", "", markup)
    return re.sub(r'(<animate\b[^>]*?)\s(?:from|to)="[^"]*"', r"\1", markup)


def test_filtered_elements_show_unfiltered_where_filters_are_emptied():
    doc = svg.Document(width=60, height=30)
    doc.text("Hi", x=5, y=20, fill="red", filter=svg.Filter(svg.elements.FeGaussianBlur(std_deviation=2)))
    markup = doc._repr_svg_()
    assert not re.search(r'<text[^>]* filter=', markup)
    name = re.search(r'<text[^>]* class="([^"]+)"', markup)[1]
    assert re.search(rf"\.{name}\{{filter:url\(#s[0-9a-f]+_filter1\)\}}", markup)
    assert " filter=" not in re.search(r"<text[^>]*>", _as_github_shows(markup))[0]


def test_paint_references_carry_a_representative_fallback():
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal("red", "blue"), stroke="url(#missing)")
    markup = doc._repr_svg_()
    assert re.search(r'fill="url\(#s[0-9a-f]+_linearGradient1\) #800080"', markup)
    assert 'stroke="url(#missing)"' in markup


def test_pattern_fallback_is_its_most_used_color():
    markup = notebook_markup(
        '<svg xmlns="http://www.w3.org/2000/svg"><pattern id="p" width="4" height="4">'
        '<rect fill="red"/><rect fill="red"/><rect fill="blue"/></pattern><rect fill="url(#p)"/></svg>')
    assert re.search(r'fill="url\(#s[0-9a-f]+_p\) red"', markup)


def test_paint_fallbacks_read_back_and_render():
    from svgwriter.model.color import PaintRef, parse_paint

    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal("red", "blue"))
    markup = doc._repr_svg_()
    paint = parse_paint(str(next(svg.io.parse(markup).iter("rect")).attributes["fill"]))
    assert isinstance(paint, PaintRef) and paint.fallback.svg_value() == "#800080"
    pixels = svg.Document.from_string(markup).rasterize()
    assert np.allclose(pixels, doc.rasterize(), atol=1 / 255) and pixels[10, 2, 0] > 0.9
    lost = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4">'
                                    '<rect width="4" height="4" fill="url(#gone) #00ff00"/></svg>')
    assert np.allclose(lost.rasterize()[2, 2], (0, 1, 0, 1), atol=1 / 255)


def test_from_to_animations_become_values_sanitizers_keep():
    markup = _drawing("red")._repr_svg_()
    assert 'values="4;8"' in markup and ' from="4"' not in markup


def test_event_timing_ids_have_no_hyphen():
    doc = svg.Document(width=100, height=40)
    key = doc.rect(0, 0, 20, 20)
    doc.circle(60, 20, 8).animate.on("click", key).fade_in(0.3)
    markup = doc._repr_svg_()
    begins = re.findall(r'begin="([^"]*)"', markup)
    assert begins and all("-" not in value.split(".")[0] for value in begins)


def test_components_with_styles_show_without_warnings() -> None:
    doc = svg.Document(400, 100)
    doc.add(svg.ui.ChatBubble("Hello there", time="9:41"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert "Hello there" in doc._repr_svg_()
