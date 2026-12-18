"""
Channel views of a color: its own channels and alpha, the sRGB views (tuples, hex), HSL and luminance.
"""

from __future__ import annotations

import colorsys
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._lazy import lazy_numpy
from ._constants import (
    CHANNEL_MAX,
    COLOR_CHANNELS,
    COORD_TOLERANCE,
    DEGREES,
    LUMA_WEIGHTS,
    SRGB_GAMMA,
    SRGB_LINEAR_SLOPE,
    SRGB_OFFSET,
    SRGB_THRESHOLD,
)
from ._device import convert_channels
from ._space import SRGB, ColorSpace, css_space, space_of
from ._spaces import convert

if TYPE_CHECKING:
    import numpy as np
    from typing_extensions import Self

    from ...types import ColorSpaceName, ProfileLike
else:
    np = lazy_numpy(globals())

__all__ = ["ColorChannels"]


def _clipped(values: Any) -> tuple[float, float, float]:
    r, g, b = values
    if 0.0 <= r <= 1.0 and 0.0 <= g <= 1.0 and 0.0 <= b <= 1.0:
        return (r, g, b)
    return (min(max(r, 0.0), 1.0), min(max(g, 0.0), 1.0), min(max(b, 0.0), 1.0))


class ColorChannels:
    """What a :class:`~svgwriter.model.color.Color` holds and the views read from it, for one colour or many."""

    __slots__ = ()

    _channels: np.ndarray
    _alpha: Any
    _space: ColorSpace
    _owner: Any
    _name: str | None
    _icc: str | None
    _memo: tuple[float, float, float] | None
    _hex: str | None

    @property
    def shape(self) -> tuple[int, ...]:
        """The leading shape: ``()`` for one colour, one entry per axis for a colour array.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color(1, 0, 0).shape, svg.Color([[0, 0, 1], [1, 1, 1]]).shape
        ((), (2,))
        """
        return self._channels.shape[:-1]

    @property
    def channels(self) -> np.ndarray:
        """The channels in :attr:`space`, unclipped, as a float array of shape ``shape + (3,)``, without alpha.

        A single colour's channels are read-only; an array's are its own storage, so writing them edits the colours.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.from_string("red").channels.tolist(), svg.Color([[0, 0, 1], [1, 1, 1]]).channels.shape
        ([1.0, 0.0, 0.0], (2, 3))
        >>> svg.Color.from_string("color(display-p3 0 1 0)").channels.tolist()
        [0.0, 1.0, 0.0]
        """
        return self._channels

    @property
    def space(self) -> ColorSpace:
        """The colour space the channels are in: ``"srgb"``, or the space of CSS text, :meth:`to` or a mix.

        It is a string for the CSS spaces, so ``color.space == "oklch"`` works; ``space.channels`` names the
        channels.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("red").space, Color.from_string("oklch(0.7 0.3 145)").space
        ('srgb', 'oklch')
        >>> Color.from_string("oklch(0.7 0.3 145)").space.channels
        ('l', 'c', 'h')
        """
        return self._space

    @property
    def name(self) -> str | None:
        """The keyword a colour was parsed from (``"red"``), written instead of hex; None otherwise. Not compared.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("Tomato").name, Color(1, 0, 0).name
        ('tomato', None)
        """
        return self._name

    @property
    def a(self) -> Any:
        """Opacity in ``0..1``, 1 when no alpha is set: a float for one colour, an array of :attr:`shape` for many.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0, 0).a, Color(1, 0, 0, 0.5).a
        (1.0, 0.5)
        """
        if self._channels.ndim == 1:
            return 1.0 if self._alpha is None else self._alpha
        return self._opacity()

    def _opacity(self) -> np.ndarray:
        return np.broadcast_to(np.asarray(1.0 if self._alpha is None else self._alpha, dtype=float), self.shape)

    @property
    def has_alpha(self) -> bool:
        """Whether alpha is set: a translucent single colour, or an array given an alpha.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.from_string("red").has_alpha, svg.Color([0, 0, 0], alpha=[0.5, 1]).has_alpha
        (False, True)
        """
        return self._alpha is not None

    def _values(self, space: str | None = None) -> Any:
        """One colour's channels in *space* (its own when None) as a tuple of floats, unclipped."""
        own = self._space
        values = tuple(self._channels.tolist())
        if space is None:
            return values
        target = css_space(space)
        if target is own:
            return values
        if own.device or target.device:
            return tuple(convert_channels(self._channels, own, target).tolist())
        return convert(values, own, target)

    def _in(self, space: str) -> np.ndarray:
        """The channels of every colour in *space*, unclipped."""
        target = css_space(space)
        return self._channels if target is self._space else convert_channels(self._channels, self._space, target)

    def _srgb(self) -> np.ndarray:
        return np.clip(self._in("srgb"), 0.0, 1.0)

    def _view(self) -> tuple[float, float, float]:
        """One colour's sRGB, clipped, worked out on first read and kept."""
        memo = self._memo
        if memo is None:
            values = self._channels.tolist() if self._space is SRGB else self._values(SRGB)
            memo = self._memo = _clipped(values)
        return memo

    def to(self, space: ColorSpaceName | Literal["cmyk"] | None = None, *, profile: ProfileLike | None = None) -> Any:
        """The same colour or colours held in another space, unclipped.

        Parameters
        ----------
        space : str, optional
            A CSS ``color-mix()`` space name (``-`` or ``_``): ``"srgb"``, ``"srgb-linear"``,
            ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``, ``"xyz"`` (``"xyz-d65"``), ``"xyz-d50"``,
            ``"lab"``, ``"lch"``, ``"oklab"``, ``"oklch"``, ``"hsl"`` or ``"hwb"``; or ``"cmyk"`` for ink
            amounts on the built-in Coated CMYK press. Defaults to None: sRGB, or the space of `profile`.
        profile : bytes or path or lcms2.Profile, optional
            An ICC profile whose device values to convert to, through LittleCMS. Defaults to None.

        Returns
        -------
        Color
            The colour with :attr:`space` set to `space` and its channels converted; read them with
            :attr:`channels`. Lab and LCH use a D50 white with L in ``0..100``; hues are in degrees.

        Raises
        ------
        ValueError
            If `space` is unknown or does not match `profile`.

        Notes
        -----
        Into CMYK, black stays black ink only.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.from_string("black").to("cmyk").channels.round(2).tolist()
        [0.0, 0.0, 0.0, 1.0]
        >>> red = svg.Color.from_string("red").to("oklch")
        >>> red.space, red.hex
        ('oklch', '#ff0000')
        >>> svg.Color.from_string("red").to("display-p3").channels.round(4).tolist()
        [0.9175, 0.2003, 0.1386]
        >>> svg.Color([[1, 1, 1], [0, 0, 0]]).to("lab").channels[:, 0].round(2).tolist()
        [100.0, 0.0]
        """
        from ._vector import vector

        target = space_of(space, profile)
        if self._channels.ndim == 1:
            return type(self)._single(self._values(target), self._alpha, target)  # type: ignore[attr-defined]
        return vector(self._in(target), self._alpha, target)

    @property
    def in_gamut(self) -> bool:
        """Whether the color fits the sRGB gamut, so its sRGB output is exact rather than clipped.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("teal").in_gamut, Color.from_string("color(display-p3 0 1 0)").in_gamut
        (True, False)
        """
        return all(-COORD_TOLERANCE <= c <= 1 + COORD_TOLERANCE for c in self._values("srgb"))

    @property
    def r(self) -> Any:
        """Red in ``0..1``, from the sRGB view (clipped), whatever the space.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).r
        1.0
        """
        return self._view()[0] if self._channels.ndim == 1 else self._srgb()[..., 0]

    @property
    def g(self) -> Any:
        """Green in ``0..1``, from the sRGB view (clipped).

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).g
        0.5
        """
        return self._view()[1] if self._channels.ndim == 1 else self._srgb()[..., 1]

    @property
    def b(self) -> Any:
        """Blue in ``0..1``, from the sRGB view (clipped).

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).b
        0.0
        """
        return self._view()[2] if self._channels.ndim == 1 else self._srgb()[..., 2]

    @property
    def rgb(self) -> Any:
        """Red, green and blue in ``0..1`` for display: the sRGB view, clipped, never the source of truth.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).rgb
        (1.0, 0.5, 0.0)
        """
        return self._view() if self._channels.ndim == 1 else self._srgb()

    @property
    def rgba(self) -> Any:
        """The sRGB view and alpha, as floats in ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).rgba
        (1.0, 0.5, 0.0, 1.0)
        """
        if self._channels.ndim == 1:
            return (*self._view(), self.a)
        return np.concatenate([self._srgb(), self._opacity()[..., None]], axis=-1)

    @property
    def uint8(self) -> tuple[int, int, int, int]:
        """The sRGB view and alpha as ``0..255`` integers.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).uint8
        (255, 128, 0, 255)
        """
        r, g, b = self._view()
        return (round(r * CHANNEL_MAX), round(g * CHANNEL_MAX), round(b * CHANNEL_MAX), round(self.a * CHANNEL_MAX))

    @property
    def hex(self) -> Any:
        """The hex form of the sRGB view: ``#rrggbb``, or ``#rrggbbaa`` when translucent; an array of them for many.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0.5, 0).hex
        '#ff8000'
        >>> Color(1, 0, 0, 0.5).hex
        '#ff000080'
        """
        if self._channels.ndim == 1:
            found = self._hex
            if found is None:
                r, g, b, a = self.uint8
                found = self._hex = f"#{r:02x}{g:02x}{b:02x}" + (f"{a:02x}" if a < CHANNEL_MAX else "")
            return found
        codes = np.round(self.rgba * CHANNEL_MAX).astype(int).reshape(-1, COLOR_CHANNELS + 1)
        texts = [f"#{r:02x}{g:02x}{b:02x}" + (f"{a:02x}" if a < CHANNEL_MAX else "") for r, g, b, a in codes]
        return np.array(texts, dtype=object).reshape(self.shape)

    @property
    def hsl(self) -> tuple[float, float, float]:
        """Hue in degrees, saturation and lightness in ``0..1``.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("blue").hsl
        (240.0, 1.0, 0.5)
        """
        h, light, s = colorsys.rgb_to_hls(*self.rgb)
        return (h * DEGREES, s, light)

    @property
    def opaque(self) -> Self:
        """This color with no alpha.

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color(1, 0, 0, 0.5).opaque.a
        1.0
        """
        if self._alpha is None:
            return self
        if self._channels.ndim == 1:
            return type(self)._single(self._channels, None, self._space, icc=self._icc)  # type: ignore[attr-defined, no-any-return]
        from ._vector import vector

        return vector(self._channels.copy(), None, self._space)  # type: ignore[no-any-return]

    @property
    def luminance(self) -> float:
        """Relative luminance per WCAG, from 0 (black) to 1 (white).

        Examples
        --------
        >>> from svgwriter.model.color import Color
        >>> Color.from_string("black").luminance
        0.0
        >>> round(Color.from_string("white").luminance, 6)
        1.0
        """

        def linear(v: float) -> float:
            if v <= SRGB_THRESHOLD:
                return v / SRGB_LINEAR_SLOPE
            return ((v + SRGB_OFFSET) / (1 + SRGB_OFFSET)) ** SRGB_GAMMA

        return sum(w * linear(c) for w, c in zip(LUMA_WEIGHTS, self.rgb, strict=True))
