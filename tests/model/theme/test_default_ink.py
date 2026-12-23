"""Lines nothing strokes are drawn in the theme's foreground color when the document is written."""

import numpy as np

import svgwriter as svg


def _doc() -> svg.Document:
    return svg.Document(20, 20)


def test_a_line_without_stroke_is_drawn_in_the_foreground():
    doc = _doc()
    doc.line(0, 10.5, 20, 10.5)
    text = doc.to_string()
    assert "role-ink" in text
    assert f"stroke:{doc.theme.palette.foreground.hex}" in text
    pixels = np.asarray(doc.rasterize(background="white"))
    assert pixels[10, 10, :3].sum() < 1.5


def test_polylines_and_open_paths_get_it_too_but_closed_paths_do_not():
    doc = _doc()
    doc.polyline([(0, 0), (5, 5)])
    doc.path().move_to(0, 0).line_to(5, 5)
    doc.path().move_to(0, 0).line_to(5, 5).close()
    doc.rect(0, 0, 5, 5)
    assert doc.to_string().count('class="role-ink"') == 2


def test_the_foreground_follows_the_theme():
    doc = _doc()
    doc.line(0, 10, 20, 10)
    light = doc.to_string()
    doc.theme = svg.themes.get("default").dark
    dark = doc.to_string()
    assert doc.theme.palette.foreground.hex in dark
    assert dark != light


def test_anything_that_strokes_is_left_as_it_was():
    doc = _doc()
    doc.line(0, 0, 5, 5, stroke="red")
    doc.line(0, 0, 5, 5, stroke="none")
    doc.line(0, 0, 5, 5, style="stroke: blue")
    doc.line(0, 0, 5, 5).as_role("grid")
    with doc.group(stroke="green"):
        doc.line(0, 0, 5, 5)
    with doc.group().as_role("outline"):
        doc.line(0, 0, 5, 5)
    animated = doc.line(0, 0, 5, 5)
    animated.add(svg.Animate(attribute_name="stroke", from_="red", to="blue", dur="1s"))
    assert "role-ink" not in doc.to_string()


def test_a_stroke_width_that_is_set_is_kept():
    doc = _doc()
    doc.line(0, 0, 5, 5, stroke_width=4)
    text = doc.to_string()
    assert 'stroke-width="4"' in text
    assert "stroke-width:" not in text


def test_the_rule_is_not_written_when_every_line_has_a_stroke():
    doc = _doc()
    doc.line(0, 0, 5, 5, stroke="red")
    assert "role-ink" not in doc.to_string()
    assert "<style" not in doc.to_string()


def test_styling_set_later_still_wins_and_the_tree_is_not_changed():
    doc = _doc()
    line = doc.line(0, 0, 5, 5)
    assert "role-ink" in doc.to_string()
    assert line.get("class") is None
    line.stroke = "red"
    assert "role-ink" not in doc.to_string()


def test_a_class_a_line_already_has_is_kept():
    doc = _doc()
    line = doc.line(0, 0, 5, 5, class_="mine")
    assert 'class="mine role-ink"' in doc.to_string()
    assert line.get("class") == "mine"


def test_definitions_are_stroked_where_they_are_used():
    doc = _doc()
    doc.define(svg.Line(0, 0, 5, 5, id="rule"))
    doc.use("rule", stroke="red")
    assert "role-ink" not in doc.to_string()


def test_an_element_on_its_own_writes_what_it_always_did():
    assert str(svg.Line(0, 0, 3, 4)) == '<line x1="0" y1="0" x2="3" y2="4"/>'
