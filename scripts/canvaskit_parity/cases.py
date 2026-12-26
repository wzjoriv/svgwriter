"""
Cases run through skia on desktop and through CanvasKit in Pyodide: geometry gives text to compare, raster cases
(filters among them, from ``tests/_internal/_backend/filter_cases.py``) give encoded images to compare pixel by
pixel (frames of an animation from ``outputs.py`` among them), and the timings say what drawing through CanvasKit
costs.

Text needs the same fonts on both sides, so :func:`register_fonts` registers the files it is given (DejaVu Sans as
itself and as ``sans-serif``, plus an emoji and a variable font when found) before any case runs.
"""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable

import numpy as np

import vecscript as vs
from vecscript import ops

DRAWS = 2000
TEXTS = 100


def _raw():
    from vecscript._internal._backend import active

    sk = active("parity check")
    path = sk.Path().moveTo(0, 0).cubicTo(20, -10, 40, 10, 50, 0).lineTo(50, 30).close()
    path.moveTo(60, 0).quadTo(80, 20, 100, 0)
    measure = sk.PathMeasure(path, False, 1)
    lengths = [measure.getLength()]
    while measure.nextContour():
        lengths.append(measure.getLength())
    return {"tight": list(path.computeTightBounds()), "bounds": list(path.getBounds()), "lengths": lengths,
            "contains": [path.contains(25, 10), path.contains(25, 40)]}


CASES = {
    "union": lambda: ops.union(vs.circle(10, 10, 8), vs.rect(5, 5, 20, 10)),
    "union of many": lambda: ops.union(*(vs.circle(5 * index, 0, 4) for index in range(7))),
    "intersection": lambda: ops.intersection(vs.circle(10, 10, 8), "M0 0 L30 30 L0 30 Z"),
    "difference": lambda: ops.difference(vs.rect(0, 0, 20, 20), vs.circle(10, 10, 5)),
    "xor": lambda: ops.xor(vs.rect(0, 0, 20, 20), vs.rect(10, 10, 20, 20)),
    "simplify even-odd": lambda: ops.simplify(vs.Path("M0 0 L10 10 L10 0 L0 10 Z").set("fill-rule", "evenodd")),
    "length": lambda: ops.length(vs.circle(0, 0, 10)),
    "at_length on an arc": lambda: ops.at_length("M0 0 A10 10 0 0 1 20 0", 7),
    "between": lambda: ops.between(vs.ellipse(0, 0, 10, 5), 3, 20),
    "exact_bbox": lambda: ops.exact_bbox("M0 0 C10 -10 20 10 30 0"),
    "contains": lambda: [ops.contains(vs.circle(5, 5, 5), 5, 5), ops.contains(vs.circle(5, 5, 5), 0, 0)],
    "stroked round": lambda: ops.stroked("M0 0 Q10 10 20 0", 2, cap="round", join="round"),
    "stroked square bevel": lambda: ops.stroked("M0 0 L10 0 L10 10", 3, cap="square", join="bevel"),
    "dash": lambda: ops.dash(vs.circle(0, 0, 10), 5, 3, offset=1),
    "dash negative offset": lambda: ops.dash(vs.line(0, 0, 50, 0), 4, 2, offset=-7),
    "roughen": lambda: ops.roughen(vs.rect(0, 0, 40, 20), 4, 1, seed=3),
    "roughen open": lambda: ops.roughen(vs.Path("M0 0 Q30 30 60 0"), 3, 2, seed=11),
    "stamp rotate": lambda: ops.stamp(vs.Path("M0 0 Q50 40 100 0"), vs.circle(0, 0, 2), 10),
    "stamp translate": lambda: ops.stamp(vs.line(0, 0, 100, 0), vs.rect(-1, -1, 2, 2), 10, orient="translate"),
    "stamp morph": lambda: ops.stamp(vs.Path("M0 0 Q50 40 100 0"), vs.rect(0, -1, 8, 2), 10, orient="morph"),
    "taper": lambda: ops.taper(vs.line(0, 0, 100, 0), 0, 10, 0),
    "arc round trip": lambda: ops.from_skia(ops.to_skia(vs.PathData("M0 0 A5 5 0 1 0 10 0 Z"))),
    "sample_frames": lambda: ops.sample_frames(vs.circle(0, 0, 10), 5),
    "frame_at_length": lambda: ops.frame_at_length("M0 0 C10 -10 20 10 30 0", 12),
    "offset closed": lambda: ops.offset(vs.polygon([(0, 0), (40, 0), (40, 30), (20, 8), (0, 30)]), -2),
    "offset open round": lambda: ops.offset("M0 0 L30 0 L30 30 Q40 40 60 30", 3, join="round"),
    "element length": lambda: vs.rect(0, 0, 10, 5).length,
    "raw path API": _raw,
}


