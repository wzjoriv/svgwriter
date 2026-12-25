"""The fox: a wide brow that narrows to the nose, pointed ears and a white mask, seen face on."""

import vecscript as vs

from ._colors import INK, WHITE
from ._parts import pair, shade


def draw(doc: vs.Group) -> None:
    """Draw a fox's face: a wide brow and a snout down to the nose, ears with dark insides, white cheeks."""
    orange, dark, rust = "#f97316", "#7c2d12", "#c2410c"
    brow = vs.ellipse(60, 56, 46, 28)
    chin = brow.bottom_center + (0, brow.ry * 1.45)
    face = (brow | vs.polygon([brow.at(0.04), chin, brow.at(0.46)])).round_corners(4, where=lambda c: c.point.y > brow.cy)
    ear = vs.polygon([brow.at(0.59), brow.at(0.65) + (-brow.rx * 0.12, -brow.ry * 1.1), brow.at(0.73)])
    ears = pair(ear.round_corners(2.5), brow)
    inner = pair(ear.offset(-6) - face.offset(-2), brow)
    cheek = vs.circle(brow.center_left + (brow.rx * 0.12, brow.ry * 1.05), brow.rx * 0.62)
    mask = face & pair(cheek, brow)
    eye = vs.ellipse(brow.center + (-brow.rx * 0.36, brow.ry * 0.05), 4.5, 6)
    doc.add(vs.path(ears, fill=orange), vs.path(inner, fill=dark), vs.path(face, fill=orange),
            shade(face, depth=0.6, fill=rust, fill_opacity=0.3), vs.path(mask, fill=WHITE),
            vs.path(pair(eye, brow), fill=INK),
            vs.ellipse(chin + (0, -6), 6, 4.5, fill=INK))
