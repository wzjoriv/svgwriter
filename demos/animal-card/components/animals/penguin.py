"""The penguin: a black oval with a white front and orange beak and feet."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a penguin: a black body with a white front, flippers, an orange beak and feet."""
    orange = "#f59e0b"
    for x in (48, 72):
        doc.ellipse(x, 110, 11, 5, fill=orange)
    doc.ellipse(28, 70, 9, 26, fill=INK, transform="rotate(15 28 70)")
    doc.ellipse(92, 70, 9, 26, fill=INK, transform="rotate(-15 92 70)")
    doc.ellipse(60, 62, 34, 48, fill=INK)
    doc.ellipse(60, 72, 24, 36, fill=WHITE)
    for x in (49, 71):
        doc.circle(x, 36, 6, fill=WHITE)
        doc.circle(x, 37, 3, fill=INK)
    doc.polygon([(53, 46), (67, 46), (60, 56)], fill=orange)