def results() -> str:
    """Every case's result (or its error) as JSON text."""
    found = {}
    for name, case in {**CASES, **TEXT_CASES}.items():
        try:
            found[name] = str(case())
        except Exception as error:  # noqa: BLE001
            found[name] = f"error: {type(error).__name__}: {error}"
    return json.dumps(found)


def _picture():
    ys, xs = np.mgrid[0:24, 0:24]
    pixels = np.zeros((24, 24, 4), dtype=np.uint8)
    pixels[..., 0], pixels[..., 1], pixels[..., 2], pixels[..., 3] = xs * 10, ys * 10, 160, 255
    return pixels


def _shapes():
    doc = vs.Document(120, 80)
    doc.rect(5, 5, 50, 30, fill="#ef4444", rx=6)
    doc.circle(85, 25, 20, fill="#3b82f6")
    doc.ellipse(30, 60, 25, 12, fill="#22c55e")
    doc.path("M70 50 L110 50 L90 78 Z", fill="#a855f7")
    doc.add(vs.Path("M60 5 L70 30 L50 15 L72 15 L52 30 Z", fill="#f59e0b", fill_rule="evenodd"))
    return doc


def _gradients():
    doc = vs.Document(120, 80)
    doc.rect(5, 5, 50, 30, fill=vs.LinearGradient.horizontal("#facc15", "#2563eb"))
    doc.circle(85, 25, 20, fill=vs.RadialGradient(vs.Stop(0, "white"), vs.Stop(1, "#16a34a")))
    focal = vs.RadialGradient(vs.Stop(0, "yellow"), vs.Stop(0.6, "red", opacity=0.6), vs.Stop(1, "black"),
                               fx=0.3, fy=0.3)
    doc.rect(5, 42, 50, 34, fill=focal)
    doc.rect(65, 50, 50, 25, fill=vs.LinearGradient.horizontal("#ec4899", "#14b8a6"), stroke="black")
    return doc


def _strokes():
    doc = vs.Document(120, 80)
    doc.path("M10 30 L40 10 L70 30 L100 10", fill="none", stroke="#0ea5e9", stroke_width=8, stroke_linecap="round",
             stroke_linejoin="round")
    doc.path("M10 50 L110 50", fill="none", stroke="#f97316", stroke_width=5, stroke_dasharray="14 6")
    doc.path("M10 70 L40 60 L70 70", fill="none", stroke="#111827", stroke_width=6, stroke_linejoin="bevel",
             stroke_linecap="square")
    doc.circle(95, 68, 9, fill="none", stroke="#dc2626", stroke_width=2, stroke_dasharray="4 2")
    return doc


def _opacity():
    doc = vs.Document(120, 80)
    doc.circle(40, 40, 30, fill="#ec4899", fill_opacity=0.5, stroke="#831843", stroke_width=4, stroke_opacity=0.6)
    doc.circle(70, 40, 30, fill="#3b82f6", stroke="black", stroke_width=4, opacity=0.5)
    group = doc.add(vs.Group(opacity=0.5))
    group.add(vs.rect(60, 50, 40, 25, fill="#22c55e"))
    group.add(vs.rect(80, 55, 35, 20, fill="#a855f7"))
    return doc


