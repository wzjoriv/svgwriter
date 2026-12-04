"""
TIFF out: RGBA, or CMYK through an ICC profile for print.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import PX_PER_INCH
from ..._constants import PRIORITY_BINARY, TIFF_MAGICS
from ..._format import Format
from .._units import dpi_scale

if TYPE_CHECKING:
    from ...._internal._color._icc_output import IccLike, RenderingIntent
    from ....document import Document
    from ....types import ColorLike

__all__ = ["tiff"]


def tiff(document: Document, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None, padding: float = 0.0,
         background: ColorLike | None = None, dpi: float | None = None,
         units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
         intent: RenderingIntent | None = None) -> bytes:
    """TIFF: lossless RGBA, or CMYK separations through a CMYK ICC profile.

    Parameters
    ----------
    document : Document
        The drawing.
    scale, pixels, padding, background : optional
        As for PNG. A CMYK file has no transparency, so `background` defaults to white for it.
    dpi : float, optional
        Pixels per printed inch instead of `scale`; written as the file's resolution. Defaults to None.
    units_per_inch : float, optional
        User units per inch of a page sized in plain numbers: 72 makes one unit one point. Sizes in
        ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96 (CSS).
    icc : {"srgb", "display-p3"} or bytes, optional
        Output profile, embedded in the file: ``"srgb"`` tags the pixels as sRGB,
        ``"display-p3"`` or RGB profile bytes convert them, and CMYK profile bytes (a press or
        printer profile) write CMYK ink. Defaults to None, untagged sRGB.
    intent : {"relative-colorimetric", "perceptual", "saturation", "absolute-colorimetric"}, optional
        How colours outside the profile's range are brought in. Defaults to None, relative
        colorimetric with black point compensation.

    Returns
    -------
    bytes
        The TIFF file, deflate-compressed.

    Raises
    ------
    ValueError
        If `icc` is not a readable RGB or CMYK profile, or `intent` is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(8, 4)
    >>> _ = doc.rect(0, 0, 8, 4, fill="teal")
    >>> svg.export.export(doc, "tiff", dpi=300)[:4]
    b'II*\\x00'
    """
    from ...._internal._codecs._rgba import to_uint8
    from ...._internal._codecs._tiff import encode_tiff

    if dpi is not None:
        scale = dpi_scale(document, dpi, units_per_inch)
    if isinstance(pixels, int):
        pixels = (pixels, pixels)
    from ...._internal._color._icc_output import print_intent

    print_intent(intent)
    target = None
    if icc is not None:
        from ...._internal._color._icc_output import output_profile

        target = output_profile(icc)
    cmyk = target is not None and target.space == "CMYK"
    if cmyk and background is None:
        background = "white"
    image = to_uint8(document.rasterize(scale=scale, pixels=pixels, padding=padding, background=background))
    if target is not None:
        from ...._internal._color._icc_output import to_profile

        image = to_profile(image, target, intent)
    return encode_tiff(image, "CMYK" if cmyk else "RGB", dpi=dpi if dpi is not None else scale * PX_PER_INCH,
                       profile=None if target is None else target.data)


def read_tiff(data: bytes) -> Document:
    """A TIFF image as a document holding one embedded ``<image>`` at its pixel size.

    Parameters
    ----------
    data : bytes
        A baseline 8-bit TIFF: grey, RGB, RGBA or CMYK, uncompressed, PackBits or deflate.

    Returns
    -------
    Document
        A document whose only child is the ``<image>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.formats.reader(".tiff").read(svg.export.export(svg.Document(4, 2), "tiff"))
    >>> doc.root.view_box.width, len(doc)
    (4, 1)
    """
    from ....model.elements.structure import Pixels
    from . import _image_document

    return _image_document(Pixels.decode(data))


class TiffFormat(Format, name="tiff", extensions=(".tif", ".tiff"), priority=PRIORITY_BINARY):
    def write(self, document: Document, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None,
              padding: float = 0.0, background: ColorLike | None = None, dpi: float | None = None,
              units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
              intent: RenderingIntent | None = None, **options: Any) -> bytes:
        """TIFF: lossless RGBA, or CMYK separations through a CMYK ICC profile."""
        return tiff(document, scale=scale, pixels=pixels, padding=padding, background=background, dpi=dpi,
                    units_per_inch=units_per_inch, icc=icc, intent=intent, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """A TIFF image as a document holding one embedded ``<image>`` at its pixel size."""
        return read_tiff(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """The ``II*\\0`` or ``MM\\0*`` byte-order mark."""
        return data[:4] in TIFF_MAGICS
