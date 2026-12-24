"""Every format that both writes and reads gives back what it claims to keep, and reads its own output stably."""

from __future__ import annotations

import struct
import warnings
import zlib

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._codecs._tiff import decode_tiff, encode_tiff
from svgwriter._internal._constants import PX_PER_INCH
from tests.formats.export.formats_drawing import score

from . import _roundtrip as rt

FORMATS = rt.VECTOR + rt.PLOTTER + rt.RASTER
# What each feature costs a format that keeps it only approximately: the loss report it must give.
REPORTED = {
    ("eps", "styles"): "translucent shapes written opaque",
    ("excalidraw", "gradients"): "gradients drawn as their average colors",
}
# Mean pixel difference allowed between a read-back drawing and the original, by format (0 to 1).
TOLERANCE = {"svg": 0.001, "svgz": 0.001, "html": 0.001, "pdf": 0.01, "eps": 0.01, "pptx": 0.01, "docx": 0.01,
             "excalidraw": 0.03, "drawio": 0.03, "png": 0.001, "bmp": 0.001, "pnm": 0.001, "tiff": 0.001, "webp": 0.01,
             "jpeg": 0.02, "gif": 0.02}
# Features a format draws differently by design, with the tolerance they get instead.
LOOSER = {("pdf", "patterns"): 0.05, ("pdf", "text"): 0.025, ("eps", "text"): 0.025,
          **{(fmt, "millimetres"): 0.01 for fmt in ("png", "bmp", "tiff", "pnm")}, ("gif", "patterns"): 0.06, ("excalidraw", "gradients"): 0.2, ("eps", "styles"): 0.08,
          ("gif", "styles"): 0.06, ("gif", "animation"): 0.2,
          ("excalidraw", "text"): 0.05}
# Text in tiny icons depends on which fonts the machine has, so it gets a looser score.
ICON_SCORE = {"text": 8}
# Formats that keep the page's height but end it at the drawing's right edge.
FITTED_WIDTH = ("docx",)
# Formats that keep each structure as elements of the drawing they read back.
KEEPS = {
    "a": ("svg", "svgz", "html", "pdf", "pptx", "docx", "excalidraw", "drawio"),
    "animate": ("svg", "svgz", "html", "pptx"),
    "linearGradient": ("svg", "svgz", "html", "pdf", "eps", "pptx", "docx"),
    "image": rt.VECTOR,
    "text": rt.VECTOR,
}
FEATURE_OF = {"a": "links", "animate": "animation", "linearGradient": "gradients", "image": "images", "text": "text"}
LINKS = tuple(name for name in FORMATS if svg.formats.writer(name).links)
ANIMATED = tuple(name for name in FORMATS if svg.formats.writer(name).animated)


def _need(fmt: str) -> None:
    if fmt in rt.NEEDS:
        pytest.importorskip(rt.NEEDS[fmt])


def _single(back: svg.Document | list[svg.Document]) -> svg.Document:
    return back[0] if isinstance(back, list) else back


def _rendered(fmt: str, feature: str) -> tuple:
    """The original and the read-back drawing as pixels on the original's page."""
    trip = rt.trip(feature, fmt)
    back = _single(trip.back)
    original = rt.FEATURES[feature]()
    physical = feature == "millimetres" or fmt in rt.RASTER or fmt == "pptx"
    if physical and fmt in FITTED_WIDTH:
        back = rt.read(rt.export(original, fmt)[0], fmt)
        height = float(back.root.get("height"))
        back.root.set("viewBox", f"0 0 {height * rt.WIDTH / rt.HEIGHT} {height}")
    return rt.render(original), rt.render(back, None if physical else original)


@pytest.mark.parametrize("feature", list(rt.FEATURES))
@pytest.mark.parametrize("fmt", rt.VECTOR + rt.RASTER[:-2])
def test_the_drawing_reads_back_as_it_looked(fmt: str, feature: str) -> None:
    _need(fmt)
    expected, actual = _rendered(fmt, feature)
    assert rt.difference(expected, actual) <= LOOSER.get((fmt, feature), TOLERANCE[fmt])


