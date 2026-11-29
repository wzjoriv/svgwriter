"""Shell styles: the body behind the display and the keys."""

from collections.abc import Callable, Mapping

import svgwriter as svg

HARD_SHADOW = 8     # offset of the brutal style's solid shadow
SOFT_SHADOW = 14    # blur of the soft style's shadow
def _default(body: svg.Rect, accent: svg.Color, palette: Mapping[str, svg.Color]) -> None:
    body.as_role("box")
    body.filter = svg.filters.drop_shadow(0, 6, blur=10, opacity=0.25)


def _flat(body: svg.Rect, accent: svg.Color, palette: Mapping[str, svg.Color]) -> None:
    body.as_role("surface")


def _brutal(body: svg.Rect, accent: svg.Color, palette: Mapping[str, svg.Color]) -> None:
    body.fill, body.stroke, body.stroke_width = palette["white"], palette["black"], 3
    body.filter = svg.filters.drop_shadow(HARD_SHADOW, HARD_SHADOW, blur=0, color=palette["black"])


def _soft(body: svg.Rect, accent: svg.Color, palette: Mapping[str, svg.Color]) -> None:
    body.as_role("surface")
    body.filter = svg.filters.drop_shadow(0, 10, blur=SOFT_SHADOW, color=accent.darken(0.3), opacity=0.35)


def _glass(body: svg.Rect, accent: svg.Color, palette: Mapping[str, svg.Color]) -> None:
    body.fill, body.fill_opacity = palette["white"], 0.35
    body.stroke, body.stroke_width, body.stroke_opacity = palette["white"], 1.5, 0.7
    body.filter = svg.filters.drop_shadow(0, 8, blur=16, color=palette["shade"], opacity=0.2)


SHELLS: dict[str, Callable[[svg.Rect, svg.Color, Mapping[str, svg.Color]], None]] = {
    "default": _default, "flat": _flat, "brutal": _brutal, "soft": _soft, "glass": _glass,
}
"""How each style dresses the shell's rect, given the accent colour and the theme palette."""


def shell(style: str, *, radius: float, accent: svg.Color, palette: Mapping[str, svg.Color]) -> svg.Rect:
    """The shell's background rect in *style*; the layout group sizes it."""
    body = svg.rect(0, 0, 1, 1, rx=radius)
    SHELLS[style](body, accent, palette)
    return body
