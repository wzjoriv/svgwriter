"""The panda: a white face with black ears and eye patches."""

import svgwriter as svg

from ._colors import INK, WHITE
from ._parts import arc, pair, shade


def draw(doc: svg.Group) -> None:
    """Draw a panda's face: black ears and tilted eye patches on a white head, a small nose and a smile."""
    fog = "#cbd5e1"
    head = svg.circle(60, 66, 42)
    ear = svg.circle(head.at(0.635), head.r * 0.36)
    patch = svg.ellipse(head.center + (-head.r * 0.4, -head.r * 0.05), head.r * 0.24, head.r * 0.32).rotate(
        30, about="center")
    eye = svg.circle(patch.center + (head.r * 0.03, -head.r * 0.06), head.r * 0.1)
    muzzle = svg.ellipse(head.center + (0, head.r * 0.4), head.r * 0.36, head.r * 0.27)
    nose = svg.ellipse(muzzle.top_center + (0, muzzle.ry * 0.45), head.r * 0.17, head.r * 0.11)
    smile = svg.circle(nose.center + (0, -head.r * 0.02), head.r * 0.2)
    doc.add(svg.path(pair(ear, head), fill=INK), head.update(fill=WHITE), shade(head, depth=0.6, fill=fog, fill_opacity=0.7),
            svg.path(pair(patch, head), fill=INK), svg.path(pair(eye, head), fill=WHITE),
            svg.path(pair(eye.copy().update(r=eye.r * 0.45).translate(eye.r * 0.25, eye.r * 0.1), head), fill=INK),
            muzzle.update(fill="#f1f5f9"), nose.update(fill=INK), arc(smile, 0.15, 0.35, INK, 2.2))
