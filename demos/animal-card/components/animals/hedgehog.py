"""The hedgehog: a spiky brown back and a pointed face, seen from the side."""

import svgwriter as svg

from ._colors import INK
from ._parts import shade


def draw(doc: svg.Group) -> None:
    """Draw a hedgehog from the side: spines zigzagging round its back, a pointed tan face, a nose and feet."""
    spine_brown, dark, skin, rose = "#78350f", "#451a03", "#e7c9a0", "#fda4af"
    back = svg.ellipse(48, 84, 40, 32)
    above = svg.rect(*(back.bbox.top_left + (-back.rx, -back.ry)), back.rx * 4, back.ry * 1.9)
    spines = back.offset(3).zigzag(8, 6) & above
    face = svg.circle(back.center_right + (-back.rx * 0.12, -back.ry * 0.3), back.ry * 0.52)
    tip = face.center_right + (face.r * 1.05, face.r * 0.55)
    head = (face | svg.polygon([face.at(0.68), tip, face.at(0.22)])).round_corners(3)
    eye = svg.circle(face.center + (face.r * 0.25, -face.r * 0.15), 3)
    foot = svg.ellipse(0, 0, back.rx * 0.18, back.ry * 0.16)
    feet = svg.group(*(foot.copy().place(back.center + (dx * back.rx, -2), at="top_center") for dx in (-0.45, 0.3)))
    doc.add(feet.update(fill=skin), svg.path(spines, fill=spine_brown), shade(spines, fill=dark, fill_opacity=0.4),
            svg.path(head, fill=skin), eye.update(fill=INK), svg.circle(tip + (-2.5, -1), 4, fill=INK),
            svg.ellipse(eye.center + (-2, 8), 4, 2.6, fill=rose, fill_opacity=0.8))
