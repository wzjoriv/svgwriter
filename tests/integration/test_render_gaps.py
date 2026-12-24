"""Rendering gaps found by comparing raster output with a browser; each is a strict xfail until fixed."""

from __future__ import annotations

import math
from typing import cast

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.theme.plain import plain_family


def test_an_image_inside_a_mask_masks_by_its_luminance() -> None:
    doc = svg.Document(60, 60)
    mask = doc.mask(svg.Image(np.ones((4, 4, 3)), 0, 0, 30, 60), mask_units="userSpaceOnUse", x=0, y=0, width=60,
                    height=60)
    doc.rect(0, 0, 60, 60, fill="red", mask=mask)
    alpha = doc.rasterize()[..., 3]
    assert alpha[30, 5] == pytest.approx(1) and alpha[30, 45] == pytest.approx(0)


@pytest.mark.parametrize("where", ['transform="rotateY(60)"', 'style="transform: rotateY(60deg)"'])
def test_css_3d_transforms_in_a_file_are_drawn(where: str) -> None:
    doc = svg.Document.from_string(f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">'
                                   f'<rect width="10" height="10" {where}/></svg>')
    alpha = doc.rasterize()[..., 3]
    assert alpha[5, 2] == pytest.approx(1) and alpha[5, 8] == pytest.approx(0)  # rotateY(60) halves the width


CSS_3D = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect x="10" y="10" width="20" height="20" '
          'style="transform: perspective(40px) rotateX(40deg)"/><rect width="5" height="5" '
          'transform="matrix3d(1,0,0,0,0,1,0,0,0,0,1,0,30,30,0,1)"/></svg>')


def test_css_perspective_from_a_file_draws_like_the_python_api() -> None:
    doc = svg.Document.from_string(CSS_3D)
    built = svg.Document(40, 40)
    built.rect(10, 10, 20, 20).matrix3d = svg.Matrix3D.perspective(40) @ svg.Matrix3D.rotate_x(40)
    built.rect(0, 0, 5, 5).translate(30, 30)
    assert np.abs(doc.rasterize() - built.rasterize()).max() < 0.02


@pytest.mark.parametrize("format", ["eps", "pptx", "pdf"])
def test_css_3d_transforms_from_a_file_export(format: str) -> None:
    if format == "pptx":
        pytest.importorskip("pptx")
    assert svg.Document.from_string(CSS_3D).export(format)


SVG_IMAGE = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><image width="40" height="40" '
             'href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIx'
             'MCIgaGVpZ2h0PSIxMCI+PGNpcmNsZSBjeD0iNSIgY3k9IjUiIHI9IjUiIGZpbGw9InB1cnBsZSIvPjwvc3ZnPg=="/></svg>')


@pytest.mark.parametrize("format", ["pdf", "eps", "pptx"])
def test_a_document_with_an_embedded_svg_image_exports(format: str) -> None:
    if format == "pptx":
        pytest.importorskip("pptx")
    back = svg.Document.from_string(svg.Document.from_string(SVG_IMAGE).export(format), format=format).rasterize()
    assert back[5, 5, 0] == pytest.approx(0.5, abs=0.05) and back[5, 5, 1] == pytest.approx(0, abs=0.05)


@pytest.mark.parametrize("format", ["pptx", "eps"])
def test_a_repeating_gradient_keeps_repeating(format: str) -> None:
    if format == "pptx":
        pytest.importorskip("pptx")
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="20"><defs><linearGradient id="g" x1="0" x2="0.25" '
        'spreadMethod="repeat"><stop offset="0" stop-color="black"/><stop offset="1" stop-color="white"/>'
        '</linearGradient></defs><rect width="100" height="20" fill="url(#g)"/></svg>')
    back = svg.Document.from_string(doc.export(format), format=format).rasterize(pixels=(100, 20))
    assert back[10, 30, 0] == pytest.approx(doc.rasterize()[10, 30, 0], abs=0.1)


