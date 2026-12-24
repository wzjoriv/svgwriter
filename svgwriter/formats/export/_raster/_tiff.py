"""
TIFF in and out: RGBA, or CMYK through an ICC profile for print, one page per document.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._constants import PX_PER_INCH
from ..._constants import PRIORITY_BINARY, TIFF_MAGICS
from ..._format import Format
from ._constants import ANIMATION_OPTIONS, NO_ANIMATION, RASTER_LIMITS

if TYPE_CHECKING:
    from ...._internal._codecs._tiff import TiffPage
    from ...._internal._color._icc_output import IccLike, RenderingIntent
    from ....document import Document
    from ....types import ColorLike

__all__ = ["TiffFormat", "read_tiff", "tiff"]


def tiff(document: Document | Sequence[Document], *, scale: float | None = None, pixels: tuple[int, int] | int | None = None,
         padding: float = 0.0, background: ColorLike | None = None, dpi: float | None = None,
         units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
         intent: RenderingIntent | None = None) -> bytes:
    """TIFF: lossless RGBA, or CMYK separations through a CMYK ICC profile; a list of documents gives one page each.

    Parameters
    ----------
    document : Document or sequence of Document
        The drawing, or several: one page each, every page at its own size.
    scale, pixels, padding, background : optional
        As for PNG. A CMYK file has no transparency, so `background` defaults to white for it.
    dpi : float, optional
        Pixels per printed inch instead of `scale`. Defaults to None. The resolution is written into the
        file either way.
    units_per_inch : float, optional
        User units per inch of a page sized in plain numbers: 72 makes one unit one point. Sizes in
        ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96 (CSS).
    icc : {"srgb", "display-p3"} or bytes, optional
        Output profile, embedded in the file: ``"srgb"`` tags the pixels as sRGB,
        ``"display-p3"`` or RGB profile bytes convert them, and CMYK profile bytes (a press or
        printer profile) write CMYK ink. Defaults to None, untagged sRGB.
    intent : {"relative-colorimetric", "perceptual", "saturation", "absolute-colorimetric"}, optional
        How colors outside the profile's range are brought in. Defaults to None, relative
        colorimetric with black point compensation. Ink and profile colors are not separated: wherever
        one covers a pixel alone, the pixel holds its press ink (black stays on the black plate).

    Returns
    -------
    bytes
        The TIFF file, deflate-compressed; each page names itself and describes itself with the
        document's ``<title>`` and ``<desc>``.

    Raises
    ------
    ValueError
        If `icc` is not a readable RGB or CMYK profile, or `intent` is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(8, 4)
    >>> _ = doc.rect(0, 0, 8, 4, fill="teal")
    >>> doc.export("tiff", dpi=300)[:4]
    b'II*\\x00'
    >>> pages = svg.formats.get("tiff").read(svg.Document.export_all([doc, svg.Document(2, 2)], "tiff"), page=None)
    >>> [page.view_box.width for page in pages]
    [8, 2]
    """
    from ...._internal._codecs._tiff import encode_tiff_pages
    from ...._internal._color._icc_output import print_intent

    print_intent(intent)
    target = None
    if icc is not None:
        from ...._internal._color._icc_output import output_profile

        target = output_profile(icc)
    pages = [document] if not isinstance(document, Sequence) else list(document)
    return encode_tiff_pages([_page(page, target, intent, scale=scale, pixels=pixels, padding=padding,
                                    background=background, dpi=dpi, units_per_inch=units_per_inch) for page in pages])


def read_tiff(data: bytes, *, page: int | None = 0) -> Document | list[Document]:
    """A TIFF page (or with ``page=None`` every page) as a document holding its image at its physical size.

    Parameters
    ----------
    data : bytes
        A baseline 8-bit TIFF: gray, RGB, RGBA or CMYK, uncompressed, PackBits or deflate.
    page : int, optional
        The page to read. Defaults to 0; None reads every page.

    Returns
    -------
    Document or list of Document
        The page, or every page as a list.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.formats.reader(".tiff").read(svg.Document(4, 2).export("tiff"))
    >>> doc.view_box.width, len(doc)
    (4, 1)
    """
    from ._read import read_tiff as read

    return read(data, page=page)


class TiffFormat(Format, name="tiff", mime="image/tiff", extensions=(".tif", ".tiff"), raster=True, priority=PRIORITY_BINARY, multipage=True,
                 limits=RASTER_LIMITS):
    """TIFF: lossless RGBA or CMYK pages, with their resolution, name and description."""

    refused_options = dict.fromkeys(ANIMATION_OPTIONS, NO_ANIMATION)

    def write(self, document: Document | list[Document], *, scale: float | None = None,
              pixels: tuple[int, int] | int | None = None, padding: float = 0.0, background: ColorLike | None = None,
              dpi: float | None = None, units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
              intent: RenderingIntent | None = None) -> bytes:
        """TIFF: lossless RGBA, or CMYK separations through a CMYK ICC profile; a list gives one page each."""
        return tiff(document, scale=scale, pixels=pixels, padding=padding, background=background, dpi=dpi,
                    units_per_inch=units_per_inch, icc=icc, intent=intent)

    def read(self, data: bytes, *, page: int | None = 0) -> Document | list[Document]:
        """A TIFF page as a document holding its image at its physical size; ``page=None`` reads every page."""
        return read_tiff(data, page=page)

    def recognizes(self, data: bytes) -> bool:
        """The ``II*\\0`` or ``MM\\0*`` byte-order mark."""
        return data[:4] in TIFF_MAGICS


def _page(document: Document, target: Any, intent: RenderingIntent | None, *, scale: float | None,
          pixels: tuple[int, int] | int | None, padding: float, background: ColorLike | None, dpi: float | None,
          units_per_inch: float) -> TiffPage:
    """One TIFF page of *document*, in the *target* profile's space when one is given."""
    from ...._internal._codecs._rgba import to_uint8
    from ...._internal._codecs._tiff import TiffPage
    from ._write import described, raster_scale, resolution

    scale = raster_scale(document, scale, pixels, dpi, units_per_inch)
    cmyk = target is not None and target.space == "CMYK"
    if cmyk and background is None:
        background = "white"
    options = {"scale": scale, "pixels": pixels, "padding": padding, "background": background}
    rendered = to_uint8(document.rasterize(**options))
    image = rendered
    if target is not None:
        from ...._internal._color._icc_output import to_profile

        image = to_profile(rendered, target, intent)
    if cmyk and target is not None:
        from ._tiff_images import exact_images

        image = _exact_plates(document, options, rendered, image, target)
        image = exact_images(document, options, rendered, image, target)
    info = described(document, resolution(document, scale, pixels, padding, units_per_inch))
    return TiffPage(image, "CMYK" if cmyk else "RGB", info.dpi, None if target is None else target.data,
                    info.title, info.description)


def _exact_plates(document: Document, options: dict[str, Any], rendered: np.ndarray, separated: np.ndarray,
                  target: Any) -> np.ndarray:
    """*separated* with every pixel fully covered by an ink or profile color set to that color's press ink.

    A second render draws each such color as a stand-in sRGB value; a pixel showing a stand-in there and the
    color's preview in *rendered* is that color alone, while edges, blends and translucent pixels keep their
    separation.
    """
    from ...._internal._codecs._rgba import to_uint8
    from ...._internal._color._icc_output import press_values
    from ...._internal._color._sentinels import device_sentinels

    with device_sentinels([document.root]) as table:
        if table is None:
            return separated
        stand_ins = to_uint8(document.rasterize(**options))
    exact = np.array(separated)
    for number, color in table.colors.items():
        code = np.array([number >> 16, (number >> 8) & 0xFF, number & 0xFF], np.uint8)
        covered = (stand_ins[..., :3] == code).all(axis=-1) & (rendered[..., :3] == color.uint8[:3]).all(axis=-1)
        if covered.any():
            exact[covered] = np.clip(np.rint(np.array(press_values(color, target)) * 255.0), 0, 255).astype(np.uint8)
    return exact
