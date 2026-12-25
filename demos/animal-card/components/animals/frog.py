"""The frog: a wide green face with two bulging eyes."""

import vecscript as vs

from ._colors import INK, WHITE
from ._parts import arc, pair, shade


def draw(doc: vs.Group) -> None:
    """Draw a frog's face: a wide head with eye bumps, a pale chin, rosy cheeks and a long smile."""
    green, deep, light, rose = "#22c55e", "#15803d", "#bbf7d0", "#fda4af"
    face = vs.ellipse(60, 78, 52, 32)
    bump = vs.circle(face.at(0.67), face.ry * 0.62)
    head = face | pair(bump, face)
    chin = head & vs.ellipse(face.bottom_center, face.rx * 0.6, face.ry * 0.55)
    eye = vs.circle(bump.center, bump.r * 0.66)
    pupil = vs.circle(eye.center + (eye.r * 0.12, eye.r * 0.1), eye.r * 0.52)
    smile = vs.circle(face.center + (0, -face.ry * 0.85), face.ry * 1.05)
    cheek = vs.ellipse(face.at(0.43), 6, 4.5)
    doc.add(vs.path(head, fill=green), shade(head, fill=deep, fill_opacity=0.3), vs.path(chin, fill=light),
            vs.path(pair(eye, face), fill=WHITE), vs.path(pair(pupil, face), fill=INK),
            vs.path(pair(cheek.translate(face.rx * 0.12, -face.ry * 0.1), face), fill=rose),
            arc(smile, 0.17, 0.33, INK, 3))
