"""Small feature drawings and the export, read back and compare steps the format round-trip tests share."""

from __future__ import annotations

import functools
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

import vecscript as vs

WIDTH, HEIGHT = 100, 60
LINK = "https://example.com/round-trip"

# The format that reads back what each writer writes, where its name differs.
READER = {"svgz": "svg"}
# Formats whose files are pictures of the drawing: compared by pixels only.
RASTER = ("png", "jpeg", "webp", "bmp", "gif", "tiff", "pnm", "ico", "icns")
# Formats whose files hold the drawing as outlines, text and pictures read back as SVG elements.
VECTOR = ("svg", "svgz", "html", "pdf", "eps", "pptx", "docx", "excalidraw", "drawio")
# Plotter formats keep outlines only: one color of pen, no fills.
PLOTTER = ("dxf", "hpgl", "gcode", "fcm")
# Formats a drawing can be split over as pages or slides.
MULTIPAGE = ("pdf", "pptx", "drawio", "tiff")
# Formats whose writers need an optional package.
NEEDS = {"pptx": "pptx", "docx": "docx", "icns": "PIL"}


def _picture() -> np.ndarray:
    ys, xs = np.mgrid[0:8, 0:8]
    return np.stack([xs * 30, ys * 30, np.full_like(xs, 160), np.full_like(xs, 255)], axis=-1).astype(np.uint8)


def shapes() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.rect(5, 5, 30, 20, fill="teal")
    doc.circle(55, 15, 10, fill="crimson")
    doc.ellipse(85, 15, 10, 6, fill="gold")
    doc.polygon([(10, 55), (25, 32), (40, 55)], fill="navy")
    doc.line(50, 35, 95, 55, stroke="black", stroke_width=3)
    return doc


def curves() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.path("M5 50 C25 5 45 5 60 40 Q75 60 95 30", fill="none", stroke="navy", stroke_width=3)
    doc.path("M20 30 A15 10 0 1 1 50 30 Z", fill="orange", stroke="black", stroke_width=1)
    return doc


def transforms() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    outer = doc.add(vs.Group(transform="translate(30 10)"))
    outer.rect(0, 0, 20, 15, fill="purple")
    inner = outer.add(vs.Group(transform="rotate(30 40 25) scale(1.2)"))
    inner.rect(30, 15, 20, 12, fill="seagreen")
    inner.circle(10, 35, 6, fill="tomato")
    return doc


def styles() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.rect(5, 5, 40, 25, fill="steelblue", stroke="black", stroke_width=4, stroke_linejoin="round")
    doc.path("M55 10 L95 10", fill="none", stroke="darkorange", stroke_width=5, stroke_dasharray="8 4")
    doc.path("M55 25 L95 25", fill="none", stroke="green", stroke_width=6, stroke_linecap="round")
    doc.circle(25, 45, 12, fill="magenta", fill_opacity=0.5, stroke="black", stroke_width=2, stroke_opacity=0.5)
    doc.circle(70, 45, 12, fill="blue", opacity=0.4)
    return doc


def text() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.text("Round", x=50, y=22, font_size=16, font_family="Helvetica", text_anchor="middle", fill="black")
    label = doc.text("trip ", x=5, y=50, font_size=12, font_family="serif", fill="navy")
    label.span("bold", font_weight="bold", fill="crimson")
    return doc


def gradients() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.rect(5, 5, 45, 50, fill=vs.LinearGradient.horizontal("gold", "blue"))
    doc.circle(75, 30, 20, fill=vs.RadialGradient(vs.Stop(0, "white"), vs.Stop(1, "darkgreen")))
    return doc


def patterns() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    dots = doc.define(vs.Pattern(vs.circle(5, 5, 3, fill="purple"), width=10, height=10,
                                  pattern_units="userSpaceOnUse"))
    doc.rect(10, 5, 80, 50, fill=dots, stroke="black")
    return doc