@pytest.mark.parametrize("feature", ["shapes", "text", "gradients", "images"])
@pytest.mark.parametrize("fmt", rt.RASTER[-2:])
def test_an_icon_reads_back_as_the_drawing_fitted_to_its_square(fmt: str, feature: str) -> None:
    _need(fmt)
    trip = rt.trip(feature, fmt)
    back = _single(trip.back)
    size = int(back.root.view_box.width)
    assert score(rt.render(rt.FEATURES[feature]()), rt.render(back, size=(size, size))) < ICON_SCORE.get(feature, 5)


@pytest.mark.parametrize("feature", list(rt.FEATURES))
@pytest.mark.parametrize("fmt", rt.PLOTTER)
def test_a_plotter_file_keeps_the_outlines_in_place(fmt: str, feature: str) -> None:
    trip = rt.trip(feature, fmt)
    if feature == "images":
        assert not len(trip.back) and any("<image> element skipped" in m for m in trip.losses)
        return
    like = None if feature == "millimetres" else trip.original
    box = _ink_box(rt.render(trip.back, like, size=INK_SIZE))
    expected = _ink_box(rt.render(trip.original, size=INK_SIZE))
    assert all(abs(a - b) <= INK_SLACK for a, b in zip(box, expected, strict=True))


INK_SIZE = (4 * rt.WIDTH, 4 * rt.HEIGHT)
INK_SLACK = 14  # pixels at 4 per unit: half the widest stroke, which outlines do not draw, plus a unit


