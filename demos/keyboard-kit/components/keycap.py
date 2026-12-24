"""One keycap: a flat top face with its legends, inset in a darker skirt that shows the cap's sides."""

from dataclasses import dataclass
from typing import Any

import svgwriter as svg

PROFILES = {"flat": (0.0, 0.0, 0.0), "low": (0.03, 0.08, 0.13), "high": (0.04, 0.12, 0.2)}
"""Skirt visible above, beside and below the top face, as shares of the key size."""
PRESS_DEPTH = 0.06
"""How far a key travels when pressed, as a share of the key size."""
INSET = (0.05, 0.12)
"""Smallest and usual space between the top face's edge and its legends, as shares of the key size."""


@dataclass(frozen=True)
class Style:
    """How every keycap is drawn: sizes in px, colors and legend type.

    Attributes
    ----------
    size : float
        One key unit, edge to edge.
    radius : float
        Corner radius of the skirt; the top face follows it.
    profile : str
        A ``PROFILES`` name.
    font : str
        The legends' font family.
    weight : int
        The legends' font weight.
    legend : float
        Legend size in px; legends that would not fit the top face are set smaller.
    position : str
        ``"center"`` or ``"top-left"``.
    shifted : bool
        Draw the shifted legend above the main one.
    glow : Color or None
        Backlight color for the legends, or None.
    """

    size: float
    radius: float
    profile: str
    font: str
    weight: int
    legend: float
    position: str
    shifted: bool
    glow: svg.Color | None


def keycap(label: str, shift: str, *, top: svg.Color, side: svg.Color, ink: svg.Color, style: Style,
           width: float = 1.0, gap: float = 0.0) -> svg.Grid:
    """The cap for *label*: a ``Grid`` cell that stretches to however many key units its grid cell spans.

    The skirt is the grid's box and the top face, the :func:`legends` stack, its one child, so the face
    keeps its inset at any width or height. The skirt shades from a lit upper edge, tinted by the top
    face, to a darker foot, as light from above falls on a real cap. *width* is the cap's width in key units, which the legends
    fit in, and *gap* the space between keys in px: a cap is its units' pitch less one gap.
    """
    above, beside, below = (share * style.size for share in PROFILES[style.profile])
    face = legends(label, shift, ink=ink, style=style, width=width * style.size - gap - 2 * beside,
                   height=style.size - above - below, corner_radius=max(style.radius - beside * 0.6, 0), fill=top)
    skirt = svg.gradients.blend(side.mix(top, 0.4), side, side.shade(0.18), x1=0, y1=0, x2=0, y2=1)
    return svg.Grid(face, columns=1, padding=(above, beside, below, beside), height=style.size, sizing="geometry",
                    corner_radius=style.radius, fill=skirt)


def legends(label: str, shift: str, *, ink: svg.Color, style: Style, width: float, height: float,
            **box: Any) -> svg.VStack:
    """The legends of one top face *width* by *height* px: the shifted legend over the main one.

    Word legends (``Shift``, ``Enter``) are set smaller than single characters. A stack taller than the
    face first takes room from the inset, then shrinks to fit, and so does one wider than the face. In
    the top-left position every face keeps the inset a two-line face needs, so the first lines of a row
    share one baseline. *box* goes to the ``VStack`` (its fill and corners).
    """
    least, usual = (share * style.size for share in INSET)
    word = len(label) > 1 and label.isascii()
    size = style.legend * (0.62 if word else 1.0)
    lines = [(shift, 0.78)] if shift and style.shifted else []
    lines += [(label, 1.0)] if label else []
    paint = style.glow or ink
    centered = style.position == "center"

    def stack(scale: float, rows: list[tuple[str, float]] = lines, base: float = size) -> list[svg.Text]:
        return [_legend(text, base * share * scale, paint, style) for text, share in rows]

    def tall(items: list[svg.Text], gap: float) -> float:
        return svg.VStack(*items, gap=gap).bbox.height if items else 0.0

    gap = size * 0.15
    full = tall(stack(1.0), gap)
    scale = min(1.0, (height - 2 * least - gap) / max(full - gap, 1e-9)) if full > height - 2 * least else 1.0
    wide = svg.VStack(*stack(1.0)).bbox.width if lines else 0.0
    scale = min(scale, (width - 2.5 * usual) / max(wide, 1e-9))
    two = tall(stack(1.0, [("M", 0.78), ("M", 1.0)], style.legend), style.legend * 0.15)
    inset = min(usual, max((height - (min(two, full * scale) if centered else two)) / 2, least))
    return svg.VStack(*stack(scale), gap=gap * scale, padding=(inset, usual), width=width, height=height,
                      align="center" if centered else "start", justify="center" if centered else "start",
                      sizing="geometry", **box)


def _legend(text: str, size: float, paint: svg.Color, style: Style) -> svg.Text:
    """One legend line."""
    legend = svg.text(text, fill=paint, font_family=style.font, font_weight=style.weight, font_size=size)
    if style.glow is not None:
        legend.filter = svg.filters.glow(size * 0.25, color=style.glow)
    return legend