def markers() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.path("M10 50 Q50 0 90 50", fill="none", stroke="crimson", stroke_width=3,
             marker_end=vs.markers.arrow(6, color="crimson"))
    return doc


def clipping() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    clip = doc.define(vs.ClipPath(vs.circle(50, 30, 22)))
    doc.add(vs.Rect(20, 0, 60, 60, fill="teal", clip_path=clip))
    return doc


def images() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.add(vs.Image(_picture(), 20, 10, 40, 40))
    return doc


def links() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    link = doc.add(vs.A(href=LINK))
    link.rect(20, 10, 60, 40, fill="royalblue")
    return doc


def animation() -> vs.Document:
    doc = vs.Document(WIDTH, HEIGHT)
    doc.rect(30, 15, 40, 30, fill="teal").animate.fade_in(1)
    return doc


def millimeters() -> vs.Document:
    doc = vs.Document(100 * vs.mm, 60 * vs.mm)
    doc.rect(10, 10, 50, 30, fill="sienna")
    doc.circle(80, 30, 12, fill="none", stroke="black", stroke_width=2)
    return doc


FEATURES: dict[str, Callable[[], vs.Document]] = {
    "shapes": shapes, "curves": curves, "transforms": transforms, "styles": styles, "text": text,
    "gradients": gradients, "patterns": patterns, "markers": markers, "clipping": clipping, "images": images,
    "links": links, "animation": animation, "millimetres": millimeters,
}

# Texts each feature drawing holds, which formats that keep text must give back.
TEXTS = {"text": ("Round", "trip", "bold")}


@dataclass
class Trip:
    """One drawing exported to one format and read back."""

    original: vs.Document
    data: bytes | str
    back: vs.Document | list[vs.Document]
    losses: list[str] = field(default_factory=list)


def export(document: vs.Document | list[vs.Document], fmt: str) -> tuple[bytes | str, list[str]]:
    """The file *document* exports to as *fmt*, and the messages of the loss warnings the export gave."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        data = vs.Document.export_all(document, fmt) if isinstance(document, list) else document.export(fmt)
    return data, [str(w.message) for w in caught if issubclass(w.category, vs.errors.ExportLossWarning)]


def read(data: bytes | str, fmt: str, **options) -> vs.Document | list[vs.Document]:
    """*data*, written as *fmt*, read back by the format that reads it."""
    reader = vs.formats.reader(READER.get(fmt, fmt))
    if isinstance(data, str):
        data = data.encode()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return reader.read(data, **options)


@functools.cache
def trip(feature: str, fmt: str) -> Trip:
    """The *feature* drawing exported to *fmt* and read back, made once per test session."""
    original = FEATURES[feature]()
    data, losses = export(original, fmt)
    return Trip(original, data, read(data, fmt), losses)


def render(doc: vs.Document, like: vs.Document | None = None, size: tuple[int, int] = (WIDTH, HEIGHT)) -> np.ndarray:
    """RGB floats of *doc* on white at *size* pixels, drawn over *like*'s viewBox when given; *doc* is left as it was."""
    kept = {name: doc.root.get(name) for name in ("viewBox", "width", "height")}
    try:
        if like is not None:
            doc.root.set("viewBox", like.root.get("viewBox"))
        doc.root.set("width", size[0])
        doc.root.set("height", size[1])
        return doc.rasterize(pixels=size, background="white")[..., :3]
    finally:
        for name, value in kept.items():
            doc.root.set(name, value)


def difference(a: np.ndarray, b: np.ndarray) -> float:
    """The mean absolute difference of two RGB renderings, 0 to 1."""
    return float(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float)).mean())


def texts(doc: vs.Document) -> str:
    """Every character of every text element of *doc*, joined with spaces."""
    return " ".join(t.characters for t in doc.root.iter() if getattr(t, "tag", None) == "text")


def tags(doc: vs.Document) -> set[str]:
    """The tags of every element of *doc*."""
    return {getattr(e, "tag", "") for e in doc.root.iter()}
