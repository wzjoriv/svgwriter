"""The frog: a wide green face with two bulging eyes."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a frog's face: a wide green head, two bulging eyes, rosy cheeks and a long smile."""
    green, light = "#22c55e", "#bbf7d0"
    for x in (34, 86):
        doc.circle(x, 44, 18, fill=green)
    doc.ellipse(60, 76, 50, 32, fill=green)
    doc.ellipse(60, 94, 28, 12, fill=light)
    for x in (34, 86):
        doc.circle(x, 42, 11, fill=WHITE)
        doc.circle(x, 43, 6, fill=INK)
    for x in (24, 96):
        doc.circle(x, 76, 6, fill="#fda4af")
    doc.path("M40 70 Q60 82 80 70", fill="none", stroke=INK, stroke_width=3, stroke_linecap="round")
