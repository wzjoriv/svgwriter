"""
Channel views of a color: tuples, hex, HSL and luminance.
"""

from __future__ import annotations

import colorsys
from dataclasses import replace
from typing import TYPE_CHECKING, Any, ClassVar

from ._constants import (
    CHANNEL_MAX,
    COORD_TOLERANCE,
    DEGREES,
    LUMA_WEIGHTS,
    SRGB_GAMMA,
    SRGB_LINEAR_SLOPE,
    SRGB_OFFSET,
    SRGB_THRESHOLD,
)
from ._spaces import Triple, color_space, convert

if TYPE_CHECKING:
    from dataclasses import Field

    from typing_extensions import Self

    from ...types import ColorSpaceName

__all__ = ["ColorChannels", "Source"]

Source = tuple[str, Triple]
"""A colour space name and the three channels a color was given in."""


class ColorChannels:
    """Read-only channel views shared by :class:`~svgwriter.model.color.Color`."""

    r: float
    g: float
    b: float
    a: float
    icc: str | None
    name: str | None
    source: Source | None
    shape: ClassVar[tuple[int, ...]] = ()
    """The leading shape: ``()`` for one colour, one entry per axis for a colour array."""
    if TYPE_CHECKING:
        __dataclass_fields__: ClassVar[dict[str, Field[Any]]]

    ndim: ClassVar[int] = 0
    """Number of leading axes: 0 for one colour."""
    size: ClassVar[int] = 1
    """Number of colours."""

    @property
    def channels(self) -> Any:
        """The channels in :attr:`space` as a float array of shape ``shape + (3,)``, without alpha.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.parse("red").channels.tolist(), svg.Color([[0, 0, 1], [1, 1, 1]]).channels.shape
        ([1.0, 0.0, 0.0], (2, 3))
        """
        import numpy as np

        return np.array(self.coords(), dtype=float)

    @property
    def alpha(self) -> Any:
        """Opacity: the float :attr:`a` for one colour; for a colour array None (opaque), a float or an array
        that broadcasts against :attr:`shape`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.parse("#ff000080").alpha, svg.Color([[1, 0, 0]] * 2).alpha
        (0.5019607843137255, None)
        """
        return self.a

    @property
    def has_alpha(self) -> bool:
        """Whether any colour is translucent (one colour) or alpha was given (a colour array).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.parse("red").has_alpha, svg.Color([0, 0, 0], alpha=[0.5, 1]).has_alpha
        (False, True)
        """
        return self.a != 1.0

    def to(self, space: ColorSpaceName) -> Any:
        """The same colour or colours held in another space, unclipped.

        Parameters
        ----------
        space : str
            A CSS colour space name, as for :meth:`coords`.

        Returns
        -------
        Color
            The colour with :attr:`space` set to `space`; for an array, the channels converted.

        Raises
        ------
        ValueError
            If `space` is unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> red = svg.Color.parse("red").to("oklch")
        >>> red.space, red.hex
        ('oklch', '#ff0000')
        >>> svg.Color([[1, 1, 1], [0, 0, 0]]).to("lab").channels[:, 0].round(2).tolist()
        [100.0, 0.0]
        """
        from .color import Color

        return Color.from_space(space, self.coords(space), self.a)

    @property
    def space(self) -> str:
        """The colour space the color was given in: ``"srgb"``, or the space kept from CSS text or a mix.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("red").space, Color.parse("oklch(0.7 0.3 145)").space
        ('srgb', 'oklch')
        """
        return "srgb" if self.source is None else self.source[0]

    def coords(self, space: ColorSpaceName | None = None) -> Triple:
        """The three channels in a colour space, unclipped.

        Parameters
        ----------
        space : str, optional
            A CSS ``color-mix()`` space name (``-`` or ``_``): ``"srgb"``, ``"srgb-linear"``,
            ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``, ``"xyz"`` (``"xyz-d65"``), ``"xyz-d50"``,
            ``"lab"``, ``"lch"``, ``"oklab"``, ``"oklch"``, ``"hsl"`` or ``"hwb"``. Defaults to None,
            the color's own :attr:`space`.

        Returns
        -------
        tuple of float
            The channels, converted from the values the color was given in, so colors outside the
            sRGB gamut keep their real values. Lab and LCH use a D50 white with L in ``0..100``;
            hues are in degrees.

        Raises
        ------
        ValueError
            If `space` is unknown.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> [round(c, 4) for c in Color.parse("red").coords("display-p3")]
        [0.9175, 0.2003, 0.1386]
        >>> Color.parse("color(display-p3 1 0 0)").coords()
        (1.0, 0.0, 0.0)
        >>> [round(c, 3) for c in Color.parse("color(display-p3 1 0 0)").coords("srgb")]
        [1.093, -0.227, -0.15]
        """
        own, values = self.source or ("srgb", self.rgb)
        target = own if space is None else color_space(space)
        return values if target == own else convert(values, own, target)

    @property
    def in_gamut(self) -> bool:
        """Whether the color fits the sRGB gamut, so its sRGB output is exact rather than clipped.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("teal").in_gamut, Color.parse("color(display-p3 0 1 0)").in_gamut
        (True, False)
        """
        return all(-COORD_TOLERANCE <= c <= 1 + COORD_TOLERANCE for c in self.coords("srgb"))

    @property
    def rgb(self) -> tuple[float, float, float]:
        """The red, green and blue channels as floats in ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).rgb
        (1, 0.5, 0)
        """
        return (self.r, self.g, self.b)

    @property
    def rgba(self) -> tuple[float, float, float, float]:
        """The red, green, blue and alpha channels as floats in ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).rgba
        (1, 0.5, 0, 1.0)
        """
        return (self.r, self.g, self.b, self.a)

    @property
    def uint8(self) -> tuple[int, int, int, int]:
        """RGBA as ``0..255`` integers.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).uint8
        (255, 128, 0, 255)
        """
        return tuple(round(c * CHANNEL_MAX) for c in self.rgba)  # type: ignore[return-value]

    @property
    def hex(self) -> str:
        """The hex form: ``#rrggbb``, or ``#rrggbbaa`` when translucent.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).hex
        '#ff8000'
        >>> Color(1, 0, 0, 0.5).hex
        '#ff000080'
        """
        r, g, b, a = self.uint8
        return f"#{r:02x}{g:02x}{b:02x}" + (f"{a:02x}" if a < CHANNEL_MAX else "")

    @property
    def hsl(self) -> tuple[float, float, float]:
        """Hue in degrees, saturation and lightness in ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("blue").hsl
        (240.0, 1.0, 0.5)
        """
        h, light, s = colorsys.rgb_to_hls(*self.rgb)
        return (h * DEGREES, s, light)

    @property
    def opaque(self) -> Self:
        """This color with alpha 1.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0, 0, 0.5).opaque.a
        1.0
        """
        return self if self.a == 1.0 else replace(self, a=1.0, name=None)

    @property
    def luminance(self) -> float:
        """Relative luminance per WCAG, from 0 (black) to 1 (white).

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.parse("black").luminance
        0.0
        >>> round(Color.parse("white").luminance, 6)
        1.0
        """

        def linear(v: float) -> float:
            if v <= SRGB_THRESHOLD:
                return v / SRGB_LINEAR_SLOPE
            return ((v + SRGB_OFFSET) / (1 + SRGB_OFFSET)) ** SRGB_GAMMA

        return sum(w * linear(c) for w, c in zip(LUMA_WEIGHTS, self.rgb, strict=True))
