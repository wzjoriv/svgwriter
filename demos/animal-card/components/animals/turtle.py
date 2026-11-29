"""The turtle: a domed shell with round plates, seen from the side."""

import svgwriter as svg

from ._colors import INK


def draw(doc: svg.Document) -> None:
    """Draw a turtle from the side: a domed shell with plates, a round head, short legs and a tail."""
    shell, rim, plate, skin = "#16a34a", "#15803d", "#4ade80", "#86efac"
    for x in (26, 48, 70):
        doc.rect(x, 80, 14, 20, rx=6, fill=skin)
    doc.polygon([(6, 84), (20, 78), (20, 88)], fill=skin)
    doc.circle(100, 68, 14, fill=skin)
    doc.circle(104, 64, 3, fill=INK)
    doc.path("M14 86 A44 44 0 0 1 98 86 Z", fill=shell)
    doc.circle(56, 64, 11, fill=plate)
    doc.circle(34, 76, 7, fill=plate)
    doc.circle(78, 76, 7, fill=plate)
    doc.rect(10, 84, 92, 7, rx=3.5, fill=rim)
