"""
Numpy pixel storage for ``<image>``: color channels plus a separate alpha plane.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, TypeAlias

from ...._internal._lazy import lazy_numpy
from ...._internal._pictured import Pictured, pixels_picture
from ._pixel_arrays import PixelArrays
from ._pixel_compositing import PixelCompositing
from ._pixel_files import PixelFiles, data_uri_bytes

if TYPE_CHECKING:
    import numpy as np

    from ....types import ColorSpaceName
    from ...color import Color, ColorSpace

    PixelSpace: TypeAlias = ColorSpaceName | Literal["cmyk"]
else:
    np = lazy_numpy(globals())

__all__ = ["Pixels"]


class Pixels(PixelArrays, PixelFiles, PixelCompositing, Pictured):
    """Image data: color channels plus a broadcastable alpha.

    The channels are ``(H, W, C)`` with ``C`` in {1, 3} (:meth:`to_array`) and ``alpha`` broadcasts
    to them; :attr:`color` reads both as a ``(H, W)`` :class:`~svgwriter.Color`. Both are in ``0..1``. A fully opaque image keeps ``alpha`` as the
    scalar ``1.0`` and a uniform one as a float; otherwise alpha is a
    ``float32`` array kept in the shape given (a row, column or full grid),
    so it stays small. Written as a PNG ``data:`` URI, except pixels decoded
    from an unedited JPEG file (see :meth:`keep_source`) and pixels given an
    explicit JPEG embedding (see :meth:`embed_as`).

    Parameters
    ----------
    color : numpy.ndarray or None
        ``float32`` ``(H, W, 1|3)`` color channels; None when the pixels are
        still an undecoded ``data:`` URI.
    alpha : numpy.ndarray or float, optional
        Opacity, a float or a 3-D array broadcastable to ``color``. Defaults to 1.0.
    source : str, optional
        The ``data:`` URI to decode lazily when `color` is None. Defaults to None.
    space : ColorSpace, optional
        The color space the channels are in. Defaults to None (sRGB).

    See Also
    --------
    Image : The ``<image>`` element holding pixels.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> svg.Pixels.from_array(np.zeros((2, 3, 3)))
    Pixels(2x3, channels=3, opaque=True)
    """

    __slots__ = ("_alpha", "_color", "_digest", "_embed", "_original", "_source", "_space")

    def __init__(self, color: np.ndarray | None, alpha: np.ndarray | float = 1.0, source: str | None = None, *,
                 space: ColorSpace | None = None) -> None:
        from ...color import SRGB

        self._color = color
        self._space = SRGB if space is None else space
        self._alpha = alpha
        self._source = source
        self._original: bytes | None = None
        self._digest: bytes | None = None
        self._embed: int | None = None

    def _opaque(self) -> bool:
        return bool(np.isscalar(self.alpha) and self.alpha == 1.0)

    def _load(self) -> None:
        if self._color is None:
            assert self._source is not None
            loaded = Pixels.decode(data_uri_bytes(self._source))
            self._color, self._alpha, self._space = loaded._color, loaded._alpha, loaded._space

    def _raw(self) -> np.ndarray:
        """The stored ``float32`` ``(H, W, C)`` channels in the pixels' own space, editable in place."""
        self._load()
        assert self._color is not None
        return self._color

    @property
    def color(self) -> Color:
        """The pixels as a ``(H, W)`` :class:`~svgwriter.Color` in their own space with their alpha, for color math.

        The color is bound to the pixels: writes through it (``pixels.color[mask] = "red"``,
        ``pixels.color[..., 2] = 0``, ``pixels.color.alpha[mask] = 0.5``) edit the pixels. Assign a
        ``(H, W)`` color in any space to replace them: the pixels take its channels and its space, so they
        look the same, and its alpha replaces theirs when it has one.
        ``np.asarray(pixels.color)`` is the channels, with alpha last when translucent. Gray pixels are
        stored as three channels from the first read.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> pixels = svg.Pixels.from_array(np.full((2, 3, 3), 0.5), alpha=0.5)
        >>> pixels.color.shape, pixels.color.alpha, np.asarray(pixels.color).shape
        ((2, 3), 0.5, (2, 3, 4))
        >>> pixels.color = pixels.color.to("oklab").lighten(0.25)
        >>> pixels.to_array(alpha=True)[0, 0].round(3).tolist()
        [0.75, 0.75, 0.75, 0.5]
        >>> pixels.color[0, :2] = "red"
        >>> pixels.to_array()[0, :, 0].round(2).tolist()
        [1.0, 1.0, 0.75]
        """
        from ...color import bound_colors

        raw = self._raw()
        if raw.shape[2] == 1 and self._space == "srgb":
            raw = self._color = np.ascontiguousarray(np.repeat(raw, 3, axis=2))
        alpha = self._alpha
        if isinstance(alpha, np.ndarray):
            plane: Any = alpha[..., 0]
        else:
            plane = None if alpha == 1.0 else float(alpha)
        return bound_colors(raw, plane, self._space, self)

    def _bind_alpha(self, alpha: Any) -> None:
        """Take *alpha* from a bound :attr:`color` (None, a float, or an array over the leading shape) as the pixels'."""
        if alpha is None or not isinstance(alpha, np.ndarray):
            self._alpha = 1.0 if alpha is None else float(alpha)
            return
        self._alpha = alpha.reshape((1,) * (2 - alpha.ndim) + alpha.shape)[..., None]

    @color.setter
    def color(self, value: Color) -> None:
        from ...color import Color

        if not isinstance(value, Color) or len(value.shape) != 2:
            raise TypeError(f"Pixels.color takes a (H, W) Color, got {type(value).__name__}")
        replaced = Pixels.from_array(value) if value.has_alpha else Pixels.from_array(value, self.alpha)
        self._color, self._alpha, self._space = replaced._color, replaced._alpha, replaced._space
        self._source = self._original = self._digest = None

    @property
    def alpha(self) -> np.ndarray | float:
        """Alpha: ``1.0`` when opaque, else a float or ``float32`` array that broadcasts against the pixels.

        Arrays are kept in the shape given (a row, column or full grid) with
        a trailing axis, so it broadcasts against :meth:`to_array`.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((2, 3, 3))).alpha
        1.0
        >>> svg.Pixels.from_array(np.zeros((2, 3, 3)), alpha=0.5).alpha
        0.5
        >>> svg.Pixels.from_array(np.zeros((2, 3, 3)), alpha=np.array([[0.0], [1.0]])).alpha.shape
        (2, 1, 1)
        """
        self._load()
        return self._alpha

    @property
    def shape(self) -> tuple[int, int]:
        """The pixel grid ``(rows, columns)``, the shape of :attr:`color`.

        Unlike a numpy array's shape it leaves out the channels: their count depends on the color space
        (one for gray, three for RGB, four for CMYK) and alpha is kept apart, so the grid is the one shape
        that stays fixed through conversions. ``to_array().shape`` is the full ``(H, W, C)``.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> px = svg.Pixels.from_array(np.zeros((2, 3, 3)))
        >>> px.shape, px.color.shape, px.to_array().shape
        ((2, 3), (2, 3), (2, 3, 3))
        """
        return self._raw().shape[:2]  # type: ignore[return-value]

    def rgba(self) -> np.ndarray:
        """Combine color and alpha into one array.

        Returns
        -------
        numpy.ndarray
            ``(H, W, 4)`` ``float32`` straight (unpremultiplied) RGBA;
            grayscale is expanded to three channels.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.ones((1, 1))).rgba().tolist()
        [[[1.0, 1.0, 1.0, 1.0]]]
        """
        rgb = self._srgb()
        alpha = np.broadcast_to(np.asarray(self.alpha, dtype=np.float32), rgb.shape[:2] + (1,))
        return np.concatenate([rgb, alpha], axis=2)

    def _srgb(self) -> np.ndarray:
        """The pixels as unbounded ``float32`` ``(H, W, 3)`` sRGB, converted from their own space."""
        from ...color import SRGB
        from ._pixel_spaces import to_srgb

        color = self._raw()
        space = self._space
        if space is SRGB:
            return np.repeat(color, 3, axis=2) if color.shape[2] == 1 else color
        key = "cmyk" if space.profile is None and space.device else str(space)
        return to_srgb(color.astype(np.float64), key, space.profile)

    def clone(self) -> Pixels:
        """Copy the pixel arrays.

        Returns
        -------
        Pixels
            An independent copy; editing it leaves this one unchanged.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> px = svg.Pixels.from_array(np.zeros((1, 1, 3)))
        >>> px.clone() == px
        True
        """
        if self._color is None:
            return Pixels(None, source=self._source)
        alpha: np.ndarray | float = np.array(self._alpha) if isinstance(self._alpha, np.ndarray) else float(self._alpha)
        copy = Pixels(np.array(self._color), alpha, space=self._space)
        copy._original, copy._digest, copy._embed = self._original, self._digest, self._embed
        return copy

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Pixels):
            return NotImplemented
        if self._color is None and other._color is None:
            return self._source == other._source
        return bool(self._raw().shape == other._raw().shape and self._space is other._space
                    and np.array_equal(self._raw(), other._raw()) and np.array_equal(self.alpha, other.alpha))

    __hash__ = None  # type: ignore[assignment]

    def __svgwriter__(self) -> Any:
        """Return the pixels as an ``<image>`` for ``doc.add(pixels)`` and notebook display.

        Returns
        -------
        Image
            A new ``<image>`` at the pixel size.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((2, 3, 3))).__svgwriter__().tag
        'image'
        """
        return pixels_picture(self)

    def __repr__(self) -> str:
        rows, columns = self.shape
        space = "" if self._space == "srgb" else f", space={str(self._space)!r}"
        return (f"Pixels({rows}x{columns}, channels={self._raw().shape[2]}{space}, "
                f"opaque={np.isscalar(self.alpha) and self.alpha == 1.0})")
