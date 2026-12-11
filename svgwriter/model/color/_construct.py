"""
Alternative constructors of a color: from 0..255 channels, any colour space, or HSL.
"""

from __future__ import annotations

import colorsys
from collections.abc import Sequence
from typing import TYPE_CHECKING, cast

from ._constants import CHANNEL_MAX, DEGREES
from ._spaces import Triple, color_space, convert

if TYPE_CHECKING:
    from ...types import ColorSpaceName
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
    def from_space(cls, space: ColorSpaceName, coords: Sequence[float], alpha: float = 1.0) -> Color:
        """Build a color from channels in any colour space, keeping them exactly.

        Parameters
        ----------
        space : str
            A CSS ``color-mix()`` space name (``-`` or ``_``): ``"srgb"``, ``"srgb-linear"``,
            ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``, ``"xyz"`` (``"xyz-d65"``), ``"xyz-d50"``,
            ``"lab"``, ``"lch"``, ``"oklab"``, ``"oklch"``, ``"hsl"`` or ``"hwb"``.
        coords : sequence of float
            The three channels in `space`; any values, even outside the sRGB gamut.
        alpha : float, optional
            Opacity in ``0..1``. Defaults to 1.0.

        Returns
        -------
        Color
            The color: ``r``, ``g`` and ``b`` hold its sRGB value clipped to the gamut and
            :attr:`source` keeps `space` and `coords` (None for an in-gamut sRGB color).

        Raises
        ------
        ValueError
            If `space` is unknown or `alpha` is outside ``0..1``.

        See Also
        --------
        coords : Read the channels back in any space.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> p3 = Color.from_space("display-p3", (0, 1, 0))
        >>> p3.hex, p3.space, p3.in_gamut
        ('#00ff00', 'display-p3', False)
        >>> Color.from_space("oklch", (0.628, 0.2577, 29.23)).hex
        '#ff0000'
        """
        name = color_space(space)
        values: Triple = (float(coords[0]), float(coords[1]), float(coords[2]))
        r, g, b = (min(max(c, 0.0), 1.0) for c in convert(values, name, "srgb"))
        exact = name == "srgb" and (r, g, b) == values
        return cast("type[Color]", cls)(r, g, b, alpha, source=None if exact else (name, values))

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