def _clips_and_masks():
    doc = vs.Document(120, 80)
    clip = doc.define(vs.ClipPath(vs.circle(30, 40, 25)))
    doc.add(vs.Rect(0, 0, 60, 80, fill="#14b8a6", clip_path=clip))
    mask = doc.define(vs.Mask(vs.rect(60, 0, 60, 80, fill=vs.LinearGradient.horizontal("white", "black"))))
    tilted = doc.add(vs.Group(transform="rotate(10 90 40)", mask=mask))
    tilted.add(vs.rect(65, 10, 50, 60, fill="#ef4444"))
    return doc


def _image():
    doc = vs.Document(80, 60)
    doc.add(vs.Image(_picture(), 5, 5, 48, 48))
    doc.add(vs.Image(_picture(), 50, 20, 24, 24, opacity=0.5))
    return doc


def _demo():
    """The format audit's feature drawing without its text and formula."""
    doc = vs.Document(400, 300)
    doc.rect(0, 0, 400, 300, fill="white")
    doc.add(vs.paths.grid(10, 10, 180, 120, spacing=20, stroke="#94a3b8", stroke_width=1, fill="none"))
    doc.rect(20, 20, 70, 40, fill="#ef4444", stroke="black", stroke_width=2)
    doc.rect(100, 20, 80, 40, fill=vs.LinearGradient.horizontal("#facc15", "#2563eb"))
    doc.circle(55, 100, 25, fill=vs.RadialGradient(vs.Stop(0, "white"), vs.Stop(1, "#16a34a")))
    dots = doc.define(vs.Pattern(vs.circle(5, 5, 3, fill="#7c3aed"), width=10, height=10,
                                  pattern_units="userSpaceOnUse"))
    doc.rect(100, 75, 80, 50, fill=dots, stroke="#7c3aed")
    doc.path("M210 30 L260 70 L310 30 L360 70", fill="none", stroke="#0ea5e9", stroke_width=8,
             stroke_linecap="round", stroke_linejoin="round")
    doc.path("M210 100 L370 100", fill="none", stroke="#f97316", stroke_width=5, stroke_dasharray="14 6")
    doc.circle(240, 150, 30, fill="#ec4899", fill_opacity=0.5, stroke="#831843", stroke_width=3, stroke_opacity=0.6)
    doc.circle(270, 150, 30, fill="#3b82f6", opacity=0.5)
    clip = doc.define(vs.ClipPath(vs.circle(340, 160, 28)))
    doc.add(vs.Rect(340, 120, 40, 80, fill="#14b8a6", clip_path=clip))
    tilted = doc.add(vs.Group(transform="rotate(20 60 200)"))
    tilted.add(vs.rect(30, 180, 60, 30, fill="#a855f7", stroke="#3b0764", stroke_width=2))
    doc.path("M110 220 Q150 160 190 220", fill="none", stroke="#dc2626", stroke_width=3,
             marker_end=vs.markers.arrow(6, color="#dc2626"))
    doc.add(vs.paths.star(240, 240, 35, 15, tips=5, fill="#fbbf24", stroke="#92400e", stroke_width=2))
    doc.add(vs.Image(_picture(), 300, 215, 60, 60))
    return doc


FAMILY = "DejaVu Sans"
EMOJI_FAMILY = "Segoe UI Emoji"
VARIABLE_FAMILY = "Bahnschrift"
FOUND: set[str] = set()


def register_fonts(paths: list[str]) -> None:
    """Register DejaVu Sans (also as ``sans-serif``) and, when given, the emoji and variable fonts."""
    from pathlib import Path

    files = [Path(path) for path in paths]
    family = [path for path in files if path.name.startswith("DejaVuSans") and "Mono" not in path.name
              and "Display" not in path.name]
    for name in (FAMILY, "sans-serif"):
        vs.registry.font(*family, name=name, replace=True)
    FOUND.add(FAMILY)
    for path in files:
        if path.name.lower() == "seguiemj.ttf":
            vs.registry.font(path, replace=True)
            FOUND.add(EMOJI_FAMILY)
        elif path.name.lower() == "bahnschrift.ttf":
            vs.registry.font(path, replace=True)
            FOUND.add(VARIABLE_FAMILY)


def _text():
    doc = vs.Document(160, 40)
    doc.text("Hello, world", x=5, y=26, font_family=FAMILY, font_size=18)
    return doc


