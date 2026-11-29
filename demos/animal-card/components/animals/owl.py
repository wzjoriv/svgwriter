"""The owl: an oval body with ear tufts and big round eyes."""

import svgwriter as svg

from ._colors import INK, WHITE


def draw(doc: svg.Document) -> None:
    """Draw an owl: ear tufts, a round body with a pale belly, big eyes and a small beak."""
    brown, belly, beak = "#a16207", "#fde68a", "#f59e0b"
    doc.polygon([(26, 30), (30, 6), (48, 26)], fill=brown)
    doc.polygon([(94, 30), (90, 6), (72, 26)], fill=brown)
    doc.ellipse(60, 66, 38, 46, fill=brown)
    doc.ellipse(60, 84, 24, 26, fill=belly)
    for x in (44, 76):
        doc.circle(x, 48, 15, fill=WHITE)
        doc.circle(x, 49, 7, fill=INK)
    doc.polygon([(54, 60), (66, 60), (60, 72)], fill=beak)
    for x in (48, 72):
        doc.rect(x - 6, 108, 12, 6, rx=3, fill=beak)
