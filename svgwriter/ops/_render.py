"""
Rasterizing with skia: SVG text, documents and element trees into RGBA arrays.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Final

import numpy as np

from .._internal._backend import lazy_backend, require
from .._internal._constants import DEFAULT_QUALITY
from .._internal._raster_size import raster_size
from .._internal._render._rendering import view_matrix
from ..model.attributes.viewbox import ViewBox
from ..model.units.lengths import Length, Unit
from ._constants import CHANNEL_MAX, ENCODE_FEATURES, FORMATS
from ._raster import make_surface, paint_svg, paint_tree, read_pixels, render_tree

if TYPE_CHECKING:
    import skia as sk

    from ..document import Document
    from ..types import ColorLike
else:
    sk = lazy_backend(globals(), "raster output")

__all__ = [
    "DEFAULT_SIZE",
    "document_size",
    "encode",
    "encode_image",
    "page_size",
    "paint_tree",
    "rasterize",
    "rasterize_prepared",
    "render_frame",
    "render_markup",
    "render_tree",
]

DEFAULT_SIZE: Final = 300.0


def _dimension(value: object, fallback: float) -> float:
    if value is None:
        return fallback
    length = Length.from_string(value)
    return fallback if length.unit is Unit.PERCENT else length.to_user_units()


def document_size(document: Document) -> tuple[float, float]:
    """Canvas size in user units: ``width``/``height``, else the ``viewBox`` size, else 300.

    Percentages resolve against the ``viewBox`` (or 300) since there is no
    surrounding viewport. Sizes are rounded up to whole units.

    Parameters
    ----------
    document : Document
        The document to measure.

    Returns
    -------
    (float, float)
        Width and height in user units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._render import document_size
    >>> document_size(svg.Document(40, 20))
    (40.0, 20.0)
    """
    width, height = page_size(document)
    return float(max(1, math.ceil(width))), float(max(1, math.ceil(height)))


def page_size(document: Document) -> tuple[float, float]:
    """Exact page size in user units (CSS pixels, 96 per inch): ``width``/``height``, else the ``viewBox`` size, else 300.

    Unlike :func:`document_size` the size is not rounded, so vector formats keep the physical
    size: a ``210mm`` wide document is 793.7 user units, 595.28 points.

    Parameters
    ----------
    document : Document
        The document to measure.

    Returns
    -------
    (float, float)
        Width and height in user units.

    See Also
    --------
    document_size : The size rounded up to whole pixels for rasters.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._render import page_size
    >>> [round(v, 2) for v in page_size(svg.Document(210 * svg.mm, 297 * svg.mm))]
    [793.7, 1122.52]
    """
    root = document.root
    box = root.view_box
    return (_dimension(root.get("width"), box.width if box else DEFAULT_SIZE),
            _dimension(root.get("height"), box.height if box else DEFAULT_SIZE))


def render_markup(
    text: str, width: float, height: float, *, scale: float = 1.0, background: ColorLike | None = None
) -> np.ndarray:
    """Render SVG *text* at ``width x height`` user units into an RGBA array with skia's own SVG reader.

    For comparisons against an independent reader; :func:`rasterize` is the public way to draw markup.

    Parameters
    ----------
    text : str
        A complete SVG document.
    width, height : float
        Size in user units; the pixel size is this times *scale*, rounded up.
    scale : float, optional
        Pixels per user unit. Defaults to 1.0.
    background : color, optional
        Painted under the drawing; transparent when omitted. Defaults to None.

    Returns
    -------
    numpy.ndarray
        ``float32`` array of shape ``(rows, columns, 4)``, straight (not
        premultiplied) RGBA in ``0..1``.

    Raises
    ------
    ValueError
        If skia cannot parse the document.

    See Also
    --------
    rasterize : Render a :class:`~svgwriter.Document`, embedded images included.

    Notes
    -----
    Skia's SVG renderer does not load ``<image>`` content; :func:`render_tree`
    and :func:`rasterize` draw embedded images.

    Examples
    --------
    >>> from svgwriter.ops._render import render_markup
    >>> text = (
    ...     '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="2">'
    ...     '<rect width="4" height="2" fill="red"/></svg>'
    ... )
    >>> pixels = render_markup(text, 4, 2)
    >>> pixels.shape
    (2, 4, 4)
    >>> pixels[0, 0].tolist()
    [1.0, 0.0, 0.0, 1.0]
    """
    surface = make_surface(width, height, scale, background)
    paint_svg(surface.getCanvas(), text, width, height)
    return read_pixels(surface)


def rasterize(
    source: Document | str,
    *,
    seconds: float | None = None,
    scale: float = 1.0,
    pixels: tuple[int, int] | int | None = None,
    padding: float = 0.0,
    background: ColorLike | None = None,
    snapshot: bool = False,
) -> Any:
    """Render a document, or SVG markup, into an RGBA array, embedded images included.

    Parameters
    ----------
    source : Document or str
        What to draw: a document, or the text of an SVG file. Its theme and layout groups are applied
        first, as for every output.
    seconds : float, optional
        Draw the moment *seconds* into the animation (SMIL and events applied, as
        :meth:`Document.snapshot <svgwriter.Document.snapshot>`). Defaults to None (the drawing as written).
    scale : float, optional
        Pixels per user unit of the document's size (see :func:`document_size`). Defaults to 1.0.
    pixels : (int, int) or int, optional
        Exact output ``(columns, rows)``, or one int for the longer side (the other follows the
        drawing's aspect); a ``viewBox`` drawing is fitted
        into it and *scale* is ignored. Without a ``viewBox`` this is the
        viewport size in user units. Defaults to None.
    padding : float, optional
        Margin around the drawing in its own (``viewBox``) units; with
        *pixels* the padded drawing is fitted and centered. Defaults to 0.0.
    background : color, optional
        Painted under the drawing; transparent when omitted. Defaults to None.
    snapshot : bool, optional
        Return a ``skia.Image`` instead (no conversion; for encoding). Defaults to False.

    Returns
    -------
    numpy.ndarray or skia.Image
        ``float32`` ``(rows, columns, 4)`` straight RGBA in ``0..1``, or the image when
        *snapshot* is true.

    See Also
    --------
    encode : Encode the pixels as PNG, JPEG or WebP bytes (or ``doc.export("png")``).

    Notes
    -----
    Output is deterministic: the same document gives the same pixels.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(4, 2)
    >>> _ = doc.rect(0, 0, 4, 2, fill="red")
    >>> rasterize(doc).shape
    (2, 4, 4)
    >>> rasterize(doc, pixels=(32, 32), padding=1).shape
    (32, 32, 4)
    >>> rasterize(doc.to_string(), seconds=0.0)[0, 0].tolist()
    [1.0, 0.0, 0.0, 1.0]
    """
    from ..document import Document

    document = Document.from_string(source) if isinstance(source, str) else source
    if seconds is not None:
        document = document.snapshot(seconds)
    return document.rasterize(scale=scale, pixels=pixels, padding=padding, background=background, snapshot=snapshot)


def rasterize_prepared(document: Document, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None,
                       padding: float = 0.0, background: ColorLike | None = None, snapshot: bool = False) -> Any:
    """:func:`rasterize` on a document already prepared for output (theme applied, layout settled).

    The pixels cover the exact page size times *scale*, rounded up once, so a page in millimeters at a given
    resolution gets the pixel count that resolution gives.
    """
    width, height = page_size(document)
    box = document.root.view_box
    padded = None
    if padding:
        base = box or ViewBox(0.0, 0.0, width, height)
        unit = width / base.width if base.width else 1.0
        padded = ViewBox(base.min_x - padding, base.min_y - padding, base.width + 2 * padding,
                         base.height + 2 * padding)
        box, width, height = padded, padded.width * unit, padded.height * unit
    if pixels is not None:
        columns, rows = raster_size(pixels, width, height)
        if box is None:
            width, height, scale = float(columns), float(rows), 1.0
        else:
            scale = min(columns / width, rows / height)
            width, height = columns / scale, rows / scale
    return render_tree(document.root, lambda text: text, width, height, view=view_matrix(document, width, height, box),
                       scale=scale, background=background, viewport=True, view_box=padded, snapshot=snapshot)


def encode_image(image: Any, format: str = "png", *, quality: int = DEFAULT_QUALITY) -> bytes:
    """Encode a ``skia.Image`` as PNG, JPEG or WebP bytes.

    Parameters
    ----------
    image : skia.Image
        The image to encode.
    format : {"png", "jpeg", "jpg", "webp"}, optional
        Output format, case-insensitive. Defaults to "png".
    quality : int, optional
        Compression quality for lossy formats, 0 to 100. Defaults to 90.

    Returns
    -------
    bytes
        The encoded file.

    Raises
    ------
    ValueError
        If *format* is unknown or skia cannot encode the image.

    See Also
    --------
    encode : Encode an RGBA array instead.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._render import encode_image, rasterize
    >>> doc = svg.Document(4, 4)
    >>> encode_image(rasterize(doc, snapshot=True), "jpeg")[:2] == bytes.fromhex("ffd8")
    True
    """
    try:
        name = FORMATS[format.lower()]
    except KeyError:
        raise ValueError(f"unknown image format {format!r}; expected one of {sorted(FORMATS)}") from None
    if name in ENCODE_FEATURES:
        require(ENCODE_FEATURES[name], f"{format} encoding")
    kind = getattr(sk, name)
    data = image.encodeToData(kind, quality)
    if data is None:
        raise ValueError(f"skia could not encode {format}")
    return bytes(data)


def encode(pixels: np.ndarray, format: str = "png", *, quality: int = DEFAULT_QUALITY) -> bytes:
    """Encode an RGBA array (floats in ``0..1`` or ``uint8``) as PNG, JPEG or WebP bytes.

    Parameters
    ----------
    pixels : numpy.ndarray
        Straight RGBA array of shape ``(rows, columns, 4)``; floats are scaled from ``0..1``.
    format : {"png", "jpeg", "jpg", "webp"}, optional
        Output format, case-insensitive. Defaults to "png".
    quality : int, optional
        Compression quality for lossy formats, 0 to 100. Defaults to 90.

    Returns
    -------
    bytes
        The encoded file.

    Raises
    ------
    ValueError
        If *format* is unknown or skia cannot encode the image.

    See Also
    --------
    encode_image : Encode a ``skia.Image`` without converting it.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.ops import encode
    >>> encode(np.ones((1, 1, 4)))[:4] == bytes.fromhex("89504e47")
    True
    """
    if format.lower() not in FORMATS:
        raise ValueError(f"unknown image format {format!r}; expected one of {sorted(FORMATS)}")
    array = np.asarray(pixels)
    if array.dtype != np.uint8:
        array = np.clip(np.rint(array * CHANNEL_MAX), 0, CHANNEL_MAX).astype(np.uint8)
    array = np.ascontiguousarray(array)
    image = sk.Image.fromarray(array, colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kUnpremul_AlphaType)
    return encode_image(image, format, quality=quality)


def render_frame(document: Document, seconds: float) -> np.ndarray:
    """Frame renderer for :meth:`~svgwriter.Document.to_video`: an opaque uint8 RGBA frame.

    Draws the document as it is at each frame (use ``update=`` to change it
    over time) on white, and returns raw pixels so ffmpeg needs no PNG
    decoding.

    Parameters
    ----------
    document : Document
        The document to draw.
    seconds : float
        The frame's moment; SMIL animation and videos are sampled there, Python state is already on the document.

    Returns
    -------
    numpy.ndarray
        ``uint8`` array of shape ``(rows, columns, 4)``.

    Raises
    ------
    ValueError
        If skia cannot read the rendered pixels.

    See Also
    --------
    rasterize : Render with transparency and float output.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._render import render_frame
    >>> frame = render_frame(svg.Document(4, 2), 0.0)
    >>> frame.shape, frame.dtype.name
    ((2, 4, 4), 'uint8')
    """
    from .._internal._animation._smil import is_timed, snapshot

    if is_timed(document):
        document = snapshot(document, seconds)
    image = document.rasterize(background="white", snapshot=True)
    info = sk.ImageInfo.Make(image.width(), image.height(), sk.kRGBA_8888_ColorType, sk.kPremul_AlphaType)
    frame = np.empty((image.height(), image.width(), 4), np.uint8)
    if not image.readPixels(info, frame, info.minRowBytes()):
        raise ValueError("skia could not read the frame")
    return frame
