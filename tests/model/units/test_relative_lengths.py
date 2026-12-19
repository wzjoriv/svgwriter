"""Relative lengths (%, em, ex) with and without a viewport: reads, layouts and every exporter."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import RelativeLengthError

PLACES = ("detached", "auto", "sized", "nested")
SHAPES = {
    "rect": lambda: svg.rect(0, 0, "50%", "25%"),
    "circle": lambda: svg.circle("50%", "50%", "10%"),
    "ellipse": lambda: svg.ellipse("50%", "50%", "10%", "5%"),
    "line": lambda: svg.line(0, 0, "100%", "100%"),
}


def _placed(where: str, shape: svg.Element) -> tuple[svg.Document | None, svg.Element]:
    if where == "detached":
        return None, shape
    doc = svg.Document() if where == "auto" else svg.Document(200, 100)
    doc.rect(0, 0, 40, 20)
    if where == "nested":
        doc.add(svg.Svg(x=10, y=10, width="50%", height=50)).add(shape)
    else:
        doc.add(shape)
    return doc, shape


@pytest.mark.parametrize("kind", SHAPES)
@pytest.mark.parametrize("where", PLACES)
def test_reads_never_fail_unhelpfully(where, kind):
    _, shape = _placed(where, SHAPES[kind]())
    resolvable = where in ("sized", "nested")
    for name in ("bbox", "local_bbox", "visual_bbox", "exact_bbox"):
        assert (getattr(shape, name) is not None) is resolvable, name
    if resolvable:
        assert shape.center is not None
        shape.place(5, 5)
        shape.fit(svg.BBox(0, 0, 10, 10))
        return
    for read in (lambda: shape.center, lambda: shape.place(5, 5, at="center"), lambda: shape.fit(svg.BBox(0, 0, 10, 10)),
                 shape.to_path):
        with pytest.raises(RelativeLengthError, match="needs a viewport"):
            read()


@pytest.mark.parametrize("where", ("auto", "sized", "nested"))
@pytest.mark.parametrize("fmt", ("svg", "png", "pdf", "eps", "pptx", "docx"))
def test_every_exporter_writes_relative_content(where, fmt):
    doc, _ = _placed(where, svg.rect(0, 0, "50%", "25%", fill="red"))
    assert doc is not None and doc.export(fmt)


@pytest.mark.parametrize("where", ("auto", "sized", "nested"))
def test_draw_on_matplotlib(where):
    plt = pytest.importorskip("matplotlib.pyplot")
    doc, _ = _placed(where, svg.rect(0, 0, "50%", "25%", fill="red"))
    assert doc is not None
    figure, axes = plt.subplots()
    try:
        assert doc.draw_on(axes)
    finally:
        plt.close(figure)


def test_percent_resolves_against_the_nearest_viewport():
    doc = svg.Document(200, 100)
    assert doc.rect("10%", "10%", "50%", "50%").bbox == svg.BBox(20, 10, 100, 50)
    nested = doc.add(svg.Svg(width="50%", height="50%"))
    assert nested.add(svg.rect(0, 0, "100%", "100%")).bbox == svg.BBox(0, 0, 100, 50)
    boxed = doc.add(svg.Svg(width=10, height=10, view_box=(0, 0, 40, 20)))
    assert boxed.add(svg.circle(0, 0, "10%")).bbox.width == pytest.approx(2 * 0.1 * (40**2 + 20**2) ** 0.5 / 2**0.5)  # pyright: ignore[reportOptionalMemberAccess]


def test_auto_size_measures_only_resolvable_content():
    doc = svg.Document()
    doc.rect(0, 0, "50%", 10)
    doc.rect(0, 0, 40, 20)
    assert doc.content_bbox() == svg.BBox(0, 0, 40, 20)
    text = doc.to_string()
    assert 'width="40"' in text and 'width="50%"' in text
    assert doc.width is None and doc.auto_size


def test_auto_size_with_only_relative_content_still_saves():
    doc = svg.Document()
    doc.rect(0, 0, "100%", "100%", fill="red")
    assert doc.content_bbox() is None
    assert doc.rasterize().shape[2] == 4


def test_em_and_ex_use_the_inherited_font_size():
    group = svg.group(font_size=10)
    box = group.add(svg.rect(0, 0, "2em", "2ex"))
    assert box.bbox is not None and (box.bbox.width, box.bbox.height) == (20.0, 10.0)
    one_em = svg.rect(0, 0, "1em", 1).bbox
    assert one_em is not None and one_em.width == 16.0


def test_percent_inside_layouts():
    stack = svg.VStack(svg.rect(0, 0, "50%", 10), svg.rect(0, 0, 10, 10), gap=2)
    assert stack.bbox == svg.BBox(0, 0, 10, 10)
    doc = svg.Document(200, 100)
    doc.add(svg.HStack(svg.rect(0, 0, "10%", 10), svg.rect(0, 0, 10, 10), gap=5))
    assert doc[-1].bbox.width == 35
