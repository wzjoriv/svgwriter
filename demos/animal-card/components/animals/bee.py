"""The bee: a striped yellow body with see-through wings, seen from the side."""

import vecscript as vs

from ._colors import INK, WHITE
from ._parts import shade


def draw(doc: vs.Group) -> None:
    """Draw a bee from the side: wings, a yellow body with stripes cut to its outline, a dark head and a stinger."""
    yellow, amber, wing_edge = "#facc15", "#ca8a04", "#94a3b8"
    body = vs.ellipse(66, 72, 36, 26)
    band = vs.rect(0, 0, body.rx * 0.24, body.ry * 2)
    stripes = body & vs.group(*(band.copy().place(body.center + (dx * body.rx, 0), at="center")
                                 for dx in (-0.12, 0.3, 0.72)))
    wing = vs.ellipse(body.at(0.72), body.rx * 0.36, body.ry * 0.82)
    wings = vs.group(*(wing.copy().rotate(turn, about="bottom_center").translate(dx, 0)
                        for turn, dx in ((-22, -9), (18, 9))))
    stinger = vs.polygon([(0, -6), (16, 0), (0, 6)]).round_corners(1).place(body.center_right + (-3, 0), at="center_left")
    head = vs.circle(body.center_left + (-2, -2), body.ry * 0.62)
    eye = vs.circle(head.center + (-head.r * 0.35, -head.r * 0.2), head.r * 0.3)
    feeler = vs.path("M0 0 q-2 -10 -10 -14", fill="none", stroke=INK, stroke_width=2.5, stroke_linecap="round")
    feelers = vs.group(*(feeler.copy().place(head.at(t), at="bottom_right") for t in (0.7, 0.78)))
    doc.add(wings.update(fill=WHITE, fill_opacity=0.85, stroke=wing_edge, stroke_width=2), stinger.update(fill=INK),
            body.update(fill=yellow), vs.path(stripes, fill=INK), shade(body, fill=amber, fill_opacity=0.35),
            feelers, head.update(fill=INK), eye.update(fill=WHITE),
            eye.copy().update(r=eye.r * 0.45).translate(-1, 0).update(fill=INK))
