"""The bee: a striped yellow body with see-through wings, seen from the side."""

import svgwriter as svg

from ._colors import INK, WHITE
from ._parts import shade


def draw(doc: svg.Group) -> None:
    """Draw a bee from the side: wings, a yellow body with stripes cut to its outline, a dark head and a stinger."""
    yellow, amber, wing_edge = "#facc15", "#ca8a04", "#94a3b8"
    body = svg.ellipse(66, 72, 36, 26)
    band = svg.rect(0, 0, body.rx * 0.24, body.ry * 2)
    stripes = body & svg.group(*(band.copy().place(body.center + (dx * body.rx, 0), at="center")
                                 for dx in (-0.12, 0.3, 0.72)))
    wing = svg.ellipse(body.at(0.72), body.rx * 0.36, body.ry * 0.82)
    wings = svg.group(*(wing.copy().rotate(turn, about="bottom_center").translate(dx, 0)
                        for turn, dx in ((-22, -9), (18, 9))))
    stinger = svg.polygon([(0, -6), (16, 0), (0, 6)]).round_corners(1).place(body.center_right + (-3, 0), at="center_left")
    head = svg.circle(body.center_left + (-2, -2), body.ry * 0.62)
    eye = svg.circle(head.center + (-head.r * 0.35, -head.r * 0.2), head.r * 0.3)
    feeler = svg.path("M0 0 q-2 -10 -10 -14", fill="none", stroke=INK, stroke_width=2.5, stroke_linecap="round")
    feelers = svg.group(*(feeler.copy().place(head.at(t), at="bottom_right") for t in (0.7, 0.78)))
    doc.add(wings.update(fill=WHITE, fill_opacity=0.85, stroke=wing_edge, stroke_width=2), stinger.update(fill=INK),
            body.update(fill=yellow), svg.path(stripes, fill=INK), shade(body, fill=amber, fill_opacity=0.35),
            feelers, head.update(fill=INK), eye.update(fill=WHITE),
            eye.copy().update(r=eye.r * 0.45).translate(-1, 0).update(fill=INK))
