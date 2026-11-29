"""The hedgehog: a spiky brown back and a pointed face, seen from the side."""

import math

import svgwriter as svg

from ._colors import INK


def draw(doc: svg.Document) -> None:
    """Draw a hedgehog from the side: a spiky brown back, a pointed tan face and a dark nose."""
    spines, skin = "#78350f", "#e7c9a0"
    cx, cy = 54, 88
    points = [(cx - 46, cy)]
    for step in range(1, 18):
        angle = math.pi * (1 - step / 18)
        radius = 46 if step % 2 else 36
        points.append((cx + radius * math.cos(angle), cy - radius * math.sin(angle)))
    points.append((cx + 46, cy))
    for x in (34, 66):
        doc.rect(x, 84, 12, 14, rx=5, fill=skin)
    doc.polygon(points, fill=spines)
    doc.path("M76 92 Q74 62 92 64 L116 84 Q100 94 76 92 Z", fill=skin)
    doc.circle(115, 84, 4, fill=INK)
    doc.circle(92, 74, 3, fill=INK)
