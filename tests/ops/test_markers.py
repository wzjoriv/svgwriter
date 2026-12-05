from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

BLUE = (0.0, 0.0, 1.0, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)


def draw(body: str, style: str = "") -> np.ndarray:
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        f'<style>{style}</style><defs><marker id="m" markerWidth="2" markerHeight="2" fill="blue">'
        '<rect width="50" height="50"/></marker></defs>' + body + "</svg>")
    return doc.rasterize(background="white")


@pytest.mark.parametrize("overflow, painted", [("hidden", False), ("visible", True)])
def test_content_is_clipped_to_the_marker_viewport(overflow: str, painted: bool) -> None:
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><defs>'
        f'<marker id="m" markerWidth="2" markerHeight="2" overflow="{overflow}" fill="blue">'
        '<rect width="50" height="50"/></marker></defs>'
        '<path d="M10 10 L10 10" stroke-width="10" marker-end="url(#m)"/></svg>')
    pixels = doc.rasterize(background="white")
    assert np.allclose(pixels[15, 15], BLUE, atol=0.02)
    assert np.allclose(pixels[45, 45], BLUE if painted else WHITE, atol=0.02)


def test_content_inherits_from_the_marker() -> None:
    pixels = draw('<path d="M10 10 L50 10" fill="red" marker-start="url(#m)"/>')
    assert np.allclose(pixels[11, 11], BLUE, atol=0.02)


def test_marker_properties_inherit_and_come_from_css() -> None:
    pixels = draw('<g marker-start="url(#m)"><path d="M10 10 L50 10"/></g><path class="end" d="M10 60 L50 60"/>',
                  ".end { marker-end: url(#m) }")
    assert np.allclose(pixels[11, 11], BLUE, atol=0.02)
    assert np.allclose(pixels[61, 51], BLUE, atol=0.02)


def test_marker_shorthand_applies_from_css_but_not_as_attribute() -> None:
    pixels = draw('<path class="all" d="M10 10 L50 10"/><path marker="url(#m)" d="M10 60 L50 60"/>',
                  ".all { marker: url(#m) }")
    assert np.allclose(pixels[11, 51], BLUE, atol=0.02)
    assert np.allclose(pixels[61, 51], WHITE, atol=0.02)


@pytest.mark.parametrize("where", ["attribute", "style"])
def test_opacity_and_filters_act_on_the_shape_and_its_markers_together(where: str) -> None:
    effect = 'opacity="0.5"' if where == "attribute" else 'style="opacity:0.5"'
    pixels = draw(f'<path d="M10 10 L60 10" stroke="blue" stroke-width="10" transform="translate(0 20)" '
                  f'{effect} marker-end="url(#m)"/>')
    line, head, overlap = pixels[30, 30], pixels[45, 75], pixels[30, 62]
    assert np.allclose(line, head, atol=0.02) and np.allclose(line, overlap, atol=0.02)  # one composite
    assert 0.4 < line[0] < 0.6  # half-faded blue over white


def test_a_filter_reaches_the_marker_head() -> None:
    doc = svg.Document(120, 40)
    line = doc.line(10, 20, 80, 20, stroke="blue", stroke_width=4, marker_end=svg.markers.arrow(color="blue"))
    line.filter = svg.filters.blur(3)
    pixels = np.asarray(doc.rasterize(scale=2))
    assert pixels[40, 165, 3] < 0.6  # the head's tip is blurred too, not drawn sharp over the blur
    assert pixels[25, 160, 3] > 0.02  # and its blur spreads beside it
