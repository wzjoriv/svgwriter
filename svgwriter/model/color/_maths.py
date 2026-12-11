"""
Channel arithmetic, clipping, gamut mapping and compositing of a color; colour arrays override each with numpy.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from numbers import Real
from typing import TYPE_CHECKING, Any, cast

from ._channels import ColorChannels

if TYPE_CHECKING:
    from ...types import ArrayLike, ColorLike, ColorSpaceName
    from .color import Color

__all__ = ["ColorMaths"]

Operation = Callable[[float, float], float]


def _add(a: float, b: float) -> float:
    return a + b


def _subtract(a: float, b: float) -> float:
    return a - b


def _multiply(a: float, b: float) -> float:
    return a * b


def _divide(a: float, b: float) -> float:
    return a / b


class ColorMaths(ColorChannels):
    """Arithmetic and compositing shared by :class:`~svgwriter.model.color.Color` and colour arrays."""

    __slots__ = ()

    def _promoted(self) -> Any:
        from ._vector import promote

        return promote(cast("Color", self))

    def _arithmetic(self, other: Any, operation: Operation, reflected: bool) -> Any:
        from .color import Color, as_color

        if isinstance(other, str):
            other = as_color(other)
        space = cast("ColorSpaceName", self.space)
        mine = self.coords()
        if other.__class__ is float or other.__class__ is int or (isinstance(other, Real) and
                                                                  not isinstance(other, bool)):
            value = float(other)
            theirs: Sequence[float] = (value, value, value)
        elif isinstance(other, Color) and not other.shape:
            theirs = other.coords(space)
        elif isinstance(other, Color) or hasattr(other, "__len__") or hasattr(other, "__array__"):
            return self._promoted()._arithmetic(other, operation, reflected)
        else:
            return NotImplemented
        pairs = zip(theirs, mine, strict=True) if reflected else zip(mine, theirs, strict=True)
        result = [operation(a, b) for a, b in pairs]
        return Color.from_space(space, result, self.a)  # type: ignore[arg-type]

    def __add__(self, other: Any) -> Any:
        """Channel by channel in this color's space: ``color + other``.

        `other` is a color (converted to this space), a number, or an array: one whose last axis
        has 3 entries applies per channel, any other applies per color. Alpha is this color's.

        Examples
        --------
        >>> import svgwriter as svg
        >>> (svg.colors.red + svg.colors.blue).hex, (svg.Color.parse("gray") * 0.5).hex
        ('#ff00ff', '#404040')
        >>> (svg.Color.parse("oklch(0.6 0.1 30)") + [0.1, 0, 0]).to_css("oklch")
        'oklch(0.7 0.1 30)'
        """
        return self._arithmetic(other, _add, False)

    def __radd__(self, other: Any) -> Any:
        return self._arithmetic(other, _add, True)

    def __sub__(self, other: Any) -> Any:
        return self._arithmetic(other, _subtract, False)

    def __rsub__(self, other: Any) -> Any:
        return self._arithmetic(other, _subtract, True)

    def __mul__(self, other: Any) -> Any:
        return self._arithmetic(other, _multiply, False)

    def __rmul__(self, other: Any) -> Any:
        return self._arithmetic(other, _multiply, True)

    def __truediv__(self, other: Any) -> Any:
        return self._arithmetic(other, _divide, False)

    def __rtruediv__(self, other: Any) -> Any:
        return self._arithmetic(other, _divide, True)

    def __neg__(self) -> Any:
        return self._arithmetic(-1.0, _multiply, False)

    def clip(self) -> Any:
        """The channels clamped to this color's space (sRGB ``0..1``, lightness, chroma above 0), hues wrapped.

        Returns
        -------
        Color
            The clamped color, in the same space and with the same alpha.

        Examples
        --------
        >>> import svgwriter as svg
        >>> (svg.colors.white * 1.5).clip().hex, svg.Color.parse("oklch(1.2 -0.1 400)").clip().to_css("oklch")
        ('#ffffff', 'oklch(1 0 40)')
        """
        return self._promoted().clip()

    def to_gamut(self, gamut: ColorSpaceName = "srgb") -> Any:
        """The color brought inside an RGB gamut by the CSS Color 4 algorithm: chroma reduced in OKLCH.

        Parameters
        ----------
        gamut : str, optional
            An RGB space: ``"srgb"``, ``"display-p3"``, ``"a98-rgb"`` or ``"rec2020"``. Defaults to ``"srgb"``.

        Returns
        -------
        Color
            The mapped color in this color's space; colors already inside are unchanged.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p3 = svg.Color.parse("color(display-p3 0 1 0)")
        >>> p3.in_gamut, p3.to_gamut().in_gamut, p3.to_gamut().hex
        (False, True, '#00fb29')
        """
        return self._promoted().to_gamut(gamut)

    def composite(self, backdrop: Any, operator: str = "over", *, k: Sequence[float] = (),
                  opacity: ArrayLike | None = None) -> Any:
        """This color drawn onto *backdrop* with an SVG ``feComposite`` operator, color by color.

        Parameters
        ----------
        backdrop : Color or str
            The color or colors underneath; arrays broadcast.
        operator : {"over", "in", "out", "atop", "xor", "arithmetic"}, optional
            The Porter-Duff operator, as ``feComposite``. Defaults to ``"over"``.
        k : sequence of float, optional
            ``(k1, k2, k3, k4)`` for ``"arithmetic"``. Defaults to ().
        opacity : float or array-like, optional
            Extra opacity for this color, broadcast over the colors. Defaults to None.

        Returns
        -------
        Color
            The result in the backdrop's space, with the composited alpha.

        Raises
        ------
        TypeError
            If `backdrop` is a raw array instead of a color.
        ValueError
            If the operator is unknown or ``arithmetic`` lacks four `k` terms.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.red.with_alpha(0.5).composite("blue").hex
        '#800080'
        >>> svg.colors.red.composite(svg.colors.blue.with_alpha(0.5), "in").hex
        '#ff000080'
        """
        return self._promoted().composite(backdrop, operator, k=k, opacity=opacity)

    def over(self, backdrop: ColorLike | Any, *, opacity: ArrayLike | None = None) -> Any:
        """This color drawn over *backdrop* (source-over), the common case of :meth:`composite`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.white.over("black", opacity=0.25).hex
        '#404040'
        """
        return self.composite(backdrop, "over", opacity=opacity)

    def blend(self, backdrop: ColorLike | Any, mode: str = "normal", *, opacity: ArrayLike | None = None) -> Any:
        """This color blended onto *backdrop* with an SVG ``feBlend`` mode, color by color.

        Parameters
        ----------
        backdrop : Color or str
            The color or colors underneath; arrays broadcast.
        mode : {"normal", "multiply", "screen", "darken", "lighten"}, optional
            The blend mode. Defaults to ``"normal"``.
        opacity : float or array-like, optional
            Extra opacity for this color. Defaults to None.

        Returns
        -------
        Color
            The result in the backdrop's space.

        Raises
        ------
        TypeError
            If `backdrop` is a raw array instead of a color.
        ValueError
            If the mode is unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.parse("#808080").blend("#ff8000", "multiply").hex
        '#804000'
        """
        return self._promoted().composite(backdrop, mode, opacity=opacity)
