"""One keycap: a flat top face with its legends, inset in a darker skirt that shows the cap's sides."""

from dataclasses import dataclass

import svgwriter as svg

PROFILES = {"flat": (0.0, 0.0, 0.0), "low": (0.03, 0.08, 0.13), "high": (0.04, 0.12, 0.2)}
"""Skirt visible above, beside and below the top face, as shares of the key size."""
PRESS_DEPTH = 0.06
"""How far a key travels when pressed, as a share of the key size."""


@dataclass(frozen=True)
class Style:
    """How every keycap is drawn: sizes in px, colours and legend type."""

    size: float                 # one key unit, edge to edge
    radius: float               # corner radius of the skirt; the top face follows it
    profile: str                # a PROFILES name
    font: str
    weight: int
    legend: float               # legend size in px
    position: str               # "center" or "top-left"
    shifted: bool               # draw the shifted legend above the main one
    glow: svg.Color | None      # backlight colour for the legends, or None


def keycap(label: str, shift: str, *, top: svg.Color, side: svg.Color, ink: svg.Color, style: Style) -> svg.Grid:
    """The cap for *label*: a ``Grid`` cell that stretches to however many key units its grid cell spans.

    The skirt is the grid's background and the top face its one child, so the face keeps its inset at any
    width or height. Word legends (``Shift``, ``Enter``) are set smaller than single characters.
    """
    above, beside, below = (share * style.size for share in PROFILES[style.profile])
    word = len(label) > 1 and label.isascii()
    size = style.legend * (0.62 if word else 1.0)
    paint = style.glow or ink
    legends = []
    if shift and style.shifted:
        legends.append(_legend(shift, size * 0.78, paint, style))
    if label:
        legends.append(_legend(label, size, paint, style))
    centered = style.position == "center"
    face = svg.VStack(*legends, gap=size * 0.15, padding=style.size * 0.12,
                      align="center" if centered else "start", justify="center" if centered else "start",
                      measure="geometry",
                      background=svg.rect(0, 0, 1, 1, rx=max(style.radius - beside * 0.6, 0), fill=top))
    cap = svg.Grid(face, columns=1, padding=(above, beside, below, beside), height=style.size, measure="geometry",
                   background=svg.rect(0, 0, 1, 1, rx=style.radius, fill=side))
    return cap


def _legend(text: str, size: float, paint: svg.Color, style: Style) -> svg.Text:
    """One legend line."""
    legend = svg.text(text, fill=paint, font_family=style.font, font_weight=style.weight, font_size=size)
    if style.glow is not None:
        legend.filter = svg.filters.glow(size * 0.25, color=style.glow)
    return legend
