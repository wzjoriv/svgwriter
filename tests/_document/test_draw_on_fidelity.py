"""``doc.draw_on(figure)`` looks like ``doc.rasterize()``: one small document per feature, compared pixel by pixel."""

from __future__ import annotations

import io
import warnings

import numpy as np
import pytest

import svgwriter as svg

THRESHOLD = 0.01
"""Largest mean absolute difference per channel (0..1) for shapes and pictures."""
TEXT_THRESHOLD = 0.03
"""The same for text, which matplotlib hints its own way (positions and fonts still match)."""


@pytest.fixture
def plt():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot

    yield pyplot
    pyplot.close("all")


def _shapes(doc):
    doc.rect(10, 10, 60, 40, rx=6, fill="teal", stroke="black", stroke_width=3)
    doc.path("M90 20 C120 0 140 60 170 30 Z", fill="orange", fill_rule="evenodd")
    doc.ellipse(60, 90, 40, 15, fill="purple")


def _gradients(doc):
    doc.rect(10, 10, 80, 100, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue")))
    doc.circle(140, 60, 40, fill=svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "navy")))


def _pattern(doc):
    doc.rect(10, 10, 180, 100, fill=svg.patterns.checker(size=10, color="teal"), opacity=0.6)


def _markers_and_dashes(doc):
    doc.circle(60, 60, 40, fill="none", stroke="tomato", stroke_width=8, stroke_dasharray="60 30")
    line = doc.path("M120 100 L180 20", stroke="black", stroke_width=3)
    line.marker_end = svg.markers.arrow()


def _clip(doc):
    doc.rect(0, 0, 200, 120, fill="gold").clip(svg.circle(100, 60, 50))


def _mask_and_filter(doc):
    doc.rect(20, 20, 70, 70, fill="green", filter=svg.filters.blur(4))
    doc.rect(110, 20, 70, 70, fill="navy").mask = svg.Mask(svg.rect(110, 20, 35, 70, fill="white"))


def _text(doc):
    doc.text("Plain sans", x=10, y=30, font_size=20)
    text = doc.text("Bold ", x=10, y=70, font_size=22, font_family="serif")
    text.append(svg.TSpan("and red", fill="red", font_weight="bold"))
    doc.text("S P A C E D", x=10, y=105, font_size=14, letter_spacing=3, stroke="blue", stroke_width=0.5)


def _text_path(doc):
    guide = doc.defs.add(svg.Path("M10 90 Q100 0 190 90", id="arc"))
    text = doc.add(svg.Text(font_size=16))
    text.append(svg.TextPath("along a curve of text", href=guide))


def _image(doc):
    pixels = np.zeros((20, 20, 4), dtype=np.float32)
    pixels[..., 0], pixels[..., 3] = np.linspace(0, 1, 20)[None, :], 1
    doc.add(svg.Image(pixels, 20, 20, 160, 80))


def _opacity_and_transforms(doc):
    group = doc.add(svg.Group(opacity=0.5))
    group.add(svg.rect(20, 20, 80, 60, fill="red")).rotate(15)
    doc.add(svg.Group(transform="translate(100 10) scale(1.5)")).add(svg.rect(0, 0, 40, 40, fill="blue"))


def _percent(doc):
    doc.rect(0, 0, "100%", "50%", fill="skyblue")
    doc.circle("50%", "75%", "10%", fill="coral")


def _compare(plt, doc) -> float:
    reference = doc.rasterize(scale=1)
    rows, columns = reference.shape[:2]
    figure = plt.figure(figsize=(columns / 100, rows / 100), dpi=100)
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)  # no font lookups that miss
        warnings.simplefilter("ignore", svg.errors.ExportLossWarning)
        doc.draw_on(figure)
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=100)
    buffer.seek(0)
    got = plt.imread(buffer)[..., :3]
    want = reference[..., :3] * reference[..., 3:4] + (1 - reference[..., 3:4])
    return float(np.abs(got - want).mean())


@pytest.mark.parametrize("feature", ["shapes", "gradients", "pattern", "markers_and_dashes", "clip",
                                     "mask_and_filter", "text", "text_path", "image", "opacity_and_transforms",
                                     "percent"])
def test_matplotlib_matches_the_renderer(plt, feature):
    doc = svg.Document(200, 120)
    globals()[f"_{feature}"](doc)
    assert _compare(plt, doc) < (TEXT_THRESHOLD if feature.startswith("text") else THRESHOLD)


def test_registered_fonts_reach_matplotlib_as_files(plt):
    from matplotlib.text import Text

    doc = svg.Document(200, 60)
    doc.text("Heavy", x=10, y=40, font_size=30, font_weight=900, font_family="sans-serif")
    texts = [artist for artist in doc.draw_on(plt.figure()) if isinstance(artist, Text)]
    assert texts and all(text.get_fontproperties().get_file() for text in texts)
