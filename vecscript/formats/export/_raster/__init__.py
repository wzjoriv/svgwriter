"""
Raster formats, each read and written: PNG (and APNG), JPEG, WebP, BMP, GIF, PNM and TIFF, and the ICO and ICNS
icon families.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import DEFAULT_QUALITY, PX_PER_INCH
from ...._internal._magic import BMP_MAGIC, PNG_SIGNATURE
from ..._constants import (
    BMP_HEADER_SIZES,
    BMP_SNIFF_SIZE,
    GIF_MAGICS,
    ICNS_MAGIC,
    ICO_HEADER_SIZE,
    ICO_MAGIC,
    JPEG_MAGIC,
    PNM_RE,
    PRIORITY_BINARY,
    WEBP_MAGIC,
)
from ..._format import FORMATS, Format

# Import to register the TIFF format
from . import _tiff  # noqa: F401
from ._constants import DEFAULT_GIF_FPS, NO_ICC, RASTER_LIMITS, RENAMED_RASTER_FORMATS
from ._read import page_document, read_pnm, read_raster
from ._write import gif, raster_writer, refusals

if TYPE_CHECKING:
    from ....document import Document
    from ....types import ColorLike

__all__ = ["BmpFormat", "GifFormat", "IcnsFormat", "IcoFormat", "JpegFormat", "PngFormat", "PnmFormat", "WebpFormat",
           "page_document"]


class PngFormat(Format, name="png", mime="image/png", mimes=("image/apng",), extensions=(".png", ".apng"), extension_options={".apng": {"animate": True}},
                limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """PNG: lossless pixels with transparency, an APNG of the SMIL animation with ``animate=True``."""

    write = staticmethod(raster_writer("png"))

    def read(self, data: bytes, *, frame: int | None = None) -> Document:
        """A PNG or APNG at its physical size, with its title and description; an APNG as one image per frame."""
        return read_raster(data, frame=frame)

    def recognizes(self, data: bytes) -> bool:
        """The PNG signature."""
        return data.startswith(PNG_SIGNATURE)


class JpegFormat(Format, name="jpeg", mime="image/jpeg", mimes=("image/jpg", "image/pjpeg"), extensions=(".jpg", ".jpeg"), limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """JPEG: lossy pixels on a white background, at ``quality``."""

    write = staticmethod(raster_writer("jpeg"))
    refused_options = refusals("jpeg")

    def read(self, data: bytes) -> Document:
        """A JPEG at its physical size, embedded as its own bytes until its pixels change."""
        return read_raster(data)

    def recognizes(self, data: bytes) -> bool:
        """The JPEG start-of-image marker."""
        return data.startswith(JPEG_MAGIC)


class WebpFormat(Format, name="webp", mime="image/webp", extensions=(".webp",), limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """WebP: lossy or (``quality=100``) lossless pixels, an animated WebP with ``animate=True``."""

    write = staticmethod(raster_writer("webp"))
    refused_options = refusals("webp")

    def read(self, data: bytes, *, frame: int | None = None) -> Document:
        """A WebP image; an animated one as one image per frame."""
        return read_raster(data, frame=frame)

    def recognizes(self, data: bytes) -> bool:
        """The RIFF header of a WebP file."""
        return data[:4] == WEBP_MAGIC[0] and data[8:12] == WEBP_MAGIC[1]


class BmpFormat(Format, name="bmp", mime="image/bmp", mimes=("image/x-bmp", "image/x-ms-bmp"), extensions=(".bmp",), limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """BMP: 32-bit pixels with transparency."""

    write = staticmethod(raster_writer("bmp"))
    refused_options = refusals("bmp")

    def read(self, data: bytes) -> Document:
        """A BMP image at its physical size."""
        return read_raster(data)

    def recognizes(self, data: bytes) -> bool:
        """The ``BM`` signature followed by a known header size."""
        return (data[:2] == BMP_MAGIC and len(data) >= BMP_SNIFF_SIZE
                and int.from_bytes(data[14:18], "little") in BMP_HEADER_SIZES)


class GifFormat(Format, name="gif", mime="image/gif", extensions=(".gif",), animated=True, limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """GIF: a still image, or an animated GIF of the document's SMIL animation."""

    refused_options = {"icc": NO_ICC}

    def write(self, document: Document, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None,
              padding: float = 0.0, background: ColorLike | None = None, animate: bool | None = None,
              fps: float = DEFAULT_GIF_FPS, duration: float | None = None, loop: int = 0,
              quality: int = DEFAULT_QUALITY, dpi: float | None = None, units_per_inch: float = PX_PER_INCH,
              processes: int | None = 1) -> bytes:
        """GIF: a still image, or an animated GIF of the document's SMIL animation."""
        return gif(document, scale=scale, pixels=pixels, padding=padding, background=background, animate=animate,
                   fps=fps, duration=duration, loop=loop, quality=quality, dpi=dpi, units_per_inch=units_per_inch,
                   processes=processes)

    def read(self, data: bytes, *, frame: int | None = None) -> Document:
        """A GIF image; an animated one as one image per frame, shown in turn."""
        return read_raster(data, frame=frame)

    def recognizes(self, data: bytes) -> bool:
        """The ``GIF87a`` or ``GIF89a`` signature."""
        return data.startswith(GIF_MAGICS)


