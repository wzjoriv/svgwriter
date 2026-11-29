"""The fox: a face of triangles, orange above and white below."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw a fox's face: pointed ears, an orange head narrowing to the nose, white cheeks."""
    orange, dark = "#f97316", "#9a3412"
    doc.polygon([(20, 46), (28, 8), (54, 32)], fill=orange)
    doc.polygon([(92, 8), (100, 46), (66, 32)], fill=orange)
    doc.polygon([(27, 38), (31, 18), (45, 32)], fill=dark)
    doc.polygon([(89, 18), (93, 38), (75, 32)], fill=dark)
    doc.path("M16 44 Q60 18 104 44 L60 108 Z", fill=orange)
    doc.path("M16 44 Q36 74 60 80 Q84 74 104 44 L60 108 Z", fill=WHITE)
    for x in (44, 76):
        doc.circle(x, 58, 5, fill=INK)
    doc.circle(60, 102, 6, fill=INK)
