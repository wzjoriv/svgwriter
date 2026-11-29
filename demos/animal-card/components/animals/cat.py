"""The cat: a round grey face with pointed ears and whiskers."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a cat's face: a round grey head, pointed ears, green eyes with slit pupils and whiskers."""
    grey, pink, green = "#94a3b8", "#f9a8d4", "#84cc16"
    doc.polygon([(22, 50), (26, 8), (58, 32)], fill=grey)
    doc.polygon([(98, 50), (94, 8), (62, 32)], fill=grey)
    doc.polygon([(30, 40), (31, 20), (48, 32)], fill=pink)
    doc.polygon([(90, 40), (89, 20), (72, 32)], fill=pink)
    doc.circle(60, 68, 42, fill=grey)
    for x in (44, 76):
        doc.ellipse(x, 62, 8, 10, fill=green)
        doc.ellipse(x, 62, 2.5, 8, fill=INK)
    doc.polygon([(54, 78), (66, 78), (60, 85)], fill=pink)
    for side in (-1, 1):
        for dy in (-8, 8):
            doc.line(60 + side * 12, 88, 60 + side * 36, 88 + dy, stroke=WHITE, stroke_width=2, stroke_linecap="round")
