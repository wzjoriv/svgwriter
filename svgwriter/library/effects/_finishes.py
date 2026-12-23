"""
Finishes: hologram, crt, paper_cutout and rainbow.

Each sets the element's paint or keeps it, adds a filter chained from the filter presets and, unless
``animate=False``, a small SMIL loop, all sized to the element.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..._internal._presets import FILTERS
from ...model.color.color import as_color
from ...model.elements import FeOffset, Filter
from ...model.elements.core import Element
from ..gradients import blend
from ..registry import effect
from ._constants import (
    CRT_DURATION,
    CRT_FLICKER,
    CRT_GLOW,
    CRT_LINES,
    CRT_SHIFT,
    CUTOUT_DURATION,
    CUTOUT_FLUTTER,
    CUTOUT_ROUGHNESS,
    CUTOUT_SHADOW,
    GRAIN_FREQUENCY,
    HOLOGRAM_ANGLE,
    HOLOGRAM_COLORS,
    HOLOGRAM_DURATION,
    HOLOGRAM_FLICKER,
    HOLOGRAM_GLOW,
    HOLOGRAM_LINES,
    HOLOGRAM_RIM,
    RAINBOW_COLORS,
    RAINBOW_DURATION,
    RAINBOW_GLOW,
)
from ._parts import INDEFINITE, fit, loop

if TYPE_CHECKING:
    from ...model.elements.paint import LinearGradient
    from ...types import ColorLike

__all__ = ["crt", "hologram", "paper_cutout", "rainbow"]

SHIFT_ACROSS = "0 0;1 0"
"""A paint's ``gradientTransform`` moving it once across the element's box."""
SHIFT_BACK = "0 0;1 0;0 0"
"""A paint's ``gradientTransform`` moving it across the element's box and back."""


def _drift(sheet: LinearGradient, values: str, duration: float) -> None:
    """Move *sheet* across its box through *values* endlessly, by its ``gradientTransform``."""
    from ...model.elements.animation import AnimateTransform

    sheet.add(AnimateTransform("translate", attribute_name="gradientTransform", values=values, dur=duration,
                               repeat_count=INDEFINITE))


def _first_offset(filter_: Filter) -> Element:
    """The first ``feOffset`` anywhere in *filter_*."""
    return next(element for element in filter_.iter() if isinstance(element, FeOffset))


@effect
def hologram(element: Element, *, colors: Sequence[ColorLike] = HOLOGRAM_COLORS, animate: bool = True) -> None:
    """A hologram foil: shifting iridescent bands, a pale rim, a soft glow and faint scan lines that flicker.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    colors : sequence of Color or str, optional
        The iridescent colors, repeated across the element. Defaults to cyan, lilac, pink and mint.
    animate : bool, optional
        Let the colors drift across and the image flicker now and then. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> badge = svg.circle(40, 40, 30).effect.hologram(animate=False)
    >>> str(badge.fill.element.get("spreadMethod")), "feTile" in [child.tag for child in badge.get("filter").element]
    ('reflect', True)
    """
    size = fit(element)
    sheet = blend(*colors, angle=HOLOGRAM_ANGLE, spread_method="reflect")
    element.fill = sheet
    opacity, width = HOLOGRAM_RIM
    element.stroke = as_color("white").with_alpha(opacity)
    element.stroke_width = size(width)
    gap, darkness = HOLOGRAM_LINES
    element.filter = FILTERS.get("glow")(size(HOLOGRAM_GLOW), **size.area) >> FILTERS.get("scanlines")(
        size(gap), opacity=darkness)
    if animate:
        _drift(sheet, SHIFT_BACK, HOLOGRAM_DURATION)
        loop(element, "opacity", HOLOGRAM_FLICKER, HOLOGRAM_DURATION, discrete=True)


@effect
def crt(element: Element, *, animate: bool = True) -> None:
    """An old CRT screen: colored fringes on the edges, glowing phosphor, dark scan lines and a faint flicker.

    The element keeps its own colors; a bright one on a dark background reads best.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    animate : bool, optional
        Flicker like a tube. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title = svg.text("GAME OVER", x=0, y=30, font_size=30, fill="lime").effect.crt(animate=False)
    >>> tags = [child.tag for child in title.get("filter").element]
    >>> tags[0], "feTile" in tags, title.fill.hex
    ('feColorMatrix', True, '#00ff00')
    """
    size = fit(element)
    gap, darkness = CRT_LINES
    element.filter = (FILTERS.get("chromatic_aberration")(size(CRT_SHIFT), **size.area)
                      >> FILTERS.get("glow")(size(CRT_GLOW)) >> FILTERS.get("scanlines")(size(gap), opacity=darkness))
    if animate:
        loop(element, "opacity", CRT_FLICKER, CRT_DURATION, discrete=True)


@effect
def paper_cutout(element: Element, *, color: ColorLike | None = None, animate: bool = True) -> None:
    """Cut from colored paper: a flat color with the paper's fibers, lifted off the page on a soft shadow.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    color : Color or str, optional
        Paper color. Defaults to None, which keeps the element's own fill (the theme's primary color when it
        has none).
    animate : bool, optional
        Let the paper flutter, its shadow breathing as it lifts. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> leaf = svg.circle(40, 40, 30).effect.paper_cutout(color="tomato", animate=False)
    >>> leaf.fill.hex, [child.tag for child in leaf.get("filter").element][:2]
    ('#ff6347', ['feTurbulence', 'feDiffuseLighting'])
    """
    from ...model.theme import Theme

    size = fit(element)
    if color is not None:
        element.fill = color
    elif element.get("fill") is None:
        element.fill = Theme.current().palette.primary
    drop, blur, opacity = CUTOUT_SHADOW
    sheet = FILTERS.get("paper")(CUTOUT_ROUGHNESS, frequency=round(GRAIN_FREQUENCY / size.scale, 4),
                                 **size.area)
    cut = sheet >> FILTERS.get("drop_shadow")(0, size(drop), blur=size(blur), opacity=opacity)
    if animate:
        loop(_first_offset(cut), "dy", size.values(CUTOUT_FLUTTER), CUTOUT_DURATION)
    element.filter = cut


@effect
def rainbow(element: Element, *, colors: Sequence[ColorLike] = RAINBOW_COLORS, animate: bool = True) -> None:
    """A rainbow: bands of *colors* across the element with a soft glow, scrolling sideways without end.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    colors : sequence of Color or str, optional
        The bands, first to last; end with the first color so the scroll has no seam. Defaults to red, yellow,
        green, blue, purple and red again.
    animate : bool, optional
        Scroll the bands across. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> word = svg.text("Pride", x=0, y=30, font_size=30).effect.rainbow(animate=False)
    >>> str(word.fill.element.get("spreadMethod")), len(word.fill.element.children) > 5
    ('repeat', True)
    """
    size = fit(element)
    sheet = blend(*colors, spread_method="repeat")
    element.fill = sheet
    element.filter = FILTERS.get("glow")(size(RAINBOW_GLOW), **size.area)
    if animate:
        _drift(sheet, SHIFT_ACROSS, RAINBOW_DURATION)
