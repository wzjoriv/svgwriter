"""
Tonal adjustments: tints and shades, posterizing, sepia and gamma.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..._internal._numbers import clamp01
from ..._internal._typing import Opacity
from ._channels import ColorChannels
from ._constants import IDENTITY, MIN_POSTERIZE_STEPS, SEPIA
from ._space import css_space
from ._space_info import SPACE_INFO
from ._spaces import convert

if TYPE_CHECKING:
    from ...types import ColorSpaceName
    from .color import Color

__all__ = ["ColorTones"]


class ColorTones(ColorChannels):
    """Tints, shades and tone curves shared by :class:`~vecscript.model.color.Color`."""

    __slots__ = ()

    def _per_channel(self, space: str, change: Callable[[tuple[float, float, float]], tuple[float, float, float]]) -> Color:
        """Apply *change* to the red, green and blue values in an RGB *space*, then return to clipped sRGB."""
        from .color import Color

        target = css_space(space)
        if SPACE_INFO[target].names[0][0] != "r":
            raise ValueError(f"this tone works on red, green and blue values; {space!r} is not an RGB space "
                             f"(use srgb, srgb-linear, display-p3, a98-rgb, rec2020 or a -linear variant)")
        if str(target) == "srgb":
            values = self.rgb
        else:
            values = convert(self.rgb, "srgb", str(target))
        r, g, b = (clamp01(c) for c in convert(change(values), str(target), "srgb"))
        return Color(r, g, b, self.a)

    def tint(self, amount: Opacity, *, space: ColorSpaceName = "oklab") -> Color:
        """Mix with white in a chosen space, OKLab by default.

        Parameters
        ----------
        amount : float
            Share of white, from 0 (unchanged) to 1 (white).
        space : str, optional
            Where to mix, any name :meth:`~vecscript.model.color.Color.mix` accepts. Defaults to ``"oklab"``.

        Returns
        -------
        Color
            The lighter color, with the same alpha.

        See Also
        --------
        shade : Mix with black instead.
        mix : Mix with any color in any space.

        Notes
        -----
        White and black sit on OKLab's neutral axis, so the straight line to either keeps the OKLab
        hue exactly while lightness changes in perceptually even steps; mixing in sRGB drifts the
        hue (blue turns purple on the way to white).

        Examples
        --------
        >>> from vecscript.model.color import Color
        >>> Color.from_string("#0f766e").tint(0.5).hex
        '#91b9b4'
        >>> Color.from_string("blue").tint(0).hex
        '#0000ff'
        >>> Color.from_string("blue").tint(0.5, space="srgb").hex
        '#8080ff'
        """
        from .color import Color

        return self.mix(Color(1.0, 1.0, 1.0, self.a), amount, space=space)  # type: ignore[attr-defined, no-any-return]

    def shade(self, amount: Opacity, *, space: ColorSpaceName = "oklab") -> Color:
        """Mix with black in a chosen space, OKLab by default.

        Parameters
        ----------
        amount : float
            Share of black, from 0 (unchanged) to 1 (black).
        space : str, optional
            Where to mix, any name :meth:`~vecscript.model.color.Color.mix` accepts. Defaults to ``"oklab"``.

        Returns
        -------
        Color
            The darker color, with the same alpha.

        See Also
        --------
        tint : Mix with white instead; its notes explain the choice of OKLab.

        Examples
        --------
        >>> from vecscript.model.color import Color
        >>> Color.from_string("#0f766e").shade(0.5).hex
        '#022926'
        >>> Color.from_string("#0f766e").shade(0.5, space="srgb").hex
        '#083b37'
        """
        from .color import Color

        return self.mix(Color(0.0, 0.0, 0.0, self.a), amount, space=space)  # type: ignore[attr-defined, no-any-return]

    def posterize(self, levels: int, *, space: ColorSpaceName = "srgb") -> Color:
        """Round every channel to one of `levels` evenly spaced values.

        Parameters
        ----------
        levels : int
            Levels per channel, at least 2; 2 leaves only 0 and 1.
        space : str, optional
            The RGB space whose channels are rounded: ``"srgb"``, ``"srgb-linear"``, ``"display-p3"``,
            ``"a98-rgb"``, ``"rec2020"`` or a ``-linear`` variant. Defaults to ``"srgb"``.

        Returns
        -------
        Color
            The quantized color; alpha is unchanged.

        Raises
        ------
        ValueError
            If `levels` is below 2, or `space` is not an RGB space.

        Examples
        --------
        >>> from vecscript.model.color import Color
        >>> Color.from_string("#5a9ad0").posterize(2).hex
        '#00ffff'
        >>> Color.from_string("#5a9ad0").posterize(5).hex
        '#4080bf'
        >>> Color.from_string("#5a9ad0").posterize(2, space="srgb-linear").hex
        '#0000ff'
        """
        if levels < MIN_POSTERIZE_STEPS:
            raise ValueError(f"posterize needs at least {MIN_POSTERIZE_STEPS} levels, got {levels}")
        top = levels - 1
        return self._per_channel(space, lambda v: (round(v[0] * top) / top, round(v[1] * top) / top,
                                                   round(v[2] * top) / top))

    def sepia(self, amount: Opacity = 1.0, *, space: ColorSpaceName = "srgb") -> Color:
        """Tone the color brown like an old photograph, as the CSS ``sepia()`` filter does.

        Parameters
        ----------
        amount : float, optional
            Strength from 0 (unchanged) to 1 (full sepia). Defaults to 1.0.
        space : str, optional
            The RGB space the sepia matrix works in, as for :meth:`posterize`; ``"srgb-linear"`` is what an
            SVG filter does with its default ``linearRGB``. Defaults to ``"srgb"``.

        Returns
        -------
        Color
            The toned sRGB color, clipped to the gamut; alpha is unchanged.

        Raises
        ------
        ValueError
            If `space` is not an RGB space.

        Examples
        --------
        >>> from vecscript.model.color import Color
        >>> Color.from_string("#3366cc").sepia().hex
        '#897a5f'
        >>> Color.from_string("#3366cc").sepia(0).hex
        '#3366cc'
        >>> Color.from_string("#3366cc").sepia(space="srgb-linear").hex
        '#847d6f'
        """
        rows = [[i + (s - i) * amount for i, s in zip(ident, sep, strict=True)]
                for ident, sep in zip(IDENTITY, SEPIA, strict=True)]
        return self._per_channel(space, lambda v: tuple(  # type: ignore[arg-type, return-value]
            sum(m * c for m, c in zip(row, v, strict=True)) for row in rows))

    def gamma(self, exponent: float, *, space: ColorSpaceName = "srgb") -> Color:
        """Raise every channel to a power, as an SVG ``feFuncX type="gamma"`` does.

        Parameters
        ----------
        exponent : float
            The power, above 0: above 1 darkens the mid-tones, below 1 lightens them; black and
            white stay put.
        space : str, optional
            The RGB space whose channels are raised, as for :meth:`posterize`. Defaults to ``"srgb"``.

        Returns
        -------
        Color
            The adjusted color; alpha is unchanged.

        Raises
        ------
        ValueError
            If `exponent` is not above 0, or `space` is not an RGB space.

        Examples
        --------
        >>> from vecscript.model.color import Color
        >>> Color(0.5, 0.5, 0.5).gamma(2).hex
        '#404040'
        >>> Color(0.25, 0.25, 0.25).gamma(0.5).hex
        '#808080'
        >>> Color(0.5, 0.5, 0.5).gamma(2, space="srgb-linear").hex
        '#3c3c3c'
        """
        if exponent <= 0:
            raise ValueError(f"the gamma exponent must be above 0, got {exponent}")
        return self._per_channel(space, lambda v: (max(v[0], 0.0) ** exponent, max(v[1], 0.0) ** exponent,
                                                   max(v[2], 0.0) ** exponent))
