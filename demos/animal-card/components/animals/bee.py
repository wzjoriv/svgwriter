"""The bee: a striped yellow body with see-through wings, seen from the side."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a bee from the side: wings, a striped yellow body, a dark head with antennae and a stinger."""
    yellow = "#facc15"
    doc.ellipse(52, 38, 14, 22, fill=WHITE, stroke="#94a3b8", stroke_width=2, transform="rotate(-20 52 38)")
    doc.ellipse(74, 38, 14, 22, fill=WHITE, stroke="#94a3b8", stroke_width=2, transform="rotate(20 74 38)")
    doc.polygon([(92, 66), (112, 72), (92, 78)], fill=INK)
    doc.ellipse(62, 72, 34, 26, fill=yellow)
    for x in (56, 76):
        doc.rect(x - 4, 48, 8, 48, rx=4, fill=INK)
    doc.circle(24, 70, 15, fill=INK)
    doc.circle(19, 66, 4, fill=WHITE)
    doc.path("M20 56 Q14 42 6 40", fill="none", stroke=INK, stroke_width=2.5, stroke_linecap="round")
    doc.path("M28 56 Q28 42 22 36", fill="none", stroke=INK, stroke_width=2.5, stroke_linecap="round")