@pytest.mark.parametrize("format", ["pptx", "eps"])
def test_a_bounding_box_pattern_keeps_its_content(format: str) -> None:
    if format == "pptx":
        pytest.importorskip("pptx")
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="40"><defs><pattern id="q" width="0.25" '
        'height="0.5" patternContentUnits="objectBoundingBox"><rect width="0.1" height="0.25" fill="green"/>'
        '</pattern></defs><rect width="100" height="40" fill="url(#q)"/></svg>')
    back = svg.Document.from_string(doc.export(format), format=format).rasterize()
    assert back[5, 5, 1] == pytest.approx(doc.rasterize()[5, 5, 1], abs=0.1) and back[5, 5, 0] < 0.2


def test_stroked_text_keeps_its_outline_in_powerpoint() -> None:
    pytest.importorskip("pptx")
    import io
    import zipfile

    doc = svg.Document(100, 40)
    doc.text("Ab", x=5, y=30, font_size=24, fill="yellow", stroke="black", stroke_width=2)
    with zipfile.ZipFile(io.BytesIO(cast("bytes", doc.export("pptx")))) as deck:
        slide = deck.read("ppt/slides/slide1.xml").decode()
    assert '<a:ln w="' in slide and slide.index("<a:ln") < slide.index('<a:solidFill><a:srgbClr val="FFFF00"')


def test_typewriter_on_a_shape_says_it_types_text() -> None:
    with pytest.raises(TypeError, match="<text>.*not <rect>"):
        svg.rect(0, 0, 4, 4).animate.typewriter(1)


def test_unstyled_text_names_the_font_it_is_drawn_in() -> None:
    doc = svg.Document(40, 20)
    doc.text("a", x=0, y=10)
    family = plain_family(doc.root)
    assert f'font-family="{family}"' in doc.to_string() and doc.root.get("font-family") is None
    styled = svg.Document(40, 20)
    styled.text("a", x=0, y=10, font_family="serif")
    assert family not in styled.to_string()


def test_mixed_direction_text_in_pdf_keeps_each_glyph_in_place() -> None:
    pdfium = pytest.importorskip("pypdfium2")
    pytest.importorskip("uharfbuzz")
    doc = svg.Document(100, 30)
    doc.text("\u05e9\u05dc\u05d5\u05dd abc", x=95, y=20, font_size=14, direction="rtl")
    page = pdfium.PdfDocument(doc.export("pdf"))[0].render(scale=4 / 3).to_numpy()
    reference = (doc.rasterize(background="white")[..., :3] * 255).astype(int)
    columns = (page[..., :3].min(axis=2) < 128).any(axis=0)
    expected = (reference.min(axis=2) < 128).any(axis=0)
    assert (columns & expected).sum() > 0.8 * (columns | expected).sum()


RADIAL = ('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="60"><defs><radialGradient id="g" fx="0.3" '
          'fy="0.4" gradientTransform="rotate(20 0.5 0.5)"><stop offset="0" stop-color="yellow"/><stop offset="1" '
          'stop-color="blue" stop-opacity="0.2"/></radialGradient></defs><rect width="120" height="60" fill="white"/>'
          '<ellipse cx="60" cy="30" rx="55" ry="25" fill="url(#g)" stroke="black"/></svg>')


@pytest.mark.parametrize("gradient", [RADIAL, RADIAL.replace(' fx="0.3" fy="0.4" gradientTransform="rotate(20 0.5 0.5)"',
                                                             ' gradientUnits="userSpaceOnUse" cx="60" cy="30" r="40"')])
def test_a_powerpoint_radial_gradient_keeps_its_shape_and_stop_opacity(gradient: str) -> None:
    pytest.importorskip("pptx")
    doc = svg.Document.from_string(gradient)
    back = svg.Document.from_string(doc.export("pptx"), format="pptx").rasterize(pixels=(120, 60))
    assert np.abs(back - doc.rasterize(pixels=(120, 60)))[15:45, 25:95].max() < 0.05


def _checkers(rendering: str) -> svg.Document:
    pixels = np.zeros((4, 4, 3))
    pixels[::2, ::2] = pixels[1::2, 1::2] = 1
    doc = svg.Document(40, 40)
    doc.add(svg.Image(pixels, 0, 0, 40, 40, image_rendering=rendering))
    return doc


