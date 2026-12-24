"""
Raster files in: one ``<image>`` at the file's physical size, with its title and description, or one ``<image>``
per frame of an animation, shown in turn by SMIL.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import PX_PER_INCH
from ...._internal._magic import PNG_SIGNATURE
from ...._internal._messages import count
from ._constants import ANIMATION_MIN_DELAY, ANIMATION_SHORT_DELAY, KEY_TIME_DIGITS

if TYPE_CHECKING:
    from ...._internal._codecs._raster_info import RasterInfo
    from ....document import Document

__all__ = ["page_document", "read_pnm", "read_raster", "read_tiff"]


def read_raster(data: bytes, *, frame: int | None = None) -> Document:
    """A PNG, JPEG, WebP, GIF or BMP file as a document: its pixels, or every frame of an animation.

    The page has the file's physical size (its pixels at the resolution it states, else 96 per inch) with
    a ``viewBox`` counting pixels, so drawing on top works in pixels; a stated resolution is also kept as
    the export resolution, so saving the document as a raster again gives the same pixel count. The
    file's title and description (PNG) become the document's ``<title>`` and ``<desc>``. An unedited JPEG
    is embedded as its own bytes.

    Parameters
    ----------
    data : bytes
        The file contents.
    frame : int, optional
        The frame of an animated GIF, APNG or WebP to read alone. Defaults to None: an animation comes in
        as one ``<image>`` per frame, each shown for its own delay by a discrete SMIL animation, repeating
        as the file says; a still image as its one ``<image>``.

    Returns
    -------
    Document
        The document.

    Raises
    ------
    ValueError
        If the data cannot be decoded, or *frame* is not a frame of the file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(20, 10)
    >>> _ = doc.accessible_title("Badge")
    >>> back = read_raster(doc.export("png", dpi=192))
    >>> back.root.width, back.view_box.width, back.root.children[0].children
    (20.0, 40, ['Badge'])
    >>> ball = doc.circle(2, 5, 2)
    >>> _ = ball.add(svg.Animate(attribute_name="cx", from_=2, to=18, dur=1))
    >>> len(read_raster(doc.export("gif", fps=4)).root.find_all(svg.Image))
    4
    """
    from ...._internal._codecs._raster_info import raster_info
    from ....model.elements.structure import Pixels

    info = raster_info(data)
    animation = _animation(data)
    if animation is None:
        if frame not in (None, 0):
            raise ValueError(f"the image has one frame, so frame={frame} does not exist")
        return _still(Pixels.decode(data).keep_source(data), info)
    frames, seconds, plays = animation
    if frame is None:
        return _animated(frames, seconds, plays, info)
    if not -len(frames) <= frame < len(frames):
        raise ValueError(f"the animation has {count(len(frames), 'frame')}, so frame={frame} does not exist")
    return _still(Pixels.from_array(frames[frame]), info)


def read_pnm(data: bytes) -> Document:
    """A PBM, PGM or PPM file as a document holding one embedded ``<image>`` at its pixel size.

    Parameters
    ----------
    data : bytes
        P1 to P6 file contents, ASCII or binary.

    Returns
    -------
    Document
        A document whose only child is the ``<image>``.

    Raises
    ------
    ValueError
        If the data is not a valid PNM file.

    Examples
    --------
    >>> doc = read_pnm(b"P2\\n2 1\\n255\\n0 255\\n")
    >>> doc.view_box.width, len(doc)
    (2, 1)
    """
    from ...._internal._codecs._pnm import decode_pnm
    from ...._internal._codecs._raster_info import RasterInfo
    from ....model.elements.structure import Pixels

    return _still(Pixels.from_array(decode_pnm(data)), RasterInfo())


def read_tiff(data: bytes, *, page: int | None = 0) -> Document | list[Document]:
    """A TIFF file as documents, one per page: each holds its image at its physical size.

    Parameters
    ----------
    data : bytes
        A baseline 8-bit TIFF: gray, RGB, RGBA or CMYK, uncompressed, PackBits or deflate. RGB pages
        with an ICC profile are converted to sRGB; CMYK pages keep their ink in their profile.
    page : int, optional
        The page to read. Defaults to 0; None reads every page.

    Returns
    -------
    Document or list of Document
        The page, or every page when *page* is None. A page's name and description become the
        document's ``<title>`` and ``<desc>``.

    Raises
    ------
    ValueError
        If the file cannot be decoded, or *page* is not a page of the file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> pages = read_tiff(svg.Document.export_all([svg.Document(4, 2), svg.Document(3, 3)], "tiff"), page=None)
    >>> [doc.view_box.width for doc in pages]
    [4, 3]
    """
    from ...._internal._codecs._raster_info import RasterInfo
    from ...._internal._codecs._tiff import decode_tiff_pages

    pages = decode_tiff_pages(data, limit=None if page is None or page < 0 else page + 1)
    if page is not None and not -len(pages) <= page < len(pages):
        raise ValueError(f"the TIFF file has {count(len(pages), 'page')}, so page={page} does not exist")
    chosen = pages if page is None else [pages[page]]
    documents = [_still(_tiff_pixels(found), RasterInfo(found.dpi, found.name, found.description)) for found in chosen]
    return documents if page is None else documents[0]


def page_document(columns: int, rows: int, info: RasterInfo) -> Document:
    """An empty page showing *columns* by *rows* pixels at the physical size *info* states.

    The page measures the pixels at the stated resolution (96 per inch when none), its ``viewBox`` counts
    pixels, and a resolution other than 96 is kept as the export resolution; the title and description become
    the root's ``<title>`` and ``<desc>``. Readers of pictures and video share it.

    Examples
    --------
    >>> from svgwriter._internal._codecs._raster_info import RasterInfo
    >>> page = page_document(200, 100, RasterInfo((192.0, 192.0), "Logo", None))
    >>> page.root.width, page.view_box.width, page.root.children[0].children
    (100.0, 200, ['Logo'])
    """
    from ....document import Document
    from ...inkscape import ExportHints, set_export_hints

    dpi = info.dpi
    width, height = (columns, rows) if dpi is None else (columns * PX_PER_INCH / dpi[0], rows * PX_PER_INCH / dpi[1])
    document = Document(width, height)
    document.root.view_box = (0, 0, columns, rows)
    if dpi is not None and dpi[0] != PX_PER_INCH:
        set_export_hints(document, ExportHints(dpi=dpi[0]))
    if info.title:
        document.accessible_title(info.title)
    if info.description:
        document.accessible_description(info.description)
    return document


def _animation(data: bytes) -> tuple[list[Any], list[float], int] | None:
    """The frames of an animated PNG, GIF or WebP, or None for a still image."""
    if data.startswith(PNG_SIGNATURE):
        from ...._internal._codecs._apng import apng_frames

        return apng_frames(data)
    from ...._internal._codecs._skia import skia_frames

    return skia_frames(data)


def _tiff_pixels(page: Any) -> Any:
    """The pixels of one decoded TIFF page, in sRGB (CMYK kept as ink in its profile)."""
    import numpy as np

    from ...._internal._color._icc import load_profile, pixels_to_srgb
    from ....model.elements.structure import Pixels

    if page.space == "CMYK":
        if page.profile is None:
            return Pixels.from_array(page.pixels, space="cmyk")
        return Pixels.from_array(page.pixels, profile=page.profile)
    pixels = page.pixels
    if pixels.shape[2] == 3:
        pixels = np.concatenate([pixels, np.full(pixels.shape[:2] + (1,), 255, np.uint8)], axis=2)
    parsed = load_profile(page.profile) if page.profile is not None else None
    converted = pixels_to_srgb(parsed, pixels, None) if parsed is not None else None
    return Pixels.from_array(pixels if converted is None else converted)


def _still(pixels: Any, info: RasterInfo) -> Document:
    """A page holding *pixels* as one ``<image>``."""
    from ....model.elements.structure import Image

    rows, columns = pixels.shape
    document = page_document(columns, rows, info)
    document.add(Image(pixels, 0, 0, columns, rows))
    return document


def _animated(frames: list[Any], seconds: list[float], plays: int, info: RasterInfo) -> Document:
    """A page showing *frames* in turn, each for its *seconds*, *plays* times (0 forever)."""
    from ....model.elements.animation import Animate
    from ....model.elements.structure import Image

    rows, columns = frames[0].shape[:2]
    document = page_document(columns, rows, info)
    delays = [ANIMATION_SHORT_DELAY if delay < ANIMATION_MIN_DELAY else delay for delay in seconds]
    total = sum(delays)
    start = 0.0
    for index, (pixels, delay) in enumerate(zip(frames, delays, strict=True)):
        begin, end = round(start / total, KEY_TIME_DIGITS), round((start + delay) / total, KEY_TIME_DIGITS)
        values, times = ["hidden", "visible", "hidden"], [0.0, begin, end]
        if begin == 0:
            values, times = values[1:], times[1:]
        if end >= 1:
            values, times = values[:-1], times[:-1]
        image = document.add(Image(pixels, 0, 0, columns, rows, visibility="visible" if index == 0 else "hidden"))
        timing: dict[str, Any] = {"repeat_count": "indefinite"} if plays == 0 else {"repeat_count": plays, "fill": "freeze"}
        image.add(Animate(attribute_name="visibility", values=";".join(values),
                          key_times=";".join(f"{time:g}" for time in times), dur=round(total, KEY_TIME_DIGITS),
                          calc_mode="discrete", **timing))
        start += delay
    return document
