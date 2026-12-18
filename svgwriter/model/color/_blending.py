"""
Color arithmetic: alpha, lightness, mixing and scaling.
"""

from __future__ import annotations

from collections.abc import Sequence
from numbers import Real
from typing import TYPE_CHECKING, cast

from ..._internal._typing import Opacity
from ._channels import ColorChannels
from ._constants import DEGREES, HUE_METHODS
from ._space import css_space
from ._space_info import SPACE_INFO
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

    __slots__ = ()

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
        >>> Color.from_string("red").with_alpha(0.5).a
        0.5
        """
        from ._vector import checked_alpha, vector

        if self._channels.ndim != 1 or not isinstance(alpha, Real):
            return cast("Self", vector(self._channels.copy(), checked_alpha(alpha, self.shape), self._space))
        if not 0.0 <= alpha <= 1.0:
            raise ValueError(f"alpha={alpha} is outside 0..1")
        name = self._name if alpha == 1 else None
        return type(self)._single(self._channels, float(alpha), self._space, name, self._icc)  # type: ignore[attr-defined, no-any-return]

    def lighten(self, amount: Opacity) -> Color:
        """Raise lightness by an amount: HSL lightness for CSS colours, Oklab lightness for ink and profile colours.

        Parameters
        ----------
        amount : float or array-like
            Change in lightness on a ``0..1`` scale; negative darkens. The result is clamped.

        Returns
        -------
        Color
            The adjusted color. A CMYK or profile colour stays in its space; one with black ink only changes its
            black ink by `amount` instead, so it stays on the black plate.

        See Also
        --------
        darken : Lower lightness instead.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(0.5, 0.5, 0.5).lighten(0.2).hex
        '#b2b2b2'
        >>> Color([0, 0, 0, 0.8], space="cmyk").lighten(0.3).channels.round(2).tolist()
        [0.0, 0.0, 0.0, 0.5]
        """
        from .color import Color, clamp

        if self._space.device:
            from ._perceptual import device_lighten

            return device_lighten(cast("Color", self), amount)
        if self._channels.ndim != 1 or (amount.__class__ is not float and amount.__class__ is not int
                                        and not isinstance(amount, Real)):
            from ._vector import lighten

            return lighten(cast("Color", self), amount)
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

    def mix(self, other: ColorLike, weight: Opacity = 0.5, *, space: ColorSpaceName | None = None,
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
            Defaults to None: ``"srgb"``, or ``"oklab"`` for a CMYK or profile colour.
        hue : {"shorter", "longer", "increasing", "decreasing"}, optional
            The CSS hue interpolation method in a polar space: the shorter or longer way round the
            wheel, or always up or down in degrees. Defaults to ``"shorter"``.

        Returns
        -------
        Color
            The blended color; alpha is blended linearly and the other channels are weighted by it (premultiplied,
            as CSS does), so a transparent color adds no tint. When either color is in a
            space other than sRGB, both are mixed from their exact values and the result keeps the mixed values in
            `space`, so nothing is clipped until output. A CMYK or profile colour comes back in its own space,
            `other` converted into that space first; two colours with black ink only blend their inks linearly,
            so the mix stays on the black plate.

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
        >>> Color.from_string("red").mix("blue", 0.25).hex
        '#bf0040'
        >>> Color.from_string("red").mix("blue", 0.5, space="oklch").hex
        '#ba00c2'
        >>> Color.from_string("red").mix("blue", space="hsl", hue="longer").hex
        '#00ff00'
        >>> p3 = Color.from_string("color(display-p3 0 1 0)").mix("white", 0.5, space="display-p3")
        >>> p3.to_css("display-p3")
        'color(display-p3 0.5 1 0.5)'
        """
        from .color import Color, as_color

        if self._space.device:
            from ._perceptual import device_mix

            return device_mix(cast("Color", self), other, weight, space or "oklab", hue)
        space = space or "srgb"
        if other.__class__.__name__ == "ndarray":
            raise TypeError("raw arrays are not colors; wrap them as svg.Color(array, space=\"srgb\")")
        if (self._channels.ndim != 1 or (isinstance(other, Color) and other._channels.ndim != 1)
                or (weight.__class__ is not float and weight.__class__ is not int and not isinstance(weight, Real))):
            from ._vector import mix

            return mix(cast("Color", self), other, weight, space, hue)
        other = as_color(other)
        target = color_space(space)
        method = hue.replace("_", "-") if isinstance(hue, str) else hue
        if method not in HUE_METHODS:
            raise ValueError(f"unknown hue method {hue!r}; expected one of {sorted(HUE_METHODS)}")
        hue_at = SPACE_INFO[target].hue
        if method != "shorter" and hue_at is None:
            raise ValueError(f"hue={hue!r} needs a space with a hue (hsl, hwb, lch or oklch), not {space!r}")
        alpha = self.a + (other.a - self.a) * weight
        start, end = self._values(space), other._values(space)
        lost_start = hue_at is not None and _powerless(target, start)
        lost_end = hue_at is not None and _powerless(target, end)
        start, end = _premultiplied(start, self.a, hue_at), _premultiplied(end, other.a, hue_at)
        mixed = _unpremultiplied(_lerp(start, end, weight), alpha, hue_at)
        if hue_at is not None:
            index = hue_at
            first, second = start[index], end[index]
            if lost_start and not lost_end:
                first = second
            elif lost_end and not lost_start:
                second = first
            first, second = hue_pair(first, second, method)
            channels = list(mixed)
            channels[index] = (first + (second - first) * weight) % DEGREES
            mixed = (channels[0], channels[1], channels[2])
        if self._space == "srgb" and other._space == "srgb":
            r, g, b = (min(max(c, 0.0), 1.0) for c in convert(mixed, target, "srgb"))
            return Color(r, g, b, alpha)
        return Color._single(mixed, alpha, css_space(space))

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