def _styled():
    doc = vs.Document(220, 70)
    doc.text("Bold red", x=5, y=25, font_family=FAMILY, font_size=20, font_weight="bold", fill="#dc2626")
    doc.text("Oblique, underlined", x=5, y=55, font_family=FAMILY, font_size=16, font_style="italic",
             text_decoration="underline", fill="#1d4ed8", stroke="#111827", stroke_width=0.5)
    return doc


def _wrapped():
    doc = vs.Document(200, 120)
    doc.add(vs.TextBlock("A wrapped text block keeps its words on lines that fit the width it is given.",
                          width=180, x=10, y=10, padding=4, align="center"))
    return doc


def _kerning():
    doc = vs.Document(220, 70)
    doc.text("AVATAR Wavy To", x=5, y=28, font_family=FAMILY, font_size=24)
    doc.text("AVATAR Wavy To", x=5, y=60, font_family=FAMILY, font_size=24, font_kerning="none")
    return doc


def _chart():
    doc = vs.Document(320, 220)
    doc.add(vs.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9, "Q4": 15}))
    return doc


def _demo_text():
    doc = _demo()
    doc.text("vecscript", x=20, y=290, font_family=FAMILY, font_size=22, font_weight="bold", fill="#0f172a")
    doc.add(vs.Text("rotated", x=330, y=60, font_family=FAMILY, font_size=14, transform="rotate(-30 330 60)"))
    return doc


def _emoji():
    doc = vs.Document(120, 40)
    doc.text("Hi", x=5, y=28, font_family=FAMILY, font_size=22)
    doc.text("\U0001F600\U0001F44D\U0001F3FD", x=40, y=28, font_family=EMOJI_FAMILY, font_size=22)
    return doc


def _variable():
    doc = vs.Document(200, 70)
    doc.text("Light", x=5, y=28, font_family=VARIABLE_FAMILY, font_size=24, font_weight=300)
    doc.text("Bold", x=5, y=60, font_family=VARIABLE_FAMILY, font_size=24, font_weight=700)
    return doc


def _outline():
    """The outline's ink box and length: skia on Windows may give a curve as a cubic where HarfBuzz has a quad."""
    from vecscript._internal._typography._fonts import font_for
    from vecscript._internal._typography._outlines import glyph_outline

    font = font_for("g", FAMILY, 31)
    outline = glyph_outline(font, font.textToGlyphs("g")[0])
    assert outline is not None, "the font has no outline for g"
    return ops.exact_bbox(outline), round(ops.length(outline), 3)


def _metrics():
    from vecscript._internal._typography._fonts import font_for

    found = font_for("x", FAMILY, 20).getMetrics()
    return found.fAscent, found.fDescent, found.fLeading, found.fXHeight, found.fCapHeight


def _bbox(text: str, **style):
    return vs.Text(text, x=0, y=0, font_family=FAMILY, **style).bbox


TEXT_CASES = {
    "text bbox": lambda: _bbox("Hello, world", font_size=18),
    "bold italic bbox": lambda: _bbox("Bold italic", font_size=18, font_weight="bold", font_style="italic"),
    "kerned bbox": lambda: _bbox("AVATAR", font_size=40),
    "text block size": lambda: vs.TextBlock("Words wrap to fit the width given.", width=90).bbox,
    "glyph outline": lambda: _outline(),
    "font metrics": lambda: _metrics(),
}
TEXT_RASTER = {
    "text": lambda: _text().export("png"),
    "styled text": lambda: _styled().export("png"),
    "wrapped text block": lambda: _wrapped().export("png"),
    "kerning": lambda: _kerning().export("png"),
    "chart with labels": lambda: _chart().export("png"),
    "demo drawing with text": lambda: _demo_text().export("png"),
}
OPTIONAL_RASTER = {EMOJI_FAMILY: ("emoji", lambda: _emoji().export("png")),
                   VARIABLE_FAMILY: ("variable font", lambda: _variable().export("png"))}


