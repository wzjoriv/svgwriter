"""
Color arithmetic: alpha, lightness, mixing and scaling.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from numbers import Real
from typing import TYPE_CHECKING, cast

from ..._internal._typing import Opacity
from ._channels import ColorChannels
from ._constants import DEGREES, HUE_CHANNEL, HUE_METHODS
from ._spaces import Triple, color_space, convert

if TYPE_CHECKING:
    from typing_extensions import Self

    from ...types import ColorLike, ColorSpaceName, HueMethod
    from .color import Color

__all__ = ["ColorBlending", "hue_pair"]

ACHROMATIC = 1e-6
"""Chroma or saturation at or below which a hue is powerless (CSS Color 4: it takes the other colour's hue)."""


def hue_pair(start: float, end: float, method: str) -> tuple[float, float]:
    """Two hues adjusted so a straight line between them follows a CSS Color 4 hue interpolation method."""
    start, end = start % DEGREES, end % DEGREES
    turn = end - start
    if method == "shorter":
        if turn > DEGREES / 2:
            start += DEGREES
        elif turn < -DEGREES / 2:
            end += DEGREES
    elif method == "longer":
        if 0 < turn < DEGREES / 2:
            start += DEGREES
        elif -DEGREES / 2 < turn <= 0:
            end += DEGREES
    elif method == "increasing":
        if end < start:
            end += DEGREES
    elif start < end:
        start += DEGREES
    return start, end


def _powerless(space: str, coords: Triple) -> bool:
    if space == "hsl":
        return coords[1] <= ACHROMATIC or not ACHROMATIC < coords[2] < 1 - ACHROMATIC
    if space == "hwb":
        return coords[1] + coords[2] >= 1 - ACHROMATIC
    return coords[1] <= ACHROMATIC * (100 if space == "lch" else 1)


def _lerp(start: Sequence[float], end: Sequence[float], weight: float) -> Triple:
    a, b, c = (s + (e - s) * weight for s, e in zip(start, end, strict=True))
    return (a, b, c)


def _premultiplied(coords: Sequence[float], alpha: float, hue_at: int | None) -> Triple:
    """*coords* scaled by *alpha*, except the hue (CSS Color 4 section 12.3)."""
    a, b, c = (v if i == hue_at or alpha == 1.0 else v * alpha for i, v in enumerate(coords))
    return (a, b, c)


def _unpremultiplied(coords: Sequence[float], alpha: float, hue_at: int | None) -> Triple:
    """The inverse of :func:`_premultiplied`; unchanged when *alpha* is 0 (nothing to divide by)."""
    if alpha in (0.0, 1.0):
        return (coords[0], coords[1], coords[2])
    a, b, c = (v if i == hue_at else v / alpha for i, v in enumerate(coords))
    return (a, b, c)


class ColorBlending(ColorChannels):
    """Adjustments and operators shared by :class:`~svgwriter.model.color.Color`."""

    def with_alpha(self, alpha: Opacity) -> Self:
        """Return the same color with a different alpha.

        Parameters
        ----------
        alpha : float
            New opacity in ``0..1``.

        Returns
        -------
        Color
            A copy with the given alpha.

        Raises
        ------
        ValueError
            If `alpha` is outside ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("red").with_alpha(0.5).a
        0.5
        """
        return replace(self, a=float(alpha), name=None if alpha != 1 else self.name)

    def lighten(self, amount: Opacity) -> Color:
        """Raise HSL lightness by an amount.

        Parameters
        ----------
        amount : float
            Change in lightness on a ``0..1`` scale; negative darkens. The result is clamped.

        Returns
        -------
        Color
            The adjusted color.

        See Also
        --------
        darken : Lower lightness instead.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(0.5, 0.5, 0.5).lighten(0.2).hex
        '#b2b2b2'
        """
        from .color import Color, clamp

        if amount.__class__ is not float and amount.__class__ is not int and not isinstance(amount, Real):
            from ._vector import promote

            return promote(cast("Color", self)).lighten(amount)
        h, s, light = self.hsl
        return Color.from_hsl(h, s, clamp(light + amount, 0.0, 1.0), self.a)

    def darken(self, amount: Opacity) -> Color:
        """Lower HSL lightness by an amount.

        Parameters
        ----------
        amount : float
            Decrease in lightness on a ``0..1`` scale.

        Returns
        -------
        Color
            The adjusted color.

        See Also
        --------
        lighten : Raise lightness instead.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(0.5, 0.5, 0.5).darken(0.2).hex
        '#4c4c4c'
        """
        return self.lighten(-amount)

    def mix(self, other: ColorLike, weight: Opacity = 0.5, *, space: ColorSpaceName = "srgb",
            hue: HueMethod = "shorter") -> Color:
        """Blend with another color in a chosen space, as CSS ``color-mix()`` does.

        Parameters
        ----------
        other : Color or str or sequence of float
            The color to mix in.
        weight : float, optional
            Share of `other` in the result, from 0 to 1. Defaults to 0.5.
        space : str, optional
            Where to interpolate, by its CSS ``color-mix()`` name (``-`` or ``_``): ``"srgb"`` channels,
            ``"srgb-linear"`` (physically even blending of light), ``"display-p3"``, ``"a98-rgb"``,
            ``"rec2020"``, CIE ``"lab"``, ``"oklab"`` (perceptually even steps), CIE ``"xyz"``
            (``"xyz-d65"``) or ``"xyz-d50"``, or a polar space whose hue travels round the wheel:
            ``"hsl"``, ``"hwb"``, ``"lch"`` or ``"oklch"`` (saturated colors stay saturated).
            Defaults to ``"srgb"``.
        hue : {"shorter", "longer", "increasing", "decreasing"}, optional
            The CSS hue interpolation method in a polar space: the shorter or longer way round the
            wheel, or always up or down in degrees. Defaults to ``"shorter"``.

        Returns
        -------
        Color
            The blended color; alpha is blended linearly and the other channels are weighted by it (premultiplied,
            as CSS does), so a transparent color adds no tint. When either color carries a
            :attr:`source` (a wide-gamut or non-sRGB color), both are mixed from their exact values
            and the result keeps the mixed values in `space`, so nothing is clipped until output.

        Raises
        ------
        ValueError
            If `other` is not a valid color, `space` or `hue` is unknown, or `hue` is not
            ``"shorter"`` in a space without a hue.

        Notes
        -----
        Colors are interpolated premultiplied by alpha, as CSS Color 4 section 12.3 specifies: a half-transparent
        red mixed with opaque blue leans towards the blue, since the red carries half the weight. Opaque colors
        are unaffected. Hues follow CSS Color 4: a grey has no hue to travel from, so it takes the other color's
        hue and only lightness and chroma change.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("red").mix("blue", 0.25).hex
        '#bf0040'
        >>> Color.parse("red").mix("blue", 0.5, space="oklch").hex
        '#ba00c2'
        >>> Color.parse("red").mix("blue", space="hsl", hue="longer").hex
        '#00ff00'
        >>> p3 = Color.parse("color(display-p3 0 1 0)").mix("white", 0.5, space="display-p3")
        >>> p3.to_css("display-p3")
        'color(display-p3 0.5 1 0.5)'
        """
        from .color import Color, as_color

        if other.__class__.__name__ == "VectorColor" or (
                weight.__class__ is not float and weight.__class__ is not int and not isinstance(weight, Real)):
            from ._vector import promote

            return promote(cast("Color", self)).mix(other, weight, space=space, hue=hue)
        other = as_color(other)
        target = color_space(space)
        method = hue.replace("_", "-") if isinstance(hue, str) else hue
        if method not in HUE_METHODS:
            raise ValueError(f"unknown hue method {hue!r}; expected one of {sorted(HUE_METHODS)}")
        if method != "shorter" and target not in HUE_CHANNEL:
            raise ValueError(f"hue={hue!r} needs a space with a hue (hsl, hwb, lch or oklch), not {space!r}")
        alpha = self.a + (other.a - self.a) * weight
        start, end = self.coords(space), other.coords(space)
        hue_at = HUE_CHANNEL.get(target)
        lost_start = target in HUE_CHANNEL and _powerless(target, start)
        lost_end = target in HUE_CHANNEL and _powerless(target, end)
        start, end = _premultiplied(start, self.a, hue_at), _premultiplied(end, other.a, hue_at)
        mixed = _unpremultiplied(_lerp(start, end, weight), alpha, hue_at)
        if target in HUE_CHANNEL:
            index = HUE_CHANNEL[target]
            first, second = start[index], end[index]
            if lost_start and not lost_end:
                first = second
            elif lost_end and not lost_start:
                second = first
            first, second = hue_pair(first, second, method)
            channels = list(mixed)
            channels[index] = (first + (second - first) * weight) % DEGREES
            mixed = (channels[0], channels[1], channels[2])
        if self.source is None and other.source is None:
            r, g, b = (min(max(c, 0.0), 1.0) for c in convert(mixed, target, "srgb"))
            return Color(r, g, b, alpha)
        return Color.from_space(space, mixed, alpha)

    def scale(self, factor: float) -> Color:
        """Multiply the color channels by a factor.

        Alpha is unchanged and channels are clamped to ``0..1``.

        Parameters
        ----------
        factor : float
            Multiplier; above 1 brightens, below 1 darkens.

        Returns
        -------
        Color
            The scaled color.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(0.5, 0.2, 0.1).scale(2).hex
        '#ff6633'
        """
        from .color import Color, clamp

        r, g, b = (clamp(c * factor, 0.0, 1.0) for c in self.rgb)
        return Color(r, g, b, self.a)

    def __add__(self, other: ColorLike) -> Color:
        """Mix evenly with another color (``color + other``)."""
        try:
            return self.mix(other)
        except (TypeError, ValueError):
            return NotImplemented

    def __radd__(self, other: ColorLike) -> Color:
        from .color import as_color

        try:
            return as_color(other).mix(cast("Color", self))
        except (TypeError, ValueError):
            return NotImplemented

    def __mul__(self, factor: float | Color) -> Color:
        """Scale by a number, or multiply channel-wise by another color."""
        from .color import Color

        if isinstance(factor, Color):
            r, g, b, a = (x * y for x, y in zip(self.rgba, factor.rgba, strict=True))
            return Color(r, g, b, a)
        if isinstance(factor, Real):
            return self.scale(float(factor))
        return NotImplemented

    def __rmul__(self, factor: float) -> Color:
        return self.scale(float(factor)) if isinstance(factor, Real) else NotImplemented

    def __truediv__(self, divisor: float) -> Color:
        return self.scale(1.0 / divisor) if isinstance(divisor, Real) else NotImplemented
