"""Themes and layout together: role boxes, role styles that size stacked text, theme switches and exports."""

import io

import pytest

import vecscript as vs

from .conftest import card

EMU_PER_PX = 9525


def test_surface_background_and_child_roles_are_written():
    doc, stack = card()
    text = doc.to_string()
    assert stack.box.classes == ["role-surface"]
    for role in ("surface", "title", "text", "accent"):
        assert f".role-{role}" in text


def test_stacked_text_is_measured_with_the_theme_role_size():
    doc, stack = card()
    title = stack[0]
    themed = doc.theme.replace(fonts={"sizes": {"title": 48}})
    small = vs.io.parse(doc.to_string()).find(vs.Rect)
    doc.theme = themed
    large = vs.io.parse(doc.to_string()).find(vs.Rect)
    assert title.get("font-size") is None
    assert float(large.get("height")) > float(small.get("height"))


def test_text_without_a_font_size_stacks_at_the_default_size():
    a, b = vs.text("one"), vs.text("two")
    vs.VStack(a, b, gap=2)
    a_box, b_box = a.bbox, b.bbox
    assert not a_box.empty and not b_box.empty
    assert b_box.y > a_box.y + a_box.height


@pytest.mark.parametrize("theme", [vs.themes.get("default").dark, vs.themes.get("print")])
def test_theme_switch_restyles_without_moving_shapes(theme):
    doc, stack = card()
    bar = stack[2]
    before = bar.bbox
    assert not before.empty
    doc.theme = theme
    text = doc.to_string()
    assert theme.palette.surface.hex in text
    assert bar.bbox.x == before.x


@pytest.mark.parametrize("theme", [vs.themes.get("default").dark, vs.themes.get("print")])
def test_exports_place_the_laid_out_shapes_alike(theme):
    pptx = pytest.importorskip("pptx")
    doc = vs.Document(200, 100, theme=theme)
    first, second = vs.rect(0, 0, 40, 10).as_role("success"), vs.rect(0, 0, 20, 10).as_role("shape")
    stack = vs.HStack(first, second, gap=10, padding=5, fill="surface").translate(20, 30)
    doc += stack
    expected = [20.0, 30.0, 80.0, 20.0, 25.0, 35.0, 40.0, 10.0, 75.0, 35.0, 20.0, 10.0]

    pdf = vs.Document.from_string(doc.export("pdf"), "pdf")
    boxes = [path.bbox for path in pdf.root.iter("path")]
    assert [v for b in boxes for v in (b.x, b.y, b.width, b.height)] == pytest.approx(expected)

    slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
    placed = [v / EMU_PER_PX for s in slide.shapes for v in (s.left, s.top, s.width, s.height)]
    assert placed == pytest.approx(expected)

    pixels = doc.rasterize()
    background = pixels[0, 0]
    success = theme.palette.success
    assert tuple(pixels[40, 45, :3]) == pytest.approx(success.rgb, abs=1 / 255)
    assert tuple(pixels[25, 10]) == pytest.approx(tuple(background), abs=1e-6)


def test_bounds_before_output_agree_with_the_output():
    doc, stack = card()
    title = stack[0]
    height = title.bbox.height
    doc.theme = doc.theme.replace(fonts={"sizes": {"title": 48}})
    assert title.bbox.height > height
    written = vs.io.parse(doc.to_string()).find(vs.Rect)
    box = stack.box.bbox
    assert not box.empty
    assert (float(written.get("width")), float(written.get("height"))) == pytest.approx((box.width, box.height), abs=1e-3)
