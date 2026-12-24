"""
Image files for :class:`~svgwriter.model.elements.structure.Pixels`: decoding, encoding and the ``data:`` URI
written for ``<image>``.
"""

from __future__ import annotations

import base64
import hashlib
from typing import TYPE_CHECKING, cast

from ...._internal._codecs._skia import skia_rgba
from ...._internal._constants import DEFAULT_PRECISION
from ...._internal._lazy import lazy_numpy
from ._constants import DATA_URI_PREFIX, JPEG_MAGIC

if TYPE_CHECKING:
    import numpy as np

    from ....types import AlphaLike, ArrayLike
    from ...color import ColorSpace
    from ._pixels import Pixels
else:
    np = lazy_numpy(globals())

__all__ = ["PixelFiles", "data_uri_bytes"]


class PixelFiles:
    """Decoding image files into pixels and writing pixels back as files and ``data:`` URIs."""

    __slots__ = ()

    if TYPE_CHECKING:
        _color: np.ndarray | None
        _source: str | None
        _original: bytes | None
        _digest: bytes | None
        _embed: int | None
        _space: ColorSpace

        @classmethod
        def from_array(cls, array: ArrayLike, alpha: AlphaLike | None = None, *, space: str = "srgb",
                       profile: bytes | None = None) -> Pixels: ...
        def _raw(self) -> np.ndarray: ...
        def _opaque(self) -> bool: ...
        def rgba(self) -> np.ndarray: ...

    @classmethod
    def decode(cls, data: bytes, *, profile: bytes | str | None = None, intent: str | None = None) -> Pixels:
        """Decode encoded image bytes.

        Embedded color information (ICC profile, PNG ``gAMA``/``cHRM``) is applied, so the
        pixels look as the file intends. ICC profiles go through LittleCMS. A CMYK TIFF keeps its
        ink values, in the space of its embedded profile (or `profile`), or ``"cmyk"`` without one.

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
            pixels, space, embedded = decode_tiff(data)
            if space != "CMYK":
                rgba = pixels if pixels.shape[2] == 4 else np.concatenate(
                    [pixels, np.full(pixels.shape[:2] + (1,), 255, np.uint8)], axis=2)
                return cls.from_array(_in_srgb(rgba, embedded, profile, intent))
            chosen = profile if isinstance(profile, bytes) else embedded
            return cls.from_array(pixels, space="cmyk") if chosen is None else cls.from_array(pixels, profile=chosen)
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
        return cast("Pixels", self)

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
        return cast("Pixels", self)

    def _unedited_source(self) -> bytes | None:
        """The JPEG file from :meth:`keep_source` while the pixels are opaque and exactly as decoded."""
        if self._original is not None and self._opaque() and self._fingerprint() == self._digest:
            return self._original
        return None

    def _fingerprint(self) -> bytes:
        return hashlib.blake2b(np.ascontiguousarray(self._raw()).data, digest_size=16).digest()

    def encode(self, format: str = "png", *, quality: int = 90) -> bytes:
        """Encode the pixels as an image file.

        Parameters
        ----------
        format : {"png", "jpeg", "webp", "bmp", "gif", "ppm", "tiff"}, optional
            Output format. Defaults to ``"png"``. A TIFF of CMYK pixels holds their ink values and
            profile; every other format holds the sRGB view.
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
        from ....ops._render import encode

        if format.lower() in ("tif", "tiff"):
            return self._tiff()
        encoder = ENCODERS.get(format.lower())
        if encoder is not None:
            return encoder(to_uint8(self.rgba()))
        return encode(self.rgba(), format, quality=quality)

    def _tiff(self) -> bytes:
        """A TIFF: CMYK ink with its profile for ink pixels, else RGB(A) from the sRGB view."""
        from ...._internal._codecs._rgba import to_uint8
        from ...._internal._codecs._tiff import encode_tiff
        from ...._internal._constants import PX_PER_INCH

        space = self._space
        ink = space.device and space.size == 4 and (space.profile is None or space.channels[-1] in ("k", "black"))
        if not ink:
            rgba = to_uint8(self.rgba())
            return encode_tiff(rgba[..., :3] if self._opaque() else rgba, dpi=PX_PER_INCH)
        values = np.clip(np.rint(self._raw() * 255), 0, 255).astype(np.uint8)
        if not self._opaque():
            values = np.concatenate([values, to_uint8(self.rgba())[..., 3:]], axis=2)
        return encode_tiff(values, "CMYK", dpi=PX_PER_INCH,
                           profile=space.profile.to_bytes() if space.profile is not None else None)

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


def _data_uri(mime: str, data: bytes) -> str:
    return f"{DATA_URI_PREFIX}{mime};base64," + base64.b64encode(data).decode("ascii")


def _jpeg_orientation(data: bytes) -> int:
    """EXIF orientation of a JPEG (1 when absent or unreadable): viewers rotate other values, decoded pixels are not."""
    from ...._internal._codecs._codec_constants import EXIF_TAGS
    from ...._internal._codecs._raster_info import exif_fields

    return exif_fields(data).get(EXIF_TAGS["orientation"], (1,))[0]


def _profile_choice(profile: bytes | str | None) -> bytes | str | None:
    """*profile* as ICC bytes, ``"srgb"`` (the stored values as sRGB) or None (the file's own profile)."""
    from ...._internal._color._icc_constants import AUTO_PROFILE, SRGB_PROFILE

    if isinstance(profile, str):
        if profile.strip().lower() == SRGB_PROFILE:
            return SRGB_PROFILE
        if profile.strip().lower() != AUTO_PROFILE:
            raise ValueError(f"profile must be ICC bytes, 'sRGB' or 'auto', got {profile!r}")
        return None
    return profile


def _in_srgb(rgba: np.ndarray, embedded: bytes | None, profile: bytes | str | None, intent: str | None) -> np.ndarray:
    """Decoded ``uint8`` RGBA in the chosen profile (*profile*, else *embedded*) converted to sRGB."""
    from ...._internal._color._icc import load_profile, pixels_to_srgb

    choice = _profile_choice(profile)
    source = embedded if choice is None else choice
    parsed = load_profile(source) if isinstance(source, bytes) else None
    converted = pixels_to_srgb(parsed, rgba, intent) if parsed is not None else None
    return rgba if converted is None else converted


def _profiled_rgba(data: bytes, profile: bytes | str | None, intent: str | None) -> np.ndarray:
    from ...._internal._color._icc import load_profile, pixels_to_srgb
    from ...._internal._color._icc_embedded import embedded_profile

    choice = _profile_choice(profile)
    if isinstance(choice, str):
        return skia_rgba(data, managed=False)
    source = choice if choice is not None else embedded_profile(data)
    parsed = load_profile(source) if source is not None else None
    if parsed is None:
        return skia_rgba(data, managed=True)
    converted = pixels_to_srgb(parsed, skia_rgba(data, managed=False), intent)
    return converted if converted is not None else skia_rgba(data, managed=True)


def data_uri_bytes(uri: str) -> bytes:
    header, _, payload = uri.partition(",")
    if ";base64" not in header:
        raise ValueError("only base64 data URIs can be decoded")
    return base64.b64decode(payload)

