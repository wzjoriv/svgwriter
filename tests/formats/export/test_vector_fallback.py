import json
import re
import warnings

import pytest

import svgwriter as svg

SHAPE = (10, 10, 80, 50)
MASKED = (120, 20, 60, 60)


def _effects() -> svg.Document:
    doc = svg.Document(width=200, height=100)
    doc.rect(0, 0, 200, 100, fill="#fde")
    doc.rect(*SHAPE, fill="teal", filter=svg.filters.drop_shadow())
    mask = doc.mask(id="m")
    mask.circle(150, 50, 20, fill="white")
    doc.rect(*MASKED, fill="navy", mask="url(#m)")
    return doc


def _stripped() -> svg.Document:
    doc = svg.Document(width=200, height=100)
    doc.rect(0, 0, 200, 100, fill="#fde")
    doc.rect(*SHAPE, fill="teal")
    doc.mask(id="m").circle(150, 50, 20, fill="white")
    doc.rect(*MASKED, fill="navy")
    return doc


def _plain() -> svg.Document:
    doc = svg.Document(width=200, height=100)
    doc.rect(*SHAPE, fill="teal", fill_opacity=0.5)
    doc.circle(150, 50, 20, stroke="red", fill="none")
    doc.text("Hi", x=20, y=80)
    return doc


def _quiet(document: svg.Document, fmt: str, **options) -> str | bytes:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", svg.errors.ExportLossWarning)
        return svg.export.export(document, fmt, **options)


def _contains(outer: tuple[float, ...], inner: tuple[float, ...]) -> bool:
    x, y, w, h = outer
    a, b, c, d = inner
    return x <= a + 0.5 and y <= b + 0.5 and x + w >= a + c - 0.5 and y + h >= b + d - 0.5


def _eps_pictures(data: bytes) -> list[tuple[float, float, float, float]]:
    """User-space boxes of the masked (fallback) images in an EPS file."""
    found = []
    for match in re.finditer(rb"\[([^\]]+)\] concat\n/DeviceRGB setcolorspace\n<< /ImageType 3 /InterleaveType 3\n"
                             rb"/DataDict << /ImageType 1 /Width (\d+) /Height (\d+)", data):
        a, b, c, d, e, f = map(float, match.group(1).split())
        columns, rows = int(match.group(2)), int(match.group(3))
        xs = [a * u + c * v + e for u, v in ((0, 0), (columns, 0), (0, rows), (columns, rows))]
        ys = [100 - (b * u + d * v + f) for u, v in ((0, 0), (columns, 0), (0, rows), (columns, rows))]
        found.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)))
    return found


def test_excalidraw_embeds_pictures_at_the_elements_bounds():
    with pytest.warns(svg.errors.ExportLossWarning, match="2 elements with filters or masks drawn as images"):
        scene = json.loads(svg.export.export(_effects(), "excalidraw"))
    boxes = [(e["x"], e["y"], e["width"], e["height"]) for e in scene["elements"] if e["type"] == "image"]
    assert len(boxes) == 2 and len(scene["files"]) == 2
    assert _contains(boxes[0], SHAPE) and boxes[0] != SHAPE
    assert boxes[1] == pytest.approx(MASKED, abs=0.5)


def test_eps_embeds_masked_pictures_at_the_elements_bounds():
    with pytest.warns(svg.errors.ExportLossWarning, match="2 elements with filters or masks drawn as images"):
        data = svg.export.export(_effects(), "eps")
    boxes = _eps_pictures(data)
    assert len(boxes) == 2 and b"%%LanguageLevel: 3" in data
    assert _contains(boxes[0], SHAPE)
    assert boxes[1] == pytest.approx(MASKED, abs=0.5)


def test_dpi_sets_the_picture_resolution():
    low = json.loads(_quiet(_effects(), "excalidraw", dpi=48))
    high = json.loads(_quiet(_effects(), "excalidraw", dpi=192))
    assert sum(map(len, (f["dataURL"] for f in low["files"].values()))) < \
        sum(map(len, (f["dataURL"] for f in high["files"].values())))


@pytest.mark.parametrize("fmt", ["excalidraw", "eps"])
def test_drop_writes_the_shapes_without_their_effects(fmt):
    with pytest.warns(svg.errors.ExportLossWarning, match="1 filter dropped; 1 mask dropped$"):
        dropped = svg.export.export(_effects(), fmt, fallback="drop")
    assert dropped == _quiet(_stripped(), fmt)


@pytest.mark.parametrize("fmt", ["excalidraw", "eps", "pptx", "docx"])
def test_documents_without_effects_do_not_depend_on_the_fallback(fmt):
    if fmt in {"pptx", "docx"}:
        pytest.importorskip("pptx" if fmt == "pptx" else "docx")
    assert _quiet(_plain(), fmt) == _quiet(_plain(), fmt, fallback="drop")


@pytest.mark.parametrize("fmt", ["tikz", "dxf", "hpgl"])
def test_formats_without_pictures_drop_effects_and_say_why(fmt):
    with pytest.warns(svg.errors.ExportLossWarning,
                      match=r"1 filter dropped; 1 mask dropped \(this format cannot hold pictures to draw them\)"):
        out = svg.export.export(_effects(), fmt)
    assert out == _quiet(_stripped(), fmt)


def test_unknown_fallback_is_rejected():
    with pytest.raises(ValueError, match="fallback must be 'image' or 'drop'"):
        svg.export.export(_effects(), "eps", fallback="raster")
