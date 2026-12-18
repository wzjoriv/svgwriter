"""
Color text: SVG 1.1 values, ICC specifications and CSS Color 4 in any space.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from ..._internal._constants import DEFAULT_PRECISION
from ..._internal._numbers import format_number
from ._channels import ColorChannels
from ._constants import CSS_FUNCTIONS, DEGREES
from ._space import SRGB
from ._spaces import REGISTERED, color_space
from ._svg_text import device_text

if TYPE_CHECKING:
    from ...types import ColorSpaceName
    from .color import Color

__all__ = ["ColorText"]


class ColorText(ColorChannels):
    """SVG and CSS text shared by :class:`~svgwriter.model.color.Color`."""

    __slots__ = ()

    def to_css(self, space: ColorSpaceName | None = None, precision: int = DEFAULT_PRECISION) -> str:
        """Return CSS text for the color in its own space or a chosen one.

        Parameters
        ----------
        space : str, optional
            A CSS ``color-mix()`` space name (``-`` or ``_``). ``"srgb"`` writes the name or hex when opaque and ``rgba(...)`` otherwise, clipped to the
            sRGB gamut. ``"hsl"`` and ``"hwb"`` write those sRGB functions. ``"lab"``, ``"lch"``,
            ``"oklab"`` and ``"oklch"`` write their own functions and ``"srgb-linear"``,
            ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``, ``"xyz"``, ``"xyz-d65"`` and ``"xyz-d50"`` write
            ``color(<space> ...)``; these keep colours outside the sRGB gamut. A space registered in
            ``svg.registry.color_space`` writes its ``css`` fallback (``"oklch"`` unless it names another). Defaults to None, the
            colour's own :attr:`space`: a ``"cmyk"`` colour writes ``device-cmyk(...)`` and a profile colour
            its sRGB fallback and ``icc-color(name, ...)``, as :meth:`svg_value` does.
        precision : int, optional
            Decimals of each channel. Defaults to the library default precision.

        Returns
        -------
        str
            The CSS color; a translucent color ends with ``/ alpha`` in every space but ``"srgb"``.

        Raises
        ------
        ValueError
            If `space` is unknown.

        See Also
        --------
        to : The colour in another space, with its channels.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("red").to_css()
        'red'
        >>> Color.from_string("oklch(0.7 0.1 30)").to_css()
        'oklch(0.7 0.1 30)'
        >>> Color("device-cmyk(0 60% 90% 0 / 0.5)").to_css()
        'device-cmyk(0 0.6 0.9 0 / 0.5)'
        >>> Color(1, 0, 0, 0.5).to_css()
        'rgba(255, 0, 0, 0.5)'
        >>> Color.from_string("red").to_css("oklch", precision=2)
        'oklch(0.63 0.26 29.23)'
        >>> Color.from_string("color(display-p3 1 0 0)").to_css("display-p3")
        'color(display-p3 1 0 0)'
        >>> Color.from_string("blue").with_alpha(0.5).to_css("hsl")
        'hsl(240 100% 50% / 0.5)'
        """
        if space is None and self._space.device:
            device = device_text(cast("Color", self), precision)
            if self._space.profile is not None:
                return f"{self.hex[:7]} {device}"
            alpha = "" if self._alpha is None else f" / {format_number(self._alpha, precision)}"
            return f"{device[:-1]}{alpha})"  # type: ignore[index]
        space = space or str(self._space)  # type: ignore[assignment]
        target = color_space(str(space))
        if target in REGISTERED:
            space = target = REGISTERED[target].css
        name = str(space).replace("_", "-")
        if target == "srgb":
            if self.a == 1.0:
                return self.name or self.hex
            r, g, b, _ = self.uint8
            return f"rgba({r}, {g}, {b}, {format_number(self.a, precision)})"
        alpha = "" if self.a == 1.0 else f" / {format_number(self.a, precision)}"
        if target in ("hsl", "hwb"):
            hue, saturation, lightness = self.hsl
            second, third = (saturation, lightness) if target == "hsl" else (min(self.rgb), 1 - max(self.rgb))
            values = [format_number(hue % DEGREES, precision),
                      *(f"{format_number(c * 100, precision)}%" for c in (second, third))]
            return f"{target}({' '.join(values)}{alpha})"
        channels = " ".join(format_number(c, precision) for c in self._values(space))
        if target in CSS_FUNCTIONS:
            return f"{target}({channels}{alpha})"
        return f"color({name} {channels}{alpha})"

    def svg_value(self, precision: int = DEFAULT_PRECISION, *, plain: bool = False,
                  profiles: Mapping[bytes, str] | None = None) -> str:
        """Return SVG 1.1 color text.

        The name or ``#rrggbb`` of the sRGB view is written; alpha is not part of the text and is emitted
        separately as an opacity attribute. An ink colour follows it with ``device-cmyk(c m y k)`` and a profile
        colour with ``icc-color(name, ...)``. A saved document writes the fallback in the paint and this text in
        ``svgwriter:<paint>-ink``, since browsers paint the combined text black.

        Parameters
        ----------
        precision : int, optional
            Decimals of ink and profile channels. Defaults to the library default precision.
        plain : bool, optional
            Write the sRGB fallback alone. Defaults to False.
        profiles : Mapping[bytes, str], optional
            A document's own name for each profile, by profile key; other profiles get a name made from their
            description.

        Returns
        -------
        str
            The color text, followed by any device or ICC specification.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0, 0, 0.5).svg_value()
        '#ff0000'
        >>> Color([0, 0.6, 0.9, 0], space="cmyk").svg_value()
        '#e57e22 device-cmyk(0 0.6 0.9 0)'
        """
        if self._name and self._alpha is None:
            text = self._name
        else:
            text = self.hex[:7]
        if plain:
            return text
        device = device_text(cast("Color", self), precision, profiles) if self._space.device else None
        if device is not None:
            return f"{text} {device}"
        return f"{text} {self._icc}" if self._icc else text

    def __repr__(self) -> str:
        from .color import parse_color as _parse

        if self._channels.ndim != 1:
            return f"Color(shape={self.shape}, space={str(self._space)!r}, alpha={self.has_alpha})"
        if self._space is SRGB and self._alpha is None and (self._name or _parse(self.hex) == self):
            return f"Color({self._name or self.hex!r})"
        values = self._channels.tolist()
        if self._space is SRGB and all(0.0 <= v <= 1.0 for v in values):
            return f"Color({', '.join(map(repr, [*values, *([] if self._alpha is None else [self._alpha])]))})"
        alpha = "" if self._alpha is None else f", alpha={self._alpha!r}"
        return f"Color({values!r}, space={str(self._space)!r}{alpha})".replace("'", '"')

    def __str__(self) -> str:
        return self.to_css()