RASTER = {
    "shapes": lambda: _shapes().export("png"),
    "gradients": lambda: _gradients().export("png"),
    "strokes": lambda: _strokes().export("png"),
    "opacity": lambda: _opacity().export("png"),
    "clips and masks": lambda: _clips_and_masks().export("png", scale=2),
    "image": lambda: _image().export("png"),
    "demo drawing": lambda: _demo().export("png"),
    "demo drawing jpeg": lambda: _demo().export("jpeg"),
    "demo drawing webp": lambda: _demo().export("webp"),
    "repr png": lambda: _shapes()._repr_png_(),
}


def _filter_raster() -> dict:
    """Each filter preset, each filter primitive (also at twice the size) and a drawing using filters."""
    from tests._internal._backend.filter_cases import (
        PRIMITIVES,
        filtered_demo,
        preset_document,
        primitive_document,
    )

    found: dict[str, Callable[[], object]]
    found = {f"filter {name}": (lambda name=name: preset_document(name).export("png")) for name in vs.filters.list()}
    for name in PRIMITIVES:
        found[f"primitive {name}"] = lambda name=name: primitive_document(name).export("png")
        found[f"primitive {name} x2"] = lambda name=name: primitive_document(name).export("png", scale=2)
    found["demo drawing with filters"] = lambda: filtered_demo().export("png")
    return found


def raster_results() -> str:
    """Each raster case's encoded image in base64 (or its error) as JSON text."""
    found = {}
    optional = {name: case for family, (name, case) in OPTIONAL_RASTER.items() if family in FOUND}
    import outputs

    for name, case in {**RASTER, **TEXT_RASTER, **optional, **_filter_raster(), **outputs.raster()}.items():
        try:
            found[name] = base64.b64encode(case()).decode("ascii")
        except Exception as error:  # noqa: BLE001
            found[name] = f"error: {type(error).__name__}: {error}"
    return json.dumps(found)


def _per_draw(draw, count=DRAWS):
    from vecscript._internal._backend import active

    sk = active("timing")
    surface = sk.Surface(200, 200)
    canvas = surface.getCanvas()
    start = time.perf_counter()
    for index in range(count):
        draw(sk, canvas, index)
    surface.makeImageSnapshot()
    return (time.perf_counter() - start) / count * 1e6


def timings() -> str:
    """Microseconds per draw call (cached and fresh paths and paints) and milliseconds per demo export."""
    from vecscript._internal._backend import active

    sk = active("timing")
    path = sk.Path().moveTo(10, 10).cubicTo(50, 0, 80, 90, 150, 40).close()
    paint = sk.Paint(AntiAlias=True)

    def cached(sk, canvas, index):
        canvas.drawPath(path, paint)

    def fresh_path(sk, canvas, index):
        canvas.drawPath(sk.Path().moveTo(index % 50, 10).lineTo(150, 40).lineTo(60, 120).close(), paint)

    def fresh_paint(sk, canvas, index):
        changed = sk.Paint(AntiAlias=True)
        changed.setColor4f(sk.Color4f((index % 97) / 97, 0.2, 0.4, 1.0))
        canvas.drawPath(path, changed)

    def rect(sk, canvas, index):
        canvas.drawRect(sk.Rect.MakeXYWH(index % 50, 10, 40, 40), paint)

    found = {name: _per_draw(draw) for name, draw in
             (("cached path and paint", cached), ("new path", fresh_path), ("new paint", fresh_paint),
              ("rect", rect))}
    start = time.perf_counter()
    for index in range(TEXTS):
        _bbox(f"Label {index}", font_size=12 + index % 7)
    found["100 text bboxes, ms"] = (time.perf_counter() - start) * 1e3
    start = time.perf_counter()
    for index in range(3):
        block = vs.TextBlock(f"Text layout {index} measures every word of a paragraph and wraps it to the width. " * 4,
                              width=240, font_family=FAMILY)
        assert block.bbox.width > 0
    found["text block layout, ms"] = (time.perf_counter() - start) / 3 * 1e3
    for name, drawing in (("demo export, ms", _demo()), ("filtered demo export, ms", _filtered_demo())):
        drawing.export("png")
        start = time.perf_counter()
        for _ in range(3):
            drawing.export("png")
        found[name] = (time.perf_counter() - start) / 3 * 1e3
    return json.dumps(found)


def _filtered_demo():
    from tests._internal._backend.filter_cases import filtered_demo

    return filtered_demo()
