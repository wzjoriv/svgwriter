from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._render._spreads import padded_spreads

skia = pytest.importorskip("skia")

GRADIENTS = {
    "linear": '<linearGradient id="g" x2=".25" spreadMethod="{}"><stop offset=".2" stop-color="red"/>'
              '<stop offset=".5" stop-color="yellow"/><stop offset=".8" stop-color="blue"/></linearGradient>',
    "user": '<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="40" y1="30" x2="55" y2="40" '
            'gradientTransform="rotate(20)" spreadMethod="{}"><stop offset="0" stop-color="red"/>'
            '<stop offset="1" stop-color="blue"/></linearGradient>',
    "radial": '<radialGradient id="g" r=".2" fx=".42" fy=".45" spreadMethod="{}"><stop offset="0" stop-color="red"/>'
              '<stop offset=".6" stop-color="lime"/><stop offset="1" stop-color="blue"/></radialGradient>',
    "percent": '<radialGradient id="g" gradientUnits="userSpaceOnUse" cx="30%" cy="40%" r="10%" spreadMethod="{}">'
               '<stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></radialGradient>',
}


def drawing(gradient: str) -> svg.Document:
    return svg.Document.from_string(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120"><defs>{gradient}</defs>'
        '<rect x="10" y="10" width="120" height="90" fill="url(#g)"/>'
        '<path d="M140 10 L190 110" stroke="url(#g)" stroke-width="12"/></svg>')


def pixels(doc: svg.Document, pad: bool) -> np.ndarray:
    from svgwriter.ops._render import paint_tree

    surface = skia.Surface(200, 120)
    paint_tree(surface.getCanvas(), doc.root, lambda text: text, 200, 120, viewport=True, pad_spreads=pad)
    return surface.makeImageSnapshot().toarray().astype(int)


@pytest.mark.parametrize("spread", ["reflect", "repeat"])
@pytest.mark.parametrize("kind", list(GRADIENTS))
def test_unrolled_gradients_draw_the_same(kind, spread):
    doc = drawing(GRADIENTS[kind].format(spread))
    difference = np.abs(pixels(doc, False) - pixels(doc, True)).max(axis=2)
    assert (difference > 24).mean() < 0.002


def test_periods_cover_the_shape_and_mirror_for_reflect():
    doc = drawing(GRADIENTS["linear"].format("reflect"))
    padded_spreads(doc.root)
    gradient = doc.get_element_by_id("g")
    stops = list(gradient.iter("stop"))
    periods = round((float(gradient.get("x2")) - float(gradient.get("x1"))) / 0.25)
    assert gradient.get("spreadMethod") is None and float(gradient.get("x1")) <= 0 and float(gradient.get("x2")) >= 1
    assert len(stops) == 5 * periods
    colors = [str(s.get("stop-color")) for s in stops]
    assert colors[5:10] == colors[:5][::-1]


def test_focal_radius_is_left_to_the_renderer():
    doc = drawing('<radialGradient id="g" fr=".1" spreadMethod="repeat"><stop offset="0"/><stop offset="1"/>'
                  '</radialGradient>')
    padded_spreads(doc.root)
    assert doc.get_element_by_id("g").get("spreadMethod") == "repeat"


def test_pad_gradients_are_untouched():
    doc = drawing(GRADIENTS["linear"].format("pad"))
    padded_spreads(doc.root)
    assert len(list(doc.get_element_by_id("g").iter("stop"))) == 3
