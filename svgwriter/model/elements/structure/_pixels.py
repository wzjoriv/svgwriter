"""
Numpy pixel storage for ``<image>``: color channels plus a separate alpha plane.
"""

from __future__ import annotations

import base64
import hashlib
import struct
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast

import numpy as np

from ...._internal._codecs._skia import skia_rgba
from ...._internal._constants import DEFAULT_PRECISION
from ...._internal._drawable import Drawable, pixels_picture
from ._constants import CHANNEL_MAX, DATA_URI_PREFIX, JPEG_MAGIC, SRGB_SPACE
from ._pixel_compositing import PixelCompositing

if TYPE_CHECKING:
    from ....types import AlphaLike, ArrayLike, ColorSpaceName
    from ...color import Color

    PixelSpace: TypeAlias = ColorSpaceName | Literal["cmyk"]

__all__ = ["Pixels"]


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


class Pixels(PixelCompositing, Drawable):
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

    __slots__ = ("_alpha", "_color", "_digest", "_embed", "_original", "_source")

    def __init__(self, color: np.ndarray | None, alpha: np.ndarray | float = 1.0, source: str | None = None) -> None:
        self._color = color
        self._alpha = alpha
        self._source = source
        self._original: bytes | None = None
        self._digest: bytes | None = None
        self._embed: int | None = None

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
            leave ``0..1`` (colours outside the sRGB gamut); they are kept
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
            The colour space of the array: a CSS space (``"srgb"``,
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
        >>> print(svg.Pixels.from_array([[[0.0, 1.0, 1.0, 0.0]]], space="cmyk").to_array().round(2))
        [[[0.89 0.12 0.15]]]
        >>> print(svg.Pixels.from_array([[[0.7, 0.1, 40.0]]], space="oklch").to_array().round(2))
        [[[0.83 0.54 0.43]]]
        """
        from ...color import Color

        if isinstance(array, Color) and array.shape:
            if array.has_alpha and alpha is not None:
                raise ValueError("alpha given twice: in the colors and as alpha=")
            return cls.from_array(array.channels, array.alpha if alpha is None else alpha,
                                  space=cast("ColorSpaceName", array.space))
        if isinstance(array, Pixels):
            if space != SRGB_SPACE or profile is not None:
                raise ValueError("Pixels are already sRGB; pass an array to convert from another space")
            return array.clone() if alpha is None else cls.from_array(array._raw(), alpha)
        if space != SRGB_SPACE or profile is not None:
            from ._pixel_spaces import split_space, to_srgb

            values, embedded, key, parsed = split_space(np.asarray(array), space, profile)
            if parsed is not None or key != SRGB_SPACE:
                rgb = to_srgb(values, key, parsed)
                if embedded is not None:
                    rgb = np.concatenate([rgb, embedded.astype(np.float32)], axis=2)
                return cls.from_array(rgb, alpha)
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
        return cls(np.ascontiguousarray(color), _compact_alpha(embedded))

    def to_array(self, space: PixelSpace = "srgb", *, alpha: bool = False, profile: bytes | None = None,
                 channel: str | None = None) -> np.ndarray:
        """Read the pixels back as an array in a colour space.

        Parameters
        ----------
        space : str, optional
            A CSS colour space or ``"cmyk"``, as in :meth:`from_array`. Defaults to ``"srgb"``,
            which returns the stored channels (one for grayscale, else three); other spaces always
            give three channels (CMYK four).
        alpha : bool, optional
            Append alpha as the last channel, spread over the full grid. Defaults to False.
        profile : bytes, optional
            An ICC profile to convert into instead of `space`. Defaults to None.
        channel : str, optional
            Return just this channel as an ``(H, W)`` plane, by name and in any case: ``"k"`` for CMYK, ``"l"`` or
            ``"lightness"`` for OKLCH, an ink such as ``"PANTONE 185 C"`` for an nCLR `profile`. Defaults to None,
            all channels.

        Returns
        -------
        numpy.ndarray
            A new ``float32`` ``(H, W, C)`` array in the space's units (``(H, W)`` with `channel`). Nothing is
            clipped, so wide-gamut colours survive a round trip through :meth:`from_array`.

        Raises
        ------
        ValueError
            If the space or profile is unknown.
        KeyError
            If `channel` is not a channel of the space; the message lists the names.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> px = svg.Pixels.from_array([[[1.0, 0.0, 0.0]]], alpha=0.5)
        >>> print(px.to_array("oklch").round(3))
        [[[ 0.628  0.258 29.234]]]
        >>> print(px.to_array("cmyk", alpha=True).round(2))
        [[[0.   0.99 1.   0.   0.5 ]]]
        >>> print(px.to_array("cmyk", channel="k").round(2))
        [[0.]]
        """
        if space == SRGB_SPACE and profile is None and channel is None:
            values = np.array(self._raw())
        else:
            from ._pixel_spaces import from_srgb

            values = from_srgb(self.rgba()[..., :3], space, profile)
        if channel is not None:
            from ._pixel_spaces import channel_of

            return np.array(channel_of(values, channel, space, profile))
        if not alpha:
            return values
        plane = np.broadcast_to(np.asarray(self.alpha, dtype=np.float32), values.shape[:2] + (1,))
        return np.concatenate([values, plane], axis=2)

    def grayscale(self) -> Pixels:
        """The grey of the same perceived lightness, pixel by pixel, as one channel.

        Each pixel keeps its OKLab lightness and loses its chroma, as in
        :meth:`Color.grayscale`; alpha is kept.

        Returns
        -------
        Pixels
            New ``(H, W, 1)`` pixels; these stay unchanged.

        Examples
        --------
        >>> import svgwriter as svg
        >>> grey = svg.Pixels.from_array([[[1.0, 1.0, 0.0]]]).grayscale()
        >>> grey.to_array().shape, round(float(grey.to_array()[0, 0, 0]), 3)
        ((1, 1, 1), 0.958)
        """
        from ._pixel_spaces import from_srgb, to_srgb

        oklab = from_srgb(self.rgba()[..., :3], "oklab")
        oklab[..., 1:] = 0.0
        alpha = self.alpha if np.isscalar(self.alpha) else np.array(self.alpha)
        return Pixels(np.ascontiguousarray(to_srgb(oklab, "oklab")[..., :1]), alpha)

    @classmethod
    def decode(cls, data: bytes, *, profile: bytes | str | None = None, intent: str | None = None) -> Pixels:
        """Decode encoded image bytes into sRGB.

        Embedded colour information (ICC profile, PNG ``gAMA``/``cHRM``) is applied, so the
        pixels look as the file intends. ICC profiles go through LittleCMS.

        Parameters
        ----------
        data : bytes
            PNG, JPEG, WebP, GIF, BMP or PNM file contents.
        profile : bytes or str, optional
            The ``color-profile`` of the image: ICC profile bytes that replace any embedded
            profile, ``"sRGB"`` to read the stored values as sRGB, or ``"auto"`` (the default,
            also None) to use the embedded profile.
        intent : str, optional
            SVG ``rendering-intent`` for a profile conversion, such as ``"relative-colorimetric"``.
            Defaults to perceptual.

        Returns
        -------
        Pixels
            The decoded pixels.

        Raises
        ------
        ValueError
            If the data is damaged or in an unknown format, or `profile` is an unknown keyword.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> png = svg.Pixels.from_array(np.zeros((2, 2, 3))).encode()
        >>> svg.Pixels.decode(png)
        Pixels(2x2, channels=3, opaque=True)
        """
        from ...._internal._codecs._pnm import decode_pnm, is_pnm
        from ...._internal._codecs._tiff import decode_tiff, is_tiff

        if is_pnm(data):
            return cls.from_array(decode_pnm(data))
        if is_tiff(data):
            return cls.from_array(decode_tiff(data))
        return cls.from_array(_profiled_rgba(data, profile, intent))

    def keep_source(self, data: bytes) -> Pixels:
        """Remember the JPEG file these pixels were decoded from, to embed it unchanged.

        While the pixels stay exactly as decoded (and opaque), :meth:`svg_value` writes the
        original JPEG bytes instead of re-encoding, so a photo keeps its file size. Any edit to
        the color or alpha falls back to PNG. Ignored for other formats and for JPEGs whose
        EXIF orientation would make viewers rotate them.

        Parameters
        ----------
        data : bytes
            The file contents the pixels were decoded from.

        Returns
        -------
        Pixels
            This object.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> jpeg = svg.Pixels.from_array(np.zeros((8, 8, 3))).encode("jpeg")
        >>> px = svg.Pixels.decode(jpeg).keep_source(jpeg)
        >>> px.svg_value().startswith("data:image/jpeg;base64,")
        True
        >>> px.color = px.color.lighten(0.5)
        >>> px.svg_value().startswith("data:image/png;base64,")
        True
        """
        if data[:3] == JPEG_MAGIC and _jpeg_orientation(data) == 1:
            self._original = bytes(data)
            self._digest = self._fingerprint()
        return self

    def embed_as(self, format: str = "png", *, quality: int = 90) -> Pixels:
        """Choose how :meth:`svg_value` writes the pixels.

        Parameters
        ----------
        format : {"png", "jpeg"}, optional
            ``"jpeg"`` embeds a lossy JPEG at `quality`, much smaller for photos; pixels with
            transparency stay PNG because JPEG has no alpha. Defaults to ``"png"``.
        quality : int, optional
            JPEG quality, 1 to 100. Defaults to 90.

        Returns
        -------
        Pixels
            This object.

        Raises
        ------
        ValueError
            If `format` is not ``"png"`` or ``"jpeg"``, or `quality` is outside 1 to 100.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((8, 8, 3))).embed_as("jpeg", quality=80).svg_value()[:23]
        'data:image/jpeg;base64,'
        """
        name = {"jpg": "jpeg"}.get(format.lower(), format.lower())
        if name not in ("png", "jpeg"):
            raise ValueError(f"embedded images can be 'png' or 'jpeg', got {format!r}")
        if not 1 <= quality <= 100:
            raise ValueError(f"quality must be 1 to 100, got {quality}")
        self._embed = None if name == "png" else int(quality)
        return self

    def _unedited_source(self) -> bytes | None:
        """The JPEG file from :meth:`keep_source` while the pixels are opaque and exactly as decoded."""
        if self._original is not None and self._opaque() and self._fingerprint() == self._digest:
            return self._original
        return None

    def _fingerprint(self) -> bytes:
        return hashlib.blake2b(np.ascontiguousarray(self._raw()).data, digest_size=16).digest()

    def _opaque(self) -> bool:
        return bool(np.isscalar(self.alpha) and self.alpha == 1.0)

    def _load(self) -> None:
        if self._color is None:
            assert self._source is not None
            loaded = Pixels.decode(_data_uri_bytes(self._source))
            self._color, self._alpha = loaded._color, loaded._alpha

    def _raw(self) -> np.ndarray:
        """The stored ``float32`` ``(H, W, 1|3)`` sRGB channels, editable in place."""
        self._load()
        assert self._color is not None
        return self._color

    @property
    def color(self) -> Color:
        """The pixels as a ``(H, W)`` sRGB :class:`~svgwriter.Color` with their alpha, for colour maths.

        The color is bound to the pixels: writes through it (``pixels.color[mask] = "red"``,
        ``pixels.color[..., 2] = 0``, ``pixels.color.alpha[mask] = 0.5``) edit the pixels. Assign a
        ``(H, W)`` color in any space to replace them; its alpha replaces theirs when it has one.
        ``np.asarray(pixels.color)`` is the channels, with alpha last when translucent. Grey pixels are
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
        if raw.shape[2] == 1:
            raw = self._color = np.ascontiguousarray(np.repeat(raw, 3, axis=2))
        alpha = self._alpha
        if isinstance(alpha, np.ndarray):
            plane: Any = alpha[..., 0]
        else:
            plane = None if alpha == 1.0 else float(alpha)
        return bound_colors(raw, plane, "srgb", self)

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
        self._color, self._alpha = replaced._color, replaced._alpha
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
        """Pixel ``(rows, columns)``.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((2, 3, 3))).shape
        (2, 3)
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
        color = self._raw()
        rgb = np.repeat(color, 3, axis=2) if color.shape[2] == 1 else color
        alpha = np.broadcast_to(np.asarray(self.alpha, dtype=np.float32), rgb.shape[:2] + (1,))
        return np.concatenate([rgb, alpha], axis=2)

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
        copy = Pixels(np.array(self._color), alpha)
        copy._original, copy._digest, copy._embed = self._original, self._digest, self._embed
        return copy

    def encode(self, format: str = "png", *, quality: int = 90) -> bytes:
        """Encode the pixels as an image file.

        Parameters
        ----------
        format : {"png", "jpeg", "webp", "bmp", "gif", "ppm"}, optional
            Output format. Defaults to ``"png"``.
        quality : int, optional
            Compression quality for lossy formats; ignored by BMP, GIF and PPM. Defaults to 90.

        Returns
        -------
        bytes
            The encoded file contents.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((2, 2, 3))).encode()[1:4]
        b'PNG'
        """
        from ...._internal._codecs._encoders import ENCODERS
        from ...._internal._codecs._rgba import to_uint8
        from ....ops.render import encode

        encoder = ENCODERS.get(format.lower())
        if encoder is not None:
            return encoder(to_uint8(self.rgba()))
        return encode(self.rgba(), format, quality=quality)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Pixels):
            return NotImplemented
        if self._color is None and other._color is None:
            return self._source == other._source
        return bool(np.array_equal(self._raw(), other._raw()) and np.array_equal(self.alpha, other.alpha))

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

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """Serialize as a ``data:`` URI.

        Parameters
        ----------
        precision : int, optional
            Unused; present for the attribute-value protocol. Defaults to
            the library default.

        Returns
        -------
        str
            A base64 ``data:`` URI: the original if never decoded, the original JPEG
            bytes for unedited JPEG pixels, a JPEG if requested with :meth:`embed_as`
            (opaque pixels only), else a PNG.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.Pixels.from_array(np.zeros((1, 1, 3))).svg_value()[:30]
        'data:image/png;base64,iVBORw0K'
        """
        if self._color is None and self._source is not None:
            return self._source
        if self._embed is not None and self._opaque():
            return _data_uri("image/jpeg", self.encode("jpeg", quality=self._embed))
        if (original := self._unedited_source()) is not None:
            return _data_uri("image/jpeg", original)
        return _data_uri("image/png", self.encode("png"))

    def __repr__(self) -> str:
        rows, columns = self.shape
        return f"Pixels({rows}x{columns}, channels={self._raw().shape[2]}, opaque={np.isscalar(self.alpha) and self.alpha == 1.0})"


def _data_uri(mime: str, data: bytes) -> str:
    return f"{DATA_URI_PREFIX}{mime};base64," + base64.b64encode(data).decode("ascii")


def _jpeg_orientation(data: bytes) -> int:
    """EXIF orientation of a JPEG (1 when absent or unreadable): viewers rotate other values, decoded pixels are not."""
    position = 2
    while position + 4 <= len(data) and data[position] == 0xFF:
        marker = data[position + 1]
        if marker == 0xDA:
            break
        length = struct.unpack(">H", data[position + 2:position + 4])[0]
        segment = data[position + 4:position + 2 + length]
        if marker == 0xE1 and segment[:6] == b"Exif\0\0":
            tiff = segment[6:]
            order = "<" if tiff[:2] == b"II" else ">"
            try:
                entries = struct.unpack(order + "I", tiff[4:8])[0]
                count = struct.unpack(order + "H", tiff[entries:entries + 2])[0]
                for index in range(count):
                    start = entries + 2 + 12 * index
                    tag, _, _, value = struct.unpack(order + "HHIH2x", tiff[start:start + 12])
                    if tag == 0x0112:
                        return value
            except struct.error:
                return 1
        position += 2 + length
    return 1


def _profiled_rgba(data: bytes, profile: bytes | str | None, intent: str | None) -> np.ndarray:
    from ...._internal._color._icc import load_profile, pixels_to_srgb
    from ...._internal._color._icc_constants import AUTO_PROFILE, SRGB_PROFILE
    from ...._internal._color._icc_embedded import embedded_profile

    if isinstance(profile, str):
        if profile.strip().lower() == SRGB_PROFILE:
            return skia_rgba(data, managed=False)
        if profile.strip().lower() != AUTO_PROFILE:
            raise ValueError(f"profile must be ICC bytes, 'sRGB' or 'auto', got {profile!r}")
        profile = None
    source = profile if profile is not None else embedded_profile(data)
    parsed = load_profile(source) if source is not None else None
    if parsed is None:
        return skia_rgba(data, managed=True)
    converted = pixels_to_srgb(parsed, skia_rgba(data, managed=False), intent)
    return converted if converted is not None else skia_rgba(data, managed=True)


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


def _data_uri_bytes(uri: str) -> bytes:
    header, _, payload = uri.partition(",")
    if ";base64" not in header:
        raise ValueError("only base64 data URIs can be decoded")
    return base64.b64decode(payload)
