"""A stat bar: a label, a rounded track and the share of it filled in the accent colour."""

import svgwriter as svg

STAT_MAX = 10
MUTED = "#64748b"   # labels and the fun fact
TRACK = "#e8edf3"   # the empty part of a bar
BORDER = "#dbe2ea"  # the card edge and the rule above the fact


def stat_bar(doc: svg.Document, label: str, value: int, accent: svg.Color, *, x: float, y: float,
             width: float) -> None:
    """Draw *label* and a bar for *value* out of ``STAT_MAX`` at (*x*, *y*), *width* wide."""
    label_w = width * 0.3
    track_w = width - label_w
    doc.text(label, x=x, y=y + 8, fill=MUTED).as_role("text")
    doc.rect(x + label_w, y, track_w, 8, rx=4, fill=TRACK)
    doc.rect(x + label_w, y, track_w * value / STAT_MAX, 8, rx=4, fill=accent)
