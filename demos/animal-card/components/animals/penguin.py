"""The penguin: a black egg with a heart-shaped white front, flippers, an orange beak and feet."""

import svgwriter as svg

from ._colors import INK, WHITE
from ._parts import pair, shade


def draw(doc: svg.Group) -> None:
    """Draw a penguin: a black body whose white front rises into a heart round the eyes, flippers, beak and feet."""
    orange, rose = "#f59e0b", "#fda4af"
    body = svg.ellipse(60, 62, 34, 48)
    flipper = svg.ellipse(body.at(0.45), body.rx * 0.26, body.ry * 0.5).rotate(18, about="top_center")
    brow = svg.circle(body.center + (-body.rx * 0.28, -body.ry * 0.46), body.rx * 0.36)
    front = body & (pair(brow, body) | svg.ellipse(body.center + (0, body.ry * 0.2), body.rx * 0.72, body.ry * 0.7))
    eye = svg.circle(brow.center + (brow.r * 0.1, 0), brow.r * 0.3)
    beak = svg.polygon([(-7, 0), (7, 0), (0, 9)]).round_corners(2).place(
        brow.center + (body.rx * 0.28, brow.r * 0.55), at="top_center")
    foot = svg.ellipse(body.bottom_center + (-body.rx * 0.33, -1), 11, 5)
    cheek = svg.ellipse(eye.center + (-eye.r * 0.4, eye.r * 2.3), 4.5, 3)
    doc.add(svg.path(pair(foot, body), fill=orange), svg.path(pair(flipper, body), fill=INK),
            body.update(fill=INK), svg.path(front, fill=WHITE), shade(front, fill="#e2e8f0"),
            svg.path(pair(eye, body), fill=INK), svg.path(pair(cheek, body), fill=rose, fill_opacity=0.8),
            beak.update(fill=orange))
