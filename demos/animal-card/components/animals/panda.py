"""The panda: a white face with black ears and eye patches."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a panda's face: black ears and eye patches on a white head, a small black nose."""
    for x in (26, 94):
        doc.circle(x, 30, 15, fill=INK)
    doc.circle(60, 66, 44, fill=WHITE)
    for x, turn in ((42, 30), (78, -30)):
        doc.ellipse(x, 62, 10, 14, fill=INK, transform=f"rotate({turn} {x} 62)")
        doc.circle(x, 59, 4, fill=WHITE)
    doc.ellipse(60, 82, 8, 5, fill=INK)
    doc.path("M52 92 Q60 98 68 92", fill="none", stroke=INK, stroke_width=2.5, stroke_linecap="round")
