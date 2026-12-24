"""
RGBA colors with channels in ``0..1`` and the SVG/CSS color syntaxes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal, overload

from ..._internal._lazy import lazy_numpy
from ..._internal._messages import UnknownValueError
from ..._internal._pictured import Pictured, color_swatch
from ..._internal._typing import N
from ._adjust import ColorAdjustments
from ._blending import ColorBlending
from ._constants import (
    DEVICE_CMYK,
    EQUAL_DECIMALS,
    FUNCTION_RE,
    HEX_LONG,
    HEX_SHORT,
    ICC_FUNCTION,
    ICC_RE,
    SYSTEM_COLORS,
)
from ._construct import ColorConstructors
from ._css import ColorText
from ._difference import ColorDifference
from ._math import ColorMath
from ._named import NAMED_COLORS, standard_name
from ._parsing import color_function, icc_parts, profiled_color
from ._space import SRGB, ColorSpace, space_of
from ._tones import ColorTones
from ._vector import ColorArrays, equal, install
from ._vector_shapes import VectorShapes

if TYPE_CHECKING:
    import numpy as np
    import numpy.typing as npt

    from ...types import AlphaLike, ArrayLike, ColorLike, ColorSpaceName, ProfileLike
else:
    np = lazy_numpy(globals())

__all__ = ["Color", "as_color", "clamp", "parse_color"]


def clamp(value: N, low: N, high: N) -> N:
    """Clamp a value into a range.

    Parameters
    ----------
    value : int or float
        The value to clamp.
    low, high : int or float
        Lower and upper bounds, inclusive.

    Returns
    -------
    int or float
        `low` if `value` is below it, `high` if above, otherwise `value`.

    Examples
    --------
    >>> from svgwriter.model.color import clamp
    >>> clamp(5, 0, 1)
    1
    >>> clamp(-0.5, 0.0, 1.0)
    0.0
    """
    return max(low, min(high, value))


class Color(ColorConstructors, ColorMath, ColorText, ColorBlending, ColorAdjustments, ColorTones, ColorDifference,
            Pictured, ColorArrays, VectorShapes):
    """A color, or many at once: channels in one color space with straight alpha kept apart.

    ``Color(r, g, b, a=1.0)`` is one sRGB color, every channel in ``0..1``. ``Color(values, space="srgb", *,
    profile=None, profiles=None, alpha=None)`` (a single argument, or values and a space name) takes the general
    form: `values` is color text, a ``Color``, a list of colors, a dict of channels by name (missing ones 0),
    or channels of shape ``(..., C)`` in `space` (``(..., C + 1)`` with alpha last): ``C`` is 3 for the CSS
    spaces, in the units of :func:`~svgwriter.colors.convert_array`, 4 ink amounts ``0..1`` for ``"cmyk"``, and
    one per channel of `profile`. Leading shape ``()`` is one color. Four positional numbers are always RGBA.

    Parameters
    ----------
    r, g, b : float
        Red, green and blue in ``0..1``.
    a : float, optional
        Alpha (opacity) in ``0..1``; 1 is opaque. Defaults to 1.0.
    space : str, optional
        The color space of `values` in the general form: a CSS space or ``"cmyk"`` (ink amounts previewed
        through the built-in Coated CMYK press). Defaults to None, sRGB or the space of `profile`.
    profile : bytes or path or lcms2.Profile, optional
        An ICC profile whose device values `values` are, named by its inks; with `space` too, the two must agree.
        Defaults to None.
    profiles : mapping of str to profile, optional
        Profiles by name, so color text ending in ``icc-color(name, ...)`` gives that profile's channels.
        Defaults to None.
    alpha : float or array-like, optional
        Opacity in the general form. Defaults to None (opaque).

    Raises
    ------
    ValueError
        If any channel is outside ``0..1``; for the general form, if the last axis is not 3 or 4, a value is
        not finite, or alpha leaves ``0..1``, does not broadcast or is given twice.

    See Also
    --------
    as_color : Coerce names, tuples and colors into a `Color`.
    parse_color : Parse CSS color text.

    Notes
    -----
    Everything that takes a color also takes a :data:`~svgwriter.types.ColorLike`: a name or
    CSS string, a ``Color``, or a 3/4-tuple of floats in ``0..1`` (as in
    matplotlib). Use :meth:`from_uint8` for ``0..255`` values.

    A color keeps the channels of its own :attr:`space`, unclipped: :attr:`channels` is the truth, and
    ``oklch(...)`` or ``color(display-p3 ...)`` text keeps exactly what it says. :attr:`r`, :attr:`g`, :attr:`b`,
    :attr:`rgb`, :attr:`hex` and SVG output are an sRGB view for display, clipped to its gamut and worked out
    once per single color. ``+ - * /`` act on the channels in the color's own space (:meth:`mix` and
    :meth:`scale` blend and scale). ``==`` and ``hash`` compare the space, the channels (to 9 decimals) and alpha,
    so a color and the same color converted to another space differ. Iterating one color, or ``np.asarray``
    of it, gives its channels, then alpha only when it is set. SVG 1.1 has no alpha in colors, so a translucent
    ``fill``/``stroke``/``stop-color``/``flood-color`` also writes the matching ``*-opacity`` attribute.

    A color array has a :attr:`shape` (the leading axes), :attr:`channels` and :attr:`alpha` kept
    apart, as image pixels are, so ``alpha=0.5`` stays one float however many colors there are.
    :meth:`to`, :meth:`lighten`, :meth:`darken` and :meth:`mix` are vectorized and give what the
    single-color methods give color by color; the other adjustments and measures run color by
    color. Indexing, ``len`` and iteration follow numpy over the leading axes, and an index that
    reaches one color returns a single color. ``==`` compares color by color into a bool array.
    Attributes (``fill=``), themes and text output need one color; batches take color arrays.
    A single color is immutable; an array can be written in place.

    Examples
    --------
    >>> from svgwriter.model.color import Color
    >>> Color(1, 0.5, 0).hex
    '#ff8000'
    >>> Color.from_string("#f80").uint8
    (255, 136, 0, 255)
    >>> Color.from_uint8(255, 0, 0, 128).a
    0.5019607843137255
    >>> str(Color.from_string("red") + "blue"), str(Color.from_string("red").mix("blue"))
    ('#ff00ff', '#800080')
    >>> Color([0.7, 0.1, 30], "oklch")
    Color([0.7, 0.1, 30.0], space="oklch")
    >>> Color("device-cmyk(0% 80% 100% 0%)")["m"]
    0.8
    >>> import numpy as np
    >>> colormap = Color(["red"] * 3).mix("blue", np.linspace(0, 1, 3), space="oklch")
    >>> colormap.shape, colormap.hex.tolist(), colormap[1].hex
    ((3,), ['#ff0000', '#ba00c2', '#0000ff'], '#ba00c2')
    >>> Color(np.zeros((2, 4, 3)), "oklab", alpha=0.5).lighten(0.25).alpha
    0.5
    """

    __slots__ = ("_alpha", "_channels", "_hex", "_icc", "_memo", "_name", "_owner", "_space")
    __array_ufunc__ = None

    @overload
    def __init__(self, color: ColorLike, /, *, profile: ProfileLike | None = None,
                 profiles: Mapping[str, ProfileLike] | None = None, alpha: AlphaLike | None = None) -> None: ...
    @overload
    def __init__(self, r: float, g: float, b: float, a: float = 1.0) -> None: ...
    @overload
    def __init__(self, values: npt.NDArray[Any] | Sequence[float] | Sequence[Sequence[float]]
                 | Sequence[Sequence[Sequence[float]]], space: ColorSpaceName, /, *,
                 profile: ProfileLike | None = None, alpha: AlphaLike | None = None) -> None: ...
    @overload
    def __init__(self, values: ArrayLike, /, *, space: ColorSpaceName | Literal["cmyk"] | None = None,
                 profile: ProfileLike | None = None, profiles: Mapping[str, ProfileLike] | None = None,
                 alpha: AlphaLike | None = None) -> None: ...
    def __init__(self, r: float | ArrayLike | ColorLike, g: float | ColorSpaceName | None = None,
                 b: float | None = None, a: float = 1.0, *, space: ColorSpaceName | Literal["cmyk"] | None = None,
                 profile: ProfileLike | None = None, profiles: Mapping[str, ProfileLike] | None = None,
                 alpha: AlphaLike | None = None) -> None:
        if g is None or isinstance(g, str):
            from ._vector import colors_of

            given = profiled_color(r, profiles) if profiles and isinstance(r, str) else r
            made = colors_of(given, space_of(g if isinstance(g, str) else space, profile), alpha=alpha)
            for slot in Color.__slots__:
                setattr(self, slot, getattr(made, slot))
            return
        for label, value in (("r", r), ("g", g), ("b", b), ("a", a)):
            if not 0.0 <= value <= 1.0:  # type: ignore[operator]
                hint = "; use Color.from_uint8 for 0..255 values" if value > 1 else ""  # type: ignore[operator]
                raise ValueError(f"channel {label}={value} is outside 0..1{hint}")
        data = np.array((r, g, b), dtype=np.float64)
        data.flags.writeable = False
        self._channels = data
        self._alpha = None if a == 1.0 else float(a)
        self._space = SRGB
        self._owner = self._name = self._icc = self._memo = self._hex = None

    @classmethod
    def _single(cls, channels: Any, alpha: Any, space: ColorSpace, name: str | None = None,
                icc: str | None = None) -> Color:
        """One color over a read-only copy of *channels*; an alpha of 1 is no alpha."""
        made = object.__new__(cls)
        data = np.array(channels, dtype=np.float64)
        data.flags.writeable = False
        made._channels = data
        made._alpha = None if alpha is None or alpha == 1.0 else float(alpha)
        made._space = space
        made._name, made._icc = name, icc
        made._owner = made._memo = made._hex = None
        return made

    @classmethod
    def _of(cls, channels: np.ndarray, alpha: Any, space: ColorSpace, owner: Any = None) -> Color:
        """Colors over *channels* as given, no copy."""
        made = object.__new__(cls)
        made._channels, made._alpha, made._space, made._owner = channels, alpha, space, owner
        made._name = made._icc = made._memo = made._hex = None
        return made

    @classmethod
    def from_string(cls, text: str) -> Color:
        """A color from a name, hex or CSS Color 4 function.

        Parameters
        ----------
        text : str
            Color text.

        Returns
        -------
        Color
            The parsed color.

        Raises
        ------
        ValueError
            If the text is not a recognized color.

        See Also
        --------
        svgwriter.colors.as_color : Also passes colors and channel tuples through.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.from_string("#f80").hex
        '#ff8800'
        """
        return parse_color(text)

    def _key(self) -> tuple[Any, ...]:
        return (self._space, *(round(v, EQUAL_DECIMALS) + 0.0 for v in self._channels.tolist()),
                round(1.0 if self._alpha is None else self._alpha, EQUAL_DECIMALS))

    def __eq__(self, other: object) -> Any:
        mine = self._channels.ndim == 1
        if mine and isinstance(other, str):
            try:
                other = parse_color(other)
            except ValueError:
                return NotImplemented
        if mine and isinstance(other, Color) and other._channels.ndim == 1:
            if other is self:
                return True
            if self._space is other._space and self._alpha == other._alpha and (
                    self._channels.tolist() == other._channels.tolist()):
                return True
            return self._key() == other._key()
        try:
            return equal(self, other)
        except (TypeError, ValueError):
            return NotImplemented

    def __ne__(self, other: object) -> Any:
        same = self.__eq__(other)
        return same if same is NotImplemented else ~same if isinstance(same, np.ndarray) else not same

    def __hash__(self) -> int:
        if self._channels.ndim != 1:
            raise TypeError(f"unhashable: a color array of shape {self.shape}")
        return hash(self._key())

    def __str__(self) -> str:
        return self.to_css() if self._channels.ndim == 1 else repr(self)

    def __reduce__(self) -> Any:
        return _restore, (np.array(self._channels), self._alpha, self._space, self._name, self._icc)

    def __svgwriter__(self) -> Any:
        """A swatch of this color over a checkerboard (``doc.add(color)``, notebook display)."""
        if self._channels.ndim != 1:
            raise TypeError(f"a color array of shape {self.shape} has no single swatch; index one color first")
        return color_swatch(self)

    def _repr_svg_(self) -> str | None:
        """The swatch in a notebook; a color array shows as text (its ``repr``)."""
        return None if self._channels.ndim != 1 else super()._repr_svg_()

    def _repr_png_(self) -> bytes | None:
        """The swatch as PNG; None for a color array."""
        return None if self._channels.ndim != 1 else super()._repr_png_()


def _restore(channels: np.ndarray, alpha: Any, space: ColorSpace, name: str | None, icc: str | None) -> Color:
    if channels.ndim == 1:
        return Color._single(channels, alpha, space, name, icc)
    return Color._of(channels, alpha, space)


install(Color)


def as_color(value: ColorLike) -> Color:
    """Coerce a :data:`~svgwriter.types.ColorLike` into a :class:`Color`.

    Parameters
    ----------
    value : Color or str or sequence of float
        A color, color text, or a 3- or 4-sequence of floats in ``0..1``.

    Returns
    -------
    Color
        `value` itself if it is already a `Color`.

    Raises
    ------
    ValueError
        For unknown names or channels outside ``0..1``.
    TypeError
        For anything that is not a color.

    See Also
    --------
    parse_color : Parse text only.

    Examples
    --------
    >>> from svgwriter.model.color import as_color
    >>> as_color("blue").hex
    '#0000ff'
    >>> as_color((1, 0, 0)).hex
    '#ff0000'
    """
    if isinstance(value, Color):
        if value._channels.ndim != 1:
            raise ValueError(f"expected one color, got a color array of shape {value.shape}; index one color first")
        return value
    if isinstance(value, str):
        return parse_color(value)
    try:
        channels = [float(c) for c in value]
    except TypeError:
        raise TypeError(f"expected a color, got {type(value).__name__}") from None
    if len(channels) not in (3, 4):
        raise ValueError(f"a color needs 3 or 4 channels, got {len(channels)}")
    return Color(channels[0], channels[1], channels[2], channels[3] if len(channels) == 4 else 1.0)


@lru_cache(maxsize=256)
def parse_color(text: str) -> Color:
    """Parse a color keyword, hex or CSS Color 4 function into sRGB.

    Functions: ``rgb()``/``rgba()`` (numbers are 0..255, percentages 0..100%), ``hsl()``/``hsla()``,
    ``hwb()``, ``hsv()``/``hsva()``, ``lab()``, ``lch()``, ``oklab()``, ``oklch()``,
    ``color(<space> r g b)`` with ``srgb``, ``srgb-linear``, ``display-p3``, ``a98-rgb``, ``rec2020``,
    ``xyz``/``xyz-d65`` or ``xyz-d50``, and ``device-cmyk()``. Both the comma syntax and the modern
    space-separated syntax with ``/ alpha`` work; ``none`` stands for a zero channel; hues take
    ``deg``, ``rad``, ``grad`` or ``turn``. Colors outside the sRGB gamut are clipped to it.
    ``device-cmyk()`` keeps its ink amounts in the ``"cmyk"`` space, also after an sRGB fallback
    (``"#f68733 device-cmyk(0 0.6 0.9 0)"``, as :meth:`Color.svg_value` writes). A trailing ``icc-color(...)`` is kept as
    text and written back by :meth:`Color.svg_value`; ``Color(text, profiles=)`` reads it as profile channels
    instead. Results are cached.

    Parameters
    ----------
    text : str
        Color text such as ``"tomato"``, ``"#f80"``, ``"rgb(255 0 0 / 50%)"`` or ``"oklch(62.8% 0.2577 29.23)"``.

    Returns
    -------
    Color
        The parsed color.

    Raises
    ------
    ValueError
        If the text is not a recognized color.

    See Also
    --------
    as_color : Also accepts colors and channel sequences.

    Examples
    --------
    >>> from svgwriter.model.color import parse_color
    >>> parse_color("tomato").uint8
    (255, 99, 71, 255)
    >>> parse_color("hsl(120, 100%, 50%)").hex
    '#00ff00'
    """
    source = text.strip()
    if source.lower().startswith(ICC_FUNCTION):
        name = icc_parts(source)[0]
        raise ValueError(f"icc-color names profile {name!r}, which is not loaded; pass profiles={{{name!r}: ...}} "
                         "or give an sRGB fallback before it")
    icc = None
    match = ICC_RE.search(source)
    if match:
        icc = match.group(1)
        source = source[: match.start()]
    lowered = standard_name(source).lower()
    fallback, _, device = lowered.rpartition(" " + DEVICE_CMYK)
    if fallback and device:
        parse_color(fallback)
        return parse_color(DEVICE_CMYK + device)
    if lowered in NAMED_COLORS:
        r, g, b = NAMED_COLORS[lowered]
        return _tagged(Color.from_uint8(r, g, b), icc, lowered)
    if lowered in SYSTEM_COLORS:
        r, g, b = SYSTEM_COLORS[lowered]
        return _tagged(Color.from_uint8(r, g, b), icc, source)
    if lowered.startswith("#"):
        digits = lowered[1:]
        if len(digits) in HEX_SHORT:
            digits = "".join(d * 2 for d in digits)
        if len(digits) not in HEX_LONG or any(d not in "0123456789abcdef" for d in digits):
            raise ValueError(f"invalid hex color: {text!r}")
        channels = [int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)]
        return _tagged(Color.from_uint8(*channels), icc)
    function = FUNCTION_RE.match(lowered)
    if function:
        return _tagged(color_function(function.group(1), function.group(2), text), icc)
    raise UnknownValueError(f"unknown color {text!r}", lowered, NAMED_COLORS,
                            "; use a name, #rrggbb, rgb(...) or another CSS color function")


def _tagged(color: Color, icc: str | None, name: str | None = None) -> Color:
    if icc is None and name is None:
        return color
    return Color._single(color._channels, color._alpha, color._space, name, icc)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