class PnmFormat(Format, name="pnm", mime="image/x-portable-anymap", mimes=("image/x-portable-pixmap", "image/x-portable-graymap", "image/x-portable-bitmap"), extensions=(".ppm", ".pgm", ".pnm"), read_extensions=(".pbm",),
                limits=RASTER_LIMITS, raster=True, priority=PRIORITY_BINARY):
    """Netpbm: PPM out (PGM when the drawing is gray), PBM, PGM and PPM in."""

    write = staticmethod(raster_writer("ppm"))
    refused_options = refusals("ppm")

    def read(self, data: bytes) -> Document:
        """A PBM, PGM or PPM file as a document holding one embedded ``<image>`` at its pixel size."""
        return read_pnm(data)

    def recognizes(self, data: bytes) -> bool:
        """A ``P1`` to ``P6`` magic number followed by the width and height."""
        return PNM_RE.match(data) is not None


class IcoFormat(Format, name="ico", mime="image/vnd.microsoft.icon", mimes=("image/x-icon",), extensions=(".ico",), write_options=(f"{__name__}._icons:to_ico",),
                raster=True, priority=PRIORITY_BINARY):
    """Windows icon: square PNGs at ``sizes`` (16..256, ``padding`` in drawing units)."""

    def write(self, document: Document, **options: Any) -> bytes:
        """Windows icon: square PNGs at ``sizes`` (16..256, ``padding`` in drawing units)."""
        from ._icons import to_ico

        return to_ico(document, **options)

    def read(self, data: bytes) -> Document:
        """The largest image in the icon."""
        from ._icons import read_icon

        return read_icon(data)

    def recognizes(self, data: bytes) -> bool:
        """The ICO header with at least one image."""
        return data[:4] == ICO_MAGIC and len(data) > ICO_HEADER_SIZE and int.from_bytes(data[4:6], "little") > 0


class IcnsFormat(Format, name="icns", mime="image/icns", mimes=("image/x-icns",), extensions=(".icns",), write_options=(f"{__name__}._icons:to_icns",),
                 raster=True, priority=PRIORITY_BINARY):
    """macOS icon family: PNGs at ``sizes`` (16..1024) under standard and Retina types."""

    def write(self, document: Document, **options: Any) -> bytes:
        """macOS icon family: PNGs at ``sizes`` (16..1024) under standard and Retina types."""
        from ._icons import to_icns

        return to_icns(document, **options)

    def read(self, data: bytes) -> Document:
        """The largest image in the icon family."""
        from ._icons import read_icon

        return read_icon(data)

    def recognizes(self, data: bytes) -> bool:
        """The ``icns`` tag."""
        return data[:4] == ICNS_MAGIC


FORMATS.renamed.update(RENAMED_RASTER_FORMATS)
