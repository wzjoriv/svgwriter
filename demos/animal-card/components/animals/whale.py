"""The whale: a round blue body with a tail fluke and a spout, seen from the side."""

import svgwriter as svg

from ._colors import INK


def draw(doc: svg.Document) -> None:
    """Draw a whale from the side: a round blue body, a pale belly, a tail fluke and a spout."""
    blue, belly, spray = "#3b82f6", "#bfdbfe", "#93c5fd"
    doc.path("M8 72 Q10 34 56 34 Q96 34 102 64 L118 48 L114 70 L118 92 L102 78 Q94 100 56 100 Q8 100 8 72 Z",
             fill=blue)
    doc.path("M12 82 Q60 94 100 78 Q92 96 56 96 Q20 96 12 82 Z", fill=belly)
    doc.circle(30, 64, 4, fill=INK)
    doc.path("M22 78 Q30 84 38 78", fill="none", stroke=INK, stroke_width=2, stroke_linecap="round")
    doc.rect(50, 16, 5, 16, rx=2.5, fill=spray)
    doc.circle(44, 12, 5, fill=spray)
    doc.circle(61, 12, 5, fill=spray)
