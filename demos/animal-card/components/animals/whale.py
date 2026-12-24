"""The whale: a round blue body with a tail fluke, a grooved belly and a spout, seen from the side."""

import svgwriter as svg

from ._colors import INK
from ._parts import arc, shade


def draw(doc: svg.Group) -> None:
    """Draw a whale from the side: a round body tapering to a fluke, a pale grooved belly, a smile and a spout."""
    blue, deep, belly_blue, spray = "#3b82f6", "#1d4ed8", "#bfdbfe", "#93c5fd"
    body = svg.ellipse(46, 70, 40, 28)
    root = body.center_right + (body.rx * 0.35, -body.ry * 0.1)
    stalk = svg.polygon([body.at(0.9), root, body.at(0.1)])
    lobe = svg.ellipse(root + (body.rx * 0.22, 0), body.rx * 0.32, body.ry * 0.2)
    fluke = lobe.copy().rotate(-38, about=root) | lobe.copy().rotate(38, about=root)
    trunk = body | stalk
    whale = trunk | fluke
    belly = body & svg.ellipse(body.bottom_center + (-body.rx * 0.1, body.ry * 0.05), body.rx * 0.95, body.ry * 0.5)
    grooves = belly & svg.group(*(svg.rect(*(belly.bbox.top_left + (0, dy)), belly.bbox.width, 1.6)
                                  for dy in (8, 13, 18)))
    eye = svg.circle(body.center + (-body.rx * 0.5, -body.ry * 0.05), 4)
    smile = svg.circle(eye.center + (body.rx * 0.08, -body.ry * 0.1), body.ry * 0.45)
    hole = body.at(0.7)
    stem = svg.rect(0, 0, 5, body.ry * 0.45, rx=2.5).place(hole + (0, -2), at="bottom_center")
    drop = svg.circle(stem.bbox.top_center + (-7, 0), 5)
    doc.add(svg.path(whale, fill=blue), shade(trunk, fill=deep, fill_opacity=0.25), svg.path(belly, fill=belly_blue),
            svg.path(grooves, fill=blue, fill_opacity=0.25), eye.update(fill=INK), arc(smile, 0.2, 0.4, INK, 2),
            stem.update(fill=spray), drop.update(fill=spray), drop.copy().translate(14, 0))
