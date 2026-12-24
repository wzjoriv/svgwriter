"""PDF, EPS and TikZ keep clips, paint order, dash offsets, ink colors and the document's title through a round trip."""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._flat._flatten import flatten

SIZE = (100, 60)
PRINT = ("pdf", "eps", "tikz")


def _back(doc: svg.Document, fmt: str) -> svg.Document:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", svg.errors.ExportLossWarning)
        data = doc.export(fmt)
    back = svg.formats.reader(fmt).read(data.encode() if isinstance(data, str) else data)
    return back[0] if isinstance(back, list) else back


def _difference(doc: svg.Document, back: svg.Document) -> float:
    back.root.set("width", SIZE[0])
    back.root.set("height", SIZE[1])
    pictures = [page.rasterize(pixels=SIZE, background="white")[..., :3] for page in (doc, back)]
    return float(np.abs(pictures[0] - pictures[1]).mean())


def _clipped_group() -> svg.Document:
    doc = svg.Document(*SIZE)
    group = doc.group(clip_path=svg.ClipPath(svg.circle(50, 30, 20)), transform="translate(5 0)")
    group.rect(0, 0, 100, 60, fill="crimson", stroke="black", stroke_width=4)
    window = doc.add(svg.Svg(x=0, y=0, width=20, height=20, view_box="0 0 10 10"))
    window.add(svg.circle(5, 5, 7, fill="navy"))
    return doc


def _box(item):
    box = item.data.bbox
    assert box is not None
    return box


def test_flattening_cuts_outlines_to_the_clips_of_their_groups() -> None:
    doc = _clipped_group()
    boxes = [_box(item) for item in flatten(doc).items]
    assert boxes[0].width == pytest.approx(40, abs=0.1) and boxes[0].x == pytest.approx(35, abs=0.1)
    assert boxes[1].width == pytest.approx(20, abs=0.1)


def test_native_clips_leave_outlines_whole_and_share_one_region_per_group() -> None:
    doc = svg.Document(*SIZE)
    group = doc.group(clip_path=svg.ClipPath(svg.circle(50, 30, 20)))
    group.rect(0, 0, 50, 60, fill="red")
    group.rect(50, 0, 50, 60, fill="blue")
    scene = flatten(doc, native_clips=True)
    first, second = scene.items
    assert _box(first).height == pytest.approx(60)
    assert scene.clips[id(first.source)] is scene.clips[id(second.source)]


@pytest.mark.parametrize("fmt", PRINT)
def test_group_and_viewport_clips_survive(fmt: str) -> None:
    doc = _clipped_group()
    assert _difference(doc, _back(doc, fmt)) < 0.01


@pytest.mark.parametrize("fmt", PRINT)
def test_text_covered_by_a_later_shape_stays_covered(fmt: str) -> None:
    doc = svg.Document(*SIZE)
    doc.text("Hidden", x=10, y=35, font_size=20)
    doc.rect(0, 0, *SIZE, fill="white")
    assert _back(doc, fmt).rasterize(background="white")[..., :3].min() == 1.0


@pytest.mark.parametrize("fmt", PRINT)
def test_ink_colors_come_back_as_ink(fmt: str) -> None:
    doc = svg.Document(*SIZE)
    ink = svg.Color([0, 0.8, 0.9, 0], space="cmyk")
    doc.rect(10, 10, 80, 40, fill=ink)
    (path,) = [element for element in _back(doc, fmt).root.iter() if element.tag == "path"]
    assert path.get("fill") == ink


def test_eps_keeps_the_dash_offset_and_the_text_outline() -> None:
    doc = svg.Document(*SIZE)
    doc.line(5, 10, 95, 10, stroke="black", stroke_width=4, stroke_dasharray="8 4", stroke_dashoffset=3)
    doc.text("Out", x=10, y=50, font_size=30, font_family="Helvetica", fill="yellow", stroke="black",
             stroke_width=1.5)
    back = _back(doc, "eps")
    line = next(element for element in back.root.iter() if element.get("stroke-dasharray") is not None)
    assert float(str(line.get("stroke-dashoffset"))) == pytest.approx(3)
    assert any(element.tag == "path" and element.get("stroke") == "#000000" and element.get("fill") == "none"
               for element in back.root.iter())
    assert _difference(doc, back) < 0.03


@pytest.mark.parametrize("fmt", ["pdf", "eps"])
def test_the_title_comes_back(fmt: str) -> None:
    doc = svg.Document(*SIZE)
    doc.accessible_title("Café (draft) 日本")
    doc.rect(0, 0, 10, 10)
    back = _back(doc, fmt)
    assert [element.text_content for element in back.root.iter() if element.tag == "title"] == ["Café (draft) 日本"]


def test_pdf_writes_the_description_as_its_subject_and_an_explicit_title_wins() -> None:
    doc = svg.Document(*SIZE)
    doc.accessible_title("From the drawing")
    doc.accessible_description("What it shows")
    back = svg.formats.reader("pdf").read(doc.export("pdf", title="Given"))
    assert isinstance(back, svg.Document)
    texts = {element.tag: element.text_content for element in back.root.iter() if element.tag in ("title", "desc")}
    assert texts == {"title": "Given", "desc": "What it shows"}
