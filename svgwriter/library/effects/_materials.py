"""
Effects of materials and motion: metal, wind and neon.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._constants import NEON_BLUR
from ..._internal._presets import FILTERS
from ...model.color.color import as_color
from ...model.elements import (
    ColorMatrixType,
    CompositeOperator,
    FeColorMatrix,
    FeComposite,
    FeDistantLight,
    FeGaussianBlur,
    FeMerge,
    FeOffset,
    FeSpecularLighting,
    StandardInput,
)
from ...model.elements.core import Element
from ..gradients import blend, metallic
from ..registry import effect
from ._constants import (
    METAL_DURATION,
    METAL_EDGE,
    METAL_LIGHT,
    METAL_ROUNDING,
    METAL_SHADOW,
    METAL_SWEEP,
    NEON_DURATION,
    NEON_FLICKER,
    NEON_STROKE,
    NEON_TUBE,
    WIND_COLORS,
    WIND_DURATION,
    WIND_GUSTS,
    WIND_STREAK,
)
from ._parts import fit, loop, tinted

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["metal", "neon", "wind"]


@effect
def metal(element: Element, *, base: ColorLike = "#a8adb5", animate: bool = True) -> None:
    """Polished metal: banded steel (or any *base*), a dark edge, a raised highlight and a shadow.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    base : Color or str, optional
        Metal color; ``"gold"`` or ``"#b87333"`` (copper) for others. Defaults to steel.
    animate : bool, optional
        Swing the light so the highlight moves. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title = svg.text("Metal", x=0, y=30, font_size=30)
    >>> svg.effects.metal(title, base="gold").fill.element.tag
    'linearGradient'
    """
    size = fit(element)
    element.fill = metallic(base)
    edge, width = METAL_EDGE
    element.stroke = edge
    element.stroke_width = size(width)
    elevation, shine_constant, exponent, depth = METAL_LIGHT
    light = FeDistantLight(azimuth=METAL_SWEEP[0], elevation=elevation)
    if animate:
        loop(light, "azimuth", size.values(METAL_SWEEP, frequency=True), METAL_DURATION)
    rim = FeGaussianBlur(size(METAL_ROUNDING), in_=StandardInput.SOURCE_ALPHA)
    shine = FeSpecularLighting(light, in_=rim, surface_scale=size(depth), specular_constant=shine_constant,
                               specular_exponent=exponent, lighting_color="white")
    inside = FeComposite(CompositeOperator.IN, in_=shine, in2=StandardInput.SOURCE_ALPHA)
    lit = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=inside, k2=1, k3=1)
    distance, opacity = METAL_SHADOW
    drop = FeOffset(size(distance), size(distance), in_=rim)
    flood, shadow = tinted("black", drop, opacity)
    element.filter = size.filter(rim, shine, inside, lit, drop, flood, shadow, FeMerge(shadow, lit))


@effect
def wind(element: Element, *, animate: bool = True) -> None:
    """Windswept: pale air-blue, trailing a gusting streak.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    animate : bool, optional
        Let the streak gust. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title = svg.text("Wind", x=0, y=30, font_size=30)
    >>> svg.effects.wind(title).get("filter").element[0].tag
    'feGaussianBlur'
    """
    size = fit(element)
    element.fill = blend(*WIND_COLORS, angle=90)
    blur, distance, opacity = WIND_STREAK
    smear = FeGaussianBlur((size(blur), 0), in_=StandardInput.SOURCE_GRAPHIC)
    trail = FeOffset(-size(distance), 0, in_=smear)
    if animate:
        loop(trail, "dx", size.values(WIND_GUSTS), WIND_DURATION)
    faded = FeColorMatrix(ColorMatrixType.MATRIX, [1.0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, opacity, 0],
                          in_=trail)
    element.filter = size.filter(smear, trail, faded, FeMerge(faded, StandardInput.SOURCE_GRAPHIC))


@effect
def neon(element: Element, color: ColorLike | None = None, *, blur: float | None = None, animate: bool = True) -> None:
    """A neon tube: the ``neon`` filter in *color*, on a pale core with a colored rim, and the odd flicker.

    Builds on :func:`svgwriter.filters.neon` (sized to the element), adding the tube's paint and the flicker.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    color : Color or str, optional
        Tube color. Defaults to None, the current theme's accent color.
    blur : float, optional
        Radius of the tight glow, as in :func:`svgwriter.filters.neon`. Defaults to None, sized to the element.
    animate : bool, optional
        Flicker now and then. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title = svg.text("Open", x=0, y=30, font_size=30)
    >>> sum(child.tag == "feGaussianBlur" for child in svg.effects.neon(title).get("filter").element)
    2
    >>> title.stroke.hex
    '#fbbf24'
    """
    from ...model.theme import Theme

    size = fit(element)
    tube = as_color(color if color is not None else Theme.current().palette.accent)
    element.fill = tube.mix("white", NEON_TUBE)
    element.stroke = tube
    element.stroke_width = size(NEON_STROKE)
    element.filter = FILTERS.get("neon")(tube, blur=size(NEON_BLUR) if blur is None else blur, **size.area)
    if animate:
        loop(element, "opacity", NEON_FLICKER, NEON_DURATION, discrete=True)
