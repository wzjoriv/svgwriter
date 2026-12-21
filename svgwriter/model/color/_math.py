"""
Channel arithmetic, clipping, gamut mapping and compositing of a color; color arrays override each with numpy.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from numbers import Real
from typing import TYPE_CHECKING, Any

from ._channels import ColorChannels
from ._vector_math import VectorMath, mixed_spaces

if TYPE_CHECKING:
    from ..._internal._color._icc_output import IccLike
    from ...types import ArrayLike, ColorLike, ColorSpaceName

__all__ = ["ColorMath"]

Operation = Callable[[float, float], float]


def _add(a: float, b: float) -> float:
    return a + b


def _subtract(a: float, b: float) -> float:
    return a - b


def _multiply(a: float, b: float) -> float:
    return a * b


def _divide(a: float, b: float) -> float:
    return a / b


class ColorMath(ColorChannels, VectorMath):
    """Arithmetic and compositing shared by :class:`~svgwriter.model.color.Color` and color arrays."""

    __slots__ = ()

    def _arithmetic(self, other: Any, operation: Operation, reflected: bool) -> Any:
        from .color import Color, as_color

        if self._channels.ndim != 1:
            return VectorMath._arithmetic(self, other, operation, reflected)
        if isinstance(other, str):
            other = as_color(other)
        space = self._space
        mine = self._values()
        if other.__class__ is float or other.__class__ is int or (isinstance(other, Real) and
                                                                  not isinstance(other, bool)):
            value = float(other)
            theirs: Sequence[float] = (value,) * len(mine)
        elif isinstance(other, Color) and other._channels.ndim == 1:
            if other._space != space:
                raise mixed_spaces(operation, other._space, space)
            theirs = other._values()
        elif isinstance(other, Color) or hasattr(other, "__len__") or hasattr(other, "__array__"):
            return VectorMath._arithmetic(self, other, operation, reflected)
        else:
            return NotImplemented
        pairs = zip(theirs, mine, strict=True) if reflected else zip(mine, theirs, strict=True)
        result = [operation(a, b) for a, b in pairs]
        return Color._single(result, self._alpha, space)

    def __add__(self, other: Any) -> Any:
        """Channel by channel in this color's space: ``color + other``.

        `other` is a color in the same space, a number, or an array: one whose last axis has one entry per
        channel applies per channel, any other applies per color. Alpha is this color's. Colors in different
        spaces raise ``TypeError``: convert one first with :meth:`to`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> (svg.colors.red + svg.colors.blue).hex, (svg.Color.from_string("gray") * 0.5).hex
        ('#ff00ff', '#404040')
        >>> (svg.Color.from_string("oklch(0.6 0.1 30)") + [0.1, 0, 0]).to_css("oklch")
        'oklch(0.7 0.1 30)'
        >>> (svg.Color([0, 0, 0, 1], space="cmyk") * 0.5).channels.tolist()
        [0.0, 0.0, 0.0, 0.5]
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

    def clamp(self) -> Any:
        """The channels clamped to this color's space (sRGB ``0..1``, lightness, chroma above 0), hues wrapped.

        Returns
        -------
        Color
            The clamped color, in the same space and with the same alpha.

        Examples
        --------
        >>> import svgwriter as svg
        >>> (svg.colors.white * 1.5).clamp().hex, svg.Color.from_string("oklch(1.2 -0.1 400)").clamp().to_css("oklch")
        ('#ffffff', 'oklch(1 0 40)')
        """
        return VectorMath.clamp(self)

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
        >>> p3 = svg.Color.from_string("color(display-p3 0 1 0)")
        >>> p3.in_gamut, p3.to_gamut().in_gamut, p3.to_gamut().hex
        (False, True, '#00fb29')
        """
        return VectorMath.to_gamut(self, gamut)

    def in_gamut_of(self, gamut: ColorSpaceName | IccLike | Any) -> Any:
        """Whether the color fits an RGB space or a printer's gamut, color by color.

        An RGB space (``"display-p3"``, ``"rec2020"``, ...) is checked exactly, as
        :attr:`in_gamut` checks sRGB. A profile is checked as ``doc.proof(gamut_warning=True)``
        marks pixels: the color goes to the device and back, and it fits when it comes back
        within a just-visible difference in chroma and hue. Lightness is left out, since black
        point compensation maps it, and pure black fits a CMYK press, which prints it as black
        ink only.

        Parameters
        ----------
        gamut : str, bytes, os.PathLike or lcms2.Profile
            An RGB color space name, a name from ``svg.colors.profiles`` (``"coated-cmyk"`` or
            one you registered), a profile file or its bytes, or a loaded ``lcms2.Profile``.

        Returns
        -------
        bool or numpy.ndarray
            One bool for one color, booleans shaped like the colors for an array.

        Raises
        ------
        UnknownNameError
            If a name is neither a color space nor a registered profile.
        ValueError
            If the space is not RGB or the bytes are not a profile.

        See Also
        --------
        in_gamut : The same for sRGB.
        to_gamut : Bring colors inside an RGB gamut.
        svgwriter.Document.out_of_gamut : Every color of a document a profile cannot print.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.gold.in_gamut_of("coated-cmyk"), svg.colors.lime.in_gamut_of("coated-cmyk")
        (True, False)
        >>> svg.Color(["teal", "color(display-p3 0 1 0)"]).in_gamut_of("display-p3").tolist()
        [True, True]
        """
        return VectorMath.in_gamut_of(self, gamut)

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
        return VectorMath.composite(self, backdrop, operator, k=k, opacity=opacity)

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
        >>> svg.Color.from_string("#808080").blend("#ff8000", "multiply").hex
        '#804000'
        """
        return VectorMath.composite(self, backdrop, mode, opacity=opacity)