@pytest.mark.parametrize("format", ["pdf", "eps"])
@pytest.mark.parametrize("rendering", ["pixelated", "crisp-edges", "optimizeSpeed"])
def test_a_pixelated_image_stays_pixelated(format: str, rendering: str) -> None:
    data = _checkers(rendering).export(format)
    assert (b"/Interpolate false" in data) if isinstance(data, bytes) else ("/Interpolate false" in data)
    back = svg.Document.from_string(data, format=format)
    assert [str(image.get("image-rendering")) for image in back.root.iter() if image.tag == "image"] == ["pixelated"]


@pytest.mark.parametrize("format", ["pdf", "eps"])
def test_a_smooth_image_asks_to_be_smoothed(format: str) -> None:
    data = _checkers("auto").export(format)
    assert (b"/Interpolate true" in data) if isinstance(data, bytes) else ("/Interpolate true" in data)


def test_a_pixelated_powerpoint_picture_keeps_hard_edges() -> None:
    pytest.importorskip("pptx")
    back = svg.Document.from_string(_checkers("pixelated").export("pptx"), format="pptx").rasterize(pixels=(40, 40))
    assert back[12, 8, 0] == pytest.approx(0, abs=0.02) and back[8, 8, 0] == pytest.approx(1, abs=0.02)


def _outlined_text(order: str | None) -> svg.Document:
    doc = svg.Document(120, 40)
    doc.text("Abc", x=5, y=30, font_size=24, fill="gold", stroke="navy", stroke_width=4,
             attributes={"paint-order": order} if order else {})
    return doc


@pytest.mark.parametrize(("order", "stroke_first"), [("stroke", True), ("stroke fill", True), (None, False),
                                                      ("fill stroke", False), ("markers", False)])
def test_eps_text_strokes_in_paint_order(order: str | None, stroke_first: bool) -> None:
    eps = cast("bytes", _outlined_text(order).export("eps")).decode("ascii")
    stroke, fill = eps.index("charpath"), eps.index("1 0.843 0 setrgbcolor")
    assert (stroke < fill) is stroke_first and "0 0 0.502 setrgbcolor" in eps


def test_powerpoint_text_strokes_under_its_fill_in_paint_order() -> None:
    pytest.importorskip("pptx")
    import io
    import zipfile

    def runs(order: str | None) -> list[str]:
        data = cast("bytes", _outlined_text(order).export("pptx"))
        slide = zipfile.ZipFile(io.BytesIO(data)).read("ppt/slides/slide1.xml").decode()
        return [part.split("</a:rPr>")[0] for part in slide.split("<a:rPr")[1:]]

    under, over = runs("stroke")
    assert "<a:ln" in under and "<a:noFill/>" in under and "<a:ln" not in over and 'val="FFD700"' in over
    assert len(runs(None)) == 1


@pytest.mark.parametrize("limit", [1.5, 4, 10])
@pytest.mark.parametrize("ratio", [0.97, 1.03])
def test_pdf_miter_joins_cut_off_where_svg_does(limit: float, ratio: float) -> None:
    pdfium = pytest.importorskip("pypdfium2")
    half = math.asin(1 / (ratio * limit))
    dx, dy = 40 * math.sin(half), 40 * math.cos(half)
    doc = svg.Document(100, 100)
    doc.rect(0, 0, 100, 100, fill="white")
    doc.path(f"M {50 - dx} {20 + dy} L 50 20 L {50 + dx} {20 + dy}", fill="none", stroke="black", stroke_width=6,
             stroke_miterlimit=limit)
    page = pdfium.PdfDocument(doc.export("pdf"))[0].render(scale=16 / 3).to_numpy()[..., 0] / 255
    reference = doc.rasterize(scale=4)[..., 0]
    assert abs(int(np.argmax((page < 0.5).any(axis=1))) - int(np.argmax((reference < 0.5).any(axis=1)))) <= 1