def _ink_box(pixels: np.ndarray) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of the non-white pixels."""
    rows, columns = np.flatnonzero((pixels < 0.95).any(axis=(1, 2))), np.flatnonzero((pixels < 0.95).any(axis=(0, 2)))
    return int(columns[0]), int(rows[0]), int(columns[-1]), int(rows[-1])


@pytest.mark.parametrize("fmt", rt.VECTOR + rt.PLOTTER)
def test_a_page_in_millimeters_keeps_its_physical_size(fmt: str) -> None:
    _need(fmt)
    back = _single(rt.trip("millimetres", fmt).back)
    width, height = (_millimeters(back.root.get(side)) for side in ("width", "height"))
    assert height == pytest.approx(60, abs=0.5)
    assert width == pytest.approx(100, abs=0.5) if fmt not in FITTED_WIDTH else width <= 100


def _millimeters(value: object) -> float:
    text = str(value)
    if text.endswith("mm"):
        return float(text[:-2])
    return float(text) * 25.4 / PX_PER_INCH


@pytest.mark.parametrize(("fmt", "tag"), [(fmt, tag) for tag, formats in KEEPS.items() for fmt in formats])
def test_structures_the_format_keeps_come_back_as_elements(fmt: str, tag: str) -> None:
    _need(fmt)
    assert tag in rt.tags(_single(rt.trip(FEATURE_OF[tag], fmt).back))


@pytest.mark.parametrize("fmt", rt.VECTOR)
def test_text_comes_back_as_its_characters(fmt: str) -> None:
    _need(fmt)
    back = rt.texts(_single(rt.trip("text", fmt).back))
    assert all(word in back for word in rt.TEXTS["text"])


@pytest.mark.parametrize("fmt", rt.VECTOR)
def test_a_link_comes_back_with_its_target(fmt: str) -> None:
    _need(fmt)
    back = _single(rt.trip("links", fmt).back)
    links = [e for e in back.root.iter() if getattr(e, "tag", "") == "a"]
    if fmt in LINKS:
        assert [e.get("href") or e.get("xlink:href") for e in links] == [rt.LINK]
    else:
        assert not links


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("feature", ["links", "animation"])
def test_what_the_format_cannot_hold_is_reported(fmt: str, feature: str) -> None:
    _need(fmt)
    keeps = LINKS if feature == "links" else ANIMATED
    losses = rt.trip(feature, fmt).losses
    if fmt in keeps:
        assert not any(feature[:-1] in message for message in losses)
    else:
        assert len(losses) == 1 and f"1 {'link' if feature == 'links' else 'animation'} dropped" in losses[0]


@pytest.mark.parametrize(("fmt", "feature"), sorted(REPORTED))
def test_approximations_are_reported(fmt: str, feature: str) -> None:
    [message] = rt.trip(feature, fmt).losses
    assert message.startswith(f"{fmt}: ") and REPORTED[fmt, feature] in message


@pytest.mark.parametrize("feature", ["shapes", "curves", "transforms", "styles", "text", "gradients", "clipping"])
@pytest.mark.parametrize("fmt", ["svg", "svgz", "html", "pdf", "pptx", "docx"])
def test_features_the_format_keeps_export_without_a_report(fmt: str, feature: str) -> None:
    _need(fmt)
    assert rt.trip(feature, fmt).losses == []


@pytest.mark.parametrize("feature", list(rt.FEATURES))
@pytest.mark.parametrize("fmt", rt.VECTOR + rt.PLOTTER + ("png", "tiff", "pnm", "bmp"))
def test_reading_and_writing_again_is_stable(fmt: str, feature: str) -> None:
    _need(fmt)
    first = _single(rt.trip(feature, fmt).back)
    data, _ = rt.export(first, fmt)
    again = _single(rt.read(data, fmt))
    assert rt.difference(rt.render(first), rt.render(again, first)) <= 0.01
    assert rt.texts(again) == rt.texts(first)
    assert rt.tags(again) - {"g"} <= rt.tags(first) | {"defs", "clipPath", "path", "g"}


@pytest.mark.parametrize("fmt", rt.MULTIPAGE)
def test_every_page_comes_back_in_order(fmt: str) -> None:
    _need(fmt)
    pages = [rt.shapes(), rt.text(), rt.gradients()]
    data, losses = rt.export(pages, fmt)
    back = rt.read(data, fmt, **{svg.formats.reader(fmt).page_option: None})
    assert losses == [] and len(back) == len(pages)
    like = None if fmt == "pptx" else pages[0]
    for page, read in zip(pages, back, strict=True):
        assert rt.difference(rt.render(page), rt.render(read, like)) <= LOOSER.get((fmt, "text"), TOLERANCE[fmt])
    assert fmt in rt.RASTER or all(word in rt.texts(back[1]) for word in rt.TEXTS["text"])
    second = rt.read(data, fmt, **{svg.formats.reader(fmt).page_option: 2})
    assert rt.difference(rt.render(second, like), rt.render(back[2], like)) == 0


@pytest.mark.parametrize(("fmt", "animate", "reported"), [("png", True, False), ("gif", False, True)])
def test_the_animate_option_decides_whether_animation_is_kept(fmt: str, animate: bool, reported: bool) -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rt.animation().export(fmt, animate=animate)
    assert any("animation dropped" in str(w.message) for w in caught) is reported


def test_a_tiff_reads_back_in_either_byte_order_and_compression() -> None:
    pixels = np.arange(2 * 3 * 3, dtype=np.uint8).reshape(2, 3, 3)
    little = encode_tiff(pixels, dpi=96)
    assert (decode_tiff(little)[0] == pixels).all()
    raw = pixels.tobytes()
    entries = [(256, 3, 1, 3), (257, 3, 1, 2), (258, 3, 1, 8), (259, 3, 1, 1), (262, 3, 1, 1), (273, 4, 1, 0),
               (277, 3, 1, 1), (279, 4, 1, len(raw[:6]))]
    head = b"MM" + struct.pack(">HI", 42, 8)
    start = 8 + 2 + 12 * len(entries) + 4
    ifd = struct.pack(">H", len(entries)) + b"".join(
        struct.pack(">HHI", tag, kind, count) + (struct.pack(">HH", value, 0) if kind == 3 else struct.pack(">I", start if tag == 273 else value))
        for tag, kind, count, value in entries) + bytes(4)
    gray = decode_tiff(head + ifd + raw[:6])[0]
    assert gray.shape == (2, 3, 3) and (gray[..., 0].ravel() == list(raw[:6])).all()
    assert zlib.decompress(little[-len(zlib.compress(raw)):]) == raw
