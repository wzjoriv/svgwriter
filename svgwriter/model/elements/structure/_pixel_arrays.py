"""
Arrays in and out of :class:`~svgwriter.model.elements.structure.Pixels`: any color space, split or joined alpha.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, TypeAlias, cast

from ...._internal._lazy import lazy_numpy
from ._constants import CHANNEL_MAX, SRGB_SPACE

if TYPE_CHECKING:
    import numpy as np

    from ....types import AlphaLike, ArrayLike, ColorSpaceName
    from ...color import ColorSpace, LookLike
    from ._pixels import Pixels

    PixelSpace: TypeAlias = ColorSpaceName | Literal["cmyk"]
    PixelMode: TypeAlias = Literal["rgba", "rgb", "la", "l"]
else:
    np = lazy_numpy(globals())

__all__ = ["PixelArrays", "PixelMode", "PixelSpace"]


class PixelArrays:
    """Making pixels from arrays and colors, and reading them back in any color space."""

    __slots__ = ()

    if TYPE_CHECKING:
        def __init__(self, color: np.ndarray | None, alpha: np.ndarray | float = 1.0,
                     source: str | None = None, *, space: ColorSpace | None = None) -> None: ...
        _space: ColorSpace
        _alpha: np.ndarray | float
        @property
        def shape(self) -> tuple[int, int]: ...
        def clone(self) -> Pixels: ...
        def _raw(self) -> np.ndarray: ...
        def _srgb(self) -> np.ndarray: ...
        def rgba(self) -> np.ndarray: ...
        @property
        def alpha(self) -> np.ndarray | float: ...

    @classmethod
    def from_array(cls, array: ArrayLike, alpha: AlphaLike | None = None, *, space: PixelSpace = "srgb",
                   profile: bytes | None = None) -> Pixels:
        """Create pixels from an array, splitting off any embedded alpha channel.

        Parameters
        ----------
        array : array-like, Color or Pixels
            A ``(H, W)`` :class:`~svgwriter.Color` array, which brings its own space and alpha, or
            ``(H, W)`` or ``(H, W, 1|2|3|4)`` sRGB values, floats or ``uint8``
            (``0..255``). Two and four channels carry alpha last. Floats may
            leave ``0..1`` (colors outside the sRGB gamut); they are kept
            and only clipped when encoded. Pixels are copied, keeping their
            alpha unless `alpha` replaces it. In another `space` the array is
            ``(H, W, n)`` or ``(H, W, n + 1)`` with alpha last.
        alpha : array-like or float, optional
            Separate alpha in ``0..1``: a scalar, an array of up to two
            dimensions that broadcasts against ``(H, W)`` (a row ``(W,)``, a
            column ``(H, 1)`` or the full grid), or a 3-D array that
            broadcasts against ``(H, W, 1)``. Kept in the shape given.
            Defaults to None.
        space : str, optional
            The color space of the array: a CSS space (``"srgb"``,
            ``"srgb-linear"``, ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``,
            ``"lab"``, ``"lch"``, ``"oklab"``, ``"oklch"``, ``"hsl"``,
            ``"hwb"``, ``"xyz"``, ``"xyz-d65"``, ``"xyz-d50"``) in its CSS
            units, or ``"cmyk"`` (four channels, ``1`` is full ink).
            Defaults to ``"srgb"``.
        profile : bytes, optional
            An ICC profile describing the array instead of `space`, such as a
            printer's CMYK profile; converted with LittleCMS
            (``python-lcms2``). Defaults to None.

        Returns
        -------
        Pixels
            The color, converted to sRGB, and alpha as ``float32`` arrays.

        Raises
        ------
        ValueError
            If the shape does not fit the space, `alpha` does not broadcast
            against the pixels, alpha leaves ``0..1``, values are not finite,
            the space or profile is unknown, or alpha is given both in
            `array` and as `alpha`.
        TypeError
            If the array is not numeric.

        Notes
        -----
        Without a profile, ``"cmyk"`` is ink on the built-in "Coated CMYK"
        press (close to ISO 12647-2 PC1) of LittleCMS, converted with
        relative colorimetric intent; its first use takes a few seconds.
        Pass the printer's profile for its own separations.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> px = svg.Pixels.from_array(np.dstack([np.zeros((1, 2, 3)), [[0.0, 1.0]]]))
        >>> px.to_array().shape, px.alpha.shape
        ((1, 2, 3), (1, 2, 1))
        >>> svg.Pixels.from_array(np.zeros((4, 5, 3)), alpha=np.linspace(0, 1, 5)).alpha.shape
        (1, 5, 1)
        >>> ink = svg.Pixels.from_array([[[0.0, 1.0, 1.0, 0.0]]], space="cmyk")
        >>> ink.color.space, ink.to_array().tolist(), ink.to_array("srgb").astype(float).round(2).tolist()
        ('cmyk', [[[0.0, 1.0, 1.0, 0.0]]], [[[0.89, 0.12, 0.15]]])
        >>> print(svg.Pixels.from_array([[[0.7, 0.1, 40.0]]], space="oklch").to_array("srgb").round(2))
        [[[0.83 0.54 0.43]]]
        """
        from ...color import SRGB, Color, space_of
        from ._pixels import Pixels

        if isinstance(array, Color) and array.shape:
            if array.has_alpha and alpha is not None:
                raise ValueError("alpha given twice: in the colors and as alpha=")
            if len(array.shape) != 2:
                raise ValueError(f"expected (H, W) colors, got shape {array.shape}")
            given = array.alpha if alpha is None else alpha
            plane = None if given is None else _shaped_alpha(_normalize(np.asarray(given), bounded=True), array.shape)
            channels = np.ascontiguousarray(array.channels, dtype=np.float32)
            return cast("Pixels", cls(channels, _compact_alpha(plane), space=array.space))
        if isinstance(array, Pixels):
            if space != SRGB_SPACE or profile is not None:
                raise ValueError("pixels already have a color space; pass an array to read one in another space")
            if alpha is None:
                return array.clone()
            copy = array.clone()
            copy._alpha = _compact_alpha(_shaped_alpha(_normalize(np.asarray(alpha), bounded=True), copy.shape))
            return copy
        if space != SRGB_SPACE or profile is not None:
            from ._pixel_spaces import split_space

            values, embedded, key, parsed = split_space(np.asarray(array), space, profile)
            own = space_of(None if parsed is not None else key, parsed)
            if own is not SRGB:
                if alpha is not None:
                    if embedded is not None:
                        raise ValueError("alpha given twice: in the array and as alpha=")
                    embedded = _shaped_alpha(_normalize(np.asarray(alpha), bounded=True), values.shape[:2])
                elif embedded is not None:
                    embedded = _normalize(embedded, bounded=True)
                return cast("Pixels", cls(np.ascontiguousarray(values, dtype=np.float32), _compact_alpha(embedded),
                                          space=own))
        data = _normalize(np.asarray(array))
        if data.ndim == 2:
            data = data[..., None]
        if data.ndim != 3 or data.shape[2] not in (1, 2, 3, 4):
            raise ValueError(f"expected (H, W) or (H, W, 1-4) pixels, got shape {data.shape}")
        color, embedded = (data[..., :-1], data[..., -1:]) if data.shape[2] in (2, 4) else (data, None)
        if embedded is not None:
            embedded = _normalize(embedded, bounded=True)
        if alpha is not None:
            if embedded is not None:
                raise ValueError("alpha given twice: in the array and as alpha=")
            embedded = _shaped_alpha(_normalize(np.asarray(alpha), bounded=True), color.shape[:2])
        return cast("Pixels", cls(np.ascontiguousarray(color), _compact_alpha(embedded)))

    def to_array(self, space: PixelSpace | None = None, *, alpha: bool = False, profile: bytes | None = None,
                 channel: str | None = None, mode: PixelMode | None = None) -> np.ndarray:
        """Read the pixels back as an array in a color space.

        Parameters
        ----------
        space : str, optional
            A CSS color space or ``"cmyk"``, as in :meth:`from_array`. Defaults to None, the pixels' own
            space: the stored channels (one for grayscale sRGB). Other spaces are converted, with three
            channels (CMYK four).
        alpha : bool, optional
            Append alpha as the last channel, spread over the full grid. Defaults to False.
        profile : bytes, optional
            An ICC profile to convert into instead of `space`. Defaults to None.
        channel : str, optional
            Return just this channel as an ``(H, W)`` plane, by name and in any case: ``"k"`` for CMYK, ``"l"`` or
            ``"lightness"`` for OKLCH, an ink such as ``"PANTONE 185 C"`` for an nCLR `profile`. Defaults to None,
            all channels.
        mode : {"rgba", "rgb", "la", "l"}, optional
            Return sRGB in exactly these channels, in any case: color and alpha (``"rgba"``), color
            (``"rgb"``), gray and alpha (``"la"``) or gray (``"l"``). Gray is a gray source's own channel,
            else the perceived (OKLab) lightness; missing alpha reads as 1 and a gray source repeats into
            ``"rgb"``. Defaults to None, the pixels' own channels. Excludes `space`, `alpha`, `profile` and `channel`.

        Returns
        -------
        numpy.ndarray
            A new ``float32`` ``(H, W, C)`` array in the space's units (``(H, W)`` with `channel`). Nothing is
            clipped, so wide-gamut colors survive a round trip through :meth:`from_array`.

        Raises
        ------
        ValueError
            If the space, profile or mode is unknown, or `mode` is combined with another selector.
        KeyError
            If `channel` is not a channel of the space; the message lists the names.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> px = svg.Pixels.from_array([[[1.0, 0.0, 0.0]]], alpha=0.5)
        >>> print(px.to_array("oklch").round(3))
        [[[ 0.628  0.258 29.234]]]
        >>> print(px.to_array("cmyk", alpha=True).round(1))
        [[[0.  1.  1.  0.  0.5]]]
        >>> print(px.to_array("cmyk", channel="k").round(2))
        [[0.]]
        >>> svg.Pixels.from_array([[0.25]]).to_array(mode="RGBA").tolist()
        [[[0.25, 0.25, 0.25, 1.0]]]
        >>> print(svg.Pixels.from_array([[[1.0, 0.0, 0.0]]], alpha=0.5).to_array(mode="la").round(2))
        [[[0.53 0.5 ]]]
        """
        if mode is not None:
            if space is not None or alpha or profile is not None or channel is not None:
                raise ValueError("mode cannot be combined with space, alpha, profile or channel")
            return self._layout(mode)
        from ...color import space_of

        own = self._space
        wanted = own if space is None and profile is None else space_of(space if profile is not None else space or SRGB_SPACE, profile)
        if wanted is own:
            values = np.array(self._srgb() if channel is not None and own == SRGB_SPACE else self._raw())
        else:
            from ._pixel_spaces import from_srgb

            values = from_srgb(self.rgba()[..., :3], space or SRGB_SPACE, profile)
        if channel is not None:
            from ...._internal._color._transforms import profile_bytes
            from ._pixel_spaces import channel_of

            name = "cmyk" if wanted.profile is None and wanted.device else str(wanted)
            data = profile_bytes(wanted.profile) if wanted.profile is not None else None
            return np.array(channel_of(values, channel, name, data))
        if not alpha:
            return values
        plane = np.broadcast_to(np.asarray(self.alpha, dtype=np.float32), values.shape[:2] + (1,))
        return np.concatenate([values, plane], axis=2)

    def _layout(self, mode: str) -> np.ndarray:
        name = str(mode).lower()
        if name not in ("rgba", "rgb", "la", "l"):
            raise ValueError(f"mode must be 'rgba', 'rgb', 'la' or 'l', got {mode!r}")
        if name in ("rgba", "rgb"):
            rgba = self.rgba()
            return rgba if name == "rgba" else np.ascontiguousarray(rgba[..., :3])
        own = self._space == SRGB_SPACE and self._raw().shape[2] == 1
        gray = self._raw() if own else self.grayscale()._raw()
        if name == "l":
            return np.array(gray, dtype=np.float32)
        plane = np.broadcast_to(np.asarray(self.alpha, dtype=np.float32), gray.shape[:2] + (1,))
        return np.concatenate([gray, plane], axis=2)

    def grayscale(self) -> Pixels:
        """The gray of the same perceived lightness, pixel by pixel, as one channel.

        Each pixel keeps its OKLab lightness and loses its chroma, as in
        :meth:`Color.grayscale`; alpha is kept.

        Returns
        -------
        Pixels
            New ``(H, W, 1)`` pixels; these stay unchanged.

        Examples
        --------
        >>> import svgwriter as svg
        >>> gray = svg.Pixels.from_array([[[1.0, 1.0, 0.0]]]).grayscale()
        >>> gray.to_array().shape, round(float(gray.to_array()[0, 0, 0]), 3)
        ((1, 1, 1), 0.958)
        """
        from ._pixel_spaces import from_srgb, to_srgb

        oklab = from_srgb(self.rgba()[..., :3], "oklab")
        oklab[..., 1:] = 0.0
        alpha = self.alpha if np.isscalar(self.alpha) else np.array(self.alpha)
        return cast("Pixels", type(self)(np.ascontiguousarray(to_srgb(oklab, "oklab")[..., :1]), alpha))

    def grade(self, look: LookLike, *, amount: float = 1.0) -> Pixels:
        """The pixels color graded through a look: a ``.cube`` 3D LUT or an RGB device link.

        The look is applied to the sRGB view, clipped to ``0..1`` as a LUT covers that range;
        alpha is kept. A file is read once and reused until it changes.

        Parameters
        ----------
        look : str, os.PathLike, bytes or lcms2.Profile
            A path to a ``.cube`` file or an ICC device link, the bytes of either, a loaded
            ``lcms2.Profile``, or a name registered with ``svg.registry.profile``.
        amount : float, optional
            How much of the look: 0 keeps the pixels, 1 applies it fully, values between mix
            the two. Defaults to 1.0.

        Returns
        -------
        Pixels
            New sRGB ``(H, W, 3)`` pixels; these stay unchanged.

        Raises
        ------
        FileNotFoundError
            If a path names no file.
        ValueError
            If the profile is not an RGB to RGB look.

        See Also
        --------
        svgwriter.colors.to_cube : Write a look of your own as a ``.cube`` file.

        Examples
        --------
        >>> import svgwriter as svg
        >>> warm = svg.colors.to_cube(lambda c: c * [1.0, 0.9, 0.8], size=9)
        >>> pixels = svg.Pixels.from_array([[[1.0, 1.0, 1.0]]])
        >>> pixels.grade(warm.encode()).to_array().astype(float).round(2).tolist()
        [[[1.0, 0.9, 0.8]]]
        >>> pixels.grade(warm.encode(), amount=0.5).to_array().astype(float).round(2).tolist()
        [[[1.0, 0.95, 0.9]]]
        """
        from ...color import grade_rgb

        rgb = self.rgba()[..., :3]
        alpha = self.alpha if np.isscalar(self.alpha) else np.array(self.alpha)
        return cast("Pixels", type(self)(np.ascontiguousarray(grade_rgb(rgb, look, amount)), alpha))


def _normalize(array: np.ndarray, *, bounded: bool = False) -> np.ndarray:
    data = np.asarray(array)
    if data.dtype == np.uint8:
        return data.astype(np.float32) / CHANNEL_MAX
    if data.dtype.kind not in "fiub":
        raise TypeError(f"pixels must be numeric, got dtype {data.dtype}")
    if data.dtype.kind in "iu" and data.size and (data.min() < 0 or data.max() > 1):
        raise ValueError(f"{data.dtype} pixels must be 0/1 masks, uint8 (0..255) or floats; "
                         "convert with array.astype(np.uint8) or scale to floats")
    data = data.astype(np.float32)
    if data.size and not np.isfinite(data).all():
        raise ValueError("pixels must be finite; found NaN or infinity")
    if bounded and data.size and (data.min() < 0.0 or data.max() > 1.0):
        raise ValueError("alpha must be in 0..1; pass uint8 arrays for 0..255 values")
    return data


def _shaped_alpha(alpha: np.ndarray, grid: tuple[int, ...]) -> np.ndarray:
    """Give *alpha* a trailing axis so it broadcasts with ``(H, W, C)`` color, checking it fits *grid*."""
    target = grid if alpha.ndim <= 2 else (*grid, 1)
    try:
        fits = alpha.ndim <= len(target) and np.broadcast_shapes(alpha.shape, target) == target
    except ValueError:
        fits = False
    if not fits:
        raise ValueError(f"alpha of shape {alpha.shape} does not broadcast against the {target} pixels; "
                         "pass a scalar, a row (W,), a column (H, 1), (H, W) or (H, W, 1)")
    if alpha.ndim == 3:
        return alpha
    return alpha.reshape((1,) * (2 - alpha.ndim) + alpha.shape + (1,))


def _compact_alpha(alpha: np.ndarray | None) -> np.ndarray | float:
    if alpha is None:
        return 1.0
    if alpha.ndim == 0 or (alpha.size and float(alpha.min()) == float(alpha.max())):
        return float(np.float32(alpha.flat[0])) if alpha.size else 1.0
    return np.ascontiguousarray(alpha, dtype=np.float32)

