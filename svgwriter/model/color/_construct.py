"""
Alternative constructors of a color: from 0..255 channels or HSL.
"""

from __future__ import annotations

import colorsys
from typing import TYPE_CHECKING, cast

from ._constants import CHANNEL_MAX, DEGREES

if TYPE_CHECKING:
    from .color import Color

__all__ = ["ColorConstructors"]


class ColorConstructors:
    """The ``from_*`` classmethods of :class:`~svgwriter.model.color.Color`."""

    __slots__ = ()

    @classmethod
    def from_uint8(cls, r: int, g: int, b: int, a: int = CHANNEL_MAX) -> Color:
        """Build a color from ``0..255`` channels.

        Parameters
        ----------
        r, g, b : int
            Red, green and blue; clamped to ``0..255``.
        a : int, optional
            Alpha; clamped to ``0..255``. Defaults to 255 (opaque).

        Returns
        -------
        Color
            The color with channels scaled to ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_uint8(255, 0, 0).hex
        '#ff0000'
        """
        red, green, blue, alpha = (min(max(int(c), 0), CHANNEL_MAX) / CHANNEL_MAX for c in (r, g, b, a))
        return cast("type[Color]", cls)(red, green, blue, alpha)

    @classmethod
    def from_hsl(cls, hue: float, saturation: float, lightness: float, alpha: float = 1.0) -> Color:
        """Build a color from hue, saturation and lightness.

        Parameters
        ----------
        hue : float
            Hue in degrees; wrapped into ``0..360``.
        saturation, lightness : float
            Saturation and lightness in ``0..1``.
        alpha : float, optional
            Opacity in ``0..1``. Defaults to 1.0.

        Returns
        -------
        Color
            The corresponding sRGB color.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_hsl(240, 1, 0.5).hex
        '#0000ff'
        """
        r, g, b = colorsys.hls_to_rgb((hue % DEGREES) / DEGREES, lightness, saturation)
        return cast("type[Color]", cls)(r, g, b, alpha)

