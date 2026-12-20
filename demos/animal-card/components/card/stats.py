"""A stat bar: a label, a rounded track and the share of it filled in the accent color."""

import svgwriter as svg

STAT_MAX = 10
MUTED = "#64748b"
TRACK = "#e8edf3"
BORDER = "#dbe2ea"
"""Labels and the fun fact, the empty part of a bar, and the card edge with the rule above the fact."""


def stat_bar(label: str, value: int, accent: svg.Color, *, width: float) -> svg.HStack:
    """A row *width* wide: *label*, then a track filled in *accent* to *value* out of ``STAT_MAX``."""
    label_width = width * 0.3
    track_width = width - label_width
    name = svg.Overlay(svg.text(label, fill=MUTED).as_role("text"), width=label_width, align="left")
    track = svg.Overlay(svg.rect(0, 0, track_width, 8, rx=4, fill=TRACK),
                        svg.rect(0, 0, track_width * value / STAT_MAX, 8, rx=4, fill=accent), align="left")
    return svg.HStack(name, track, align="center")
