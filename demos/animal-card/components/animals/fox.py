"""The fox: a wide brow that narrows to the nose, pointed ears and a white mask, seen face on."""

import svgwriter as svg

from ._colors import INK, WHITE
from ._parts import pair, shade


def draw(doc: svg.Group) -> None:
    """Draw a fox's face: a wide brow and a snout down to the nose, ears with dark insides, white cheeks."""
    orange, dark, rust = "#f97316", "#7c2d12", "#c2410c"
    brow = svg.ellipse(60, 56, 46, 28)
    chin = brow.bottom_center + (0, brow.ry * 1.45)
    face = (brow | svg.polygon([brow.at(0.04), chin, brow.at(0.46)])).round_corners(4, where=lambda c: c.point.y > brow.cy)
    ear = svg.polygon([brow.at(0.59), brow.at(0.65) + (-brow.rx * 0.12, -brow.ry * 1.1), brow.at(0.73)])
    ears = pair(ear.round_corners(2.5), brow)
    inner = pair(ear.offset(-6) - face.offset(-2), brow)
    cheek = svg.circle(brow.center_left + (brow.rx * 0.12, brow.ry * 1.05), brow.rx * 0.62)
    mask = face & pair(cheek, brow)
    eye = svg.ellipse(brow.center + (-brow.rx * 0.36, brow.ry * 0.05), 4.5, 6)
    doc.add(svg.path(ears, fill=orange), svg.path(inner, fill=dark), svg.path(face, fill=orange),
            shade(face, depth=0.6, fill=rust, fill_opacity=0.3), svg.path(mask, fill=WHITE),
            svg.path(pair(eye, brow), fill=INK),
            svg.ellipse(chin + (0, -6), 6, 4.5, fill=INK))
