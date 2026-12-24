"""The frog: a wide green face with two bulging eyes."""

import svgwriter as svg

from ._colors import INK, WHITE
from ._parts import arc, pair, shade


def draw(doc: svg.Group) -> None:
    """Draw a frog's face: a wide head with eye bumps, a pale chin, rosy cheeks and a long smile."""
    green, deep, light, rose = "#22c55e", "#15803d", "#bbf7d0", "#fda4af"
    face = svg.ellipse(60, 78, 52, 32)
    bump = svg.circle(face.at(0.67), face.ry * 0.62)
    head = face | pair(bump, face)
    chin = head & svg.ellipse(face.bottom_center, face.rx * 0.6, face.ry * 0.55)
    eye = svg.circle(bump.center, bump.r * 0.66)
    pupil = svg.circle(eye.center + (eye.r * 0.12, eye.r * 0.1), eye.r * 0.52)
    smile = svg.circle(face.center + (0, -face.ry * 0.85), face.ry * 1.05)
    cheek = svg.ellipse(face.at(0.43), 6, 4.5)
    doc.add(svg.path(head, fill=green), shade(head, fill=deep, fill_opacity=0.3), svg.path(chin, fill=light),
            svg.path(pair(eye, face), fill=WHITE), svg.path(pair(pupil, face), fill=INK),
            svg.path(pair(cheek.translate(face.rx * 0.12, -face.ry * 0.1), face), fill=rose),
            arc(smile, 0.17, 0.33, INK, 3))
