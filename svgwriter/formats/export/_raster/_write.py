"""
Raster files out: the drawing rasterized and encoded, with its resolution, title and description where the format
keeps them, and the SMIL animation as frames for the animated formats.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import DEFAULT_QUALITY, PX_PER_INCH
from .._units import dpi_scale, unit_scale
from ._constants import (
    ANIMATED_FORMATS,
    ANIMATION_OPTIONS,
    DEFAULT_GIF_FPS,
    ICC_FORMATS,
    NO_ANIMATION,
    NO_ICC,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...._internal._codecs._raster_info import RasterInfo
    from ...._internal._color._icc_output import IccLike
    from ....document import Document
    from ....types import ColorLike

__all__ = ["described", "gif", "raster_scale", "raster_writer", "refusals", "resolution"]


def raster_writer(format: str) -> Callable[..., bytes]:
    """The write function of the PNG, JPEG, WebP, BMP or PNM format, taking only the options that format uses.

    Parameters
    ----------
    format : str
        ``"png"``, ``"jpeg"``, ``"webp"``, ``"bmp"`` or ``"ppm"``.

    Returns
    -------
    callable
        ``write(document, **options) -> bytes``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> raster_writer("bmp")(svg.Document(2, 2))[:2]
    b'BM'
    """

    def exporter(document: Document, *, scale: float | None = None, pixels: tuple[int, int] | int | None = None,
                 padding: float = 0.0, background: ColorLike | None = None, quality: int = DEFAULT_QUALITY,
                 dpi: float | None = None, units_per_inch: float = PX_PER_INCH, animate: bool = False, fps: float = DEFAULT_GIF_FPS,
                 duration: float | None = None, loop: int = 0, processes: int | None = 1,
                 icc: IccLike | None = None) -> bytes:
        from ...._internal._codecs._encoders import encode_bmp
        from ...._internal._codecs._pnm import encode_pnm
        from ...._internal._codecs._raster_info import with_raster_info
        from ...._internal._codecs._rgba import to_uint8
        from ....ops._render import encode_image

        if format == "jpeg" and background is None:
            background = "white"
        scale = raster_scale(document, scale, pixels, dpi, units_per_inch)
        info = described(document, resolution(document, scale, pixels, padding, units_per_inch))
        options = {"scale": scale, "pixels": pixels, "padding": padding, "background": background}
        animated = _animation_encoders()
        if animate and format in animated:
            frames = frames_of(document, fps, duration, processes=processes, **options)
            if frames:
                return with_raster_info(_profiled(frames, icc, lambda done: animated[format](done, fps, loop=loop)), info)
        if icc is not None and not _is_srgb(icc):
            from ....ops._render import encode

            still = [to_uint8(document.rasterize(**options))]
            return with_raster_info(_profiled(still, icc, lambda done: encode(done[0], format, quality=quality)), info)
        if icc is not None:
            image = document.rasterize(**options, snapshot=True)
            return with_raster_info(_profiled([image], icc, lambda done: encode_image(done[0], format, quality=quality)),
                                    info)
        if format == "bmp":
            return encode_bmp(to_uint8(document.rasterize(**options)), dpi=info.dpi)
        if format == "ppm":
            return encode_pnm(to_uint8(document.rasterize(**options)))
        return with_raster_info(encode_image(document.rasterize(**options, snapshot=True), format, quality=quality), info)

    import inspect

    signature = inspect.signature(exporter)
    unused = (() if format in ANIMATED_FORMATS else ANIMATION_OPTIONS) + (() if format in ICC_FORMATS else ("icc",))
    exporter.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[parameter for name, parameter in signature.parameters.items() if name not in unused])
    kept = {"png": "the resolution, title and description", "jpeg": "the resolution", "bmp": "the resolution"}
    exporter.__doc__ = (f"{format.upper()} raster (``scale`` or ``dpi`` with ``units_per_inch``, defaulting to Inkscape's "
                        "``inkscape:export-xdpi`` when the document has one, ``pixels``, ``padding``, ``background``, "
                        "``quality``" + (", ``icc`` (``'srgb'``, ``'display-p3'`` or RGB profile bytes: the sRGB pixels are "
                                         "converted and the profile embedded)" if format in ICC_FORMATS else "")
                        + ")" + ("; ``animate=True`` with ``fps``, ``duration``, ``loop`` writes the SMIL "
                                          "animation" if format in ("png", "webp") else "")
                        + (f"; the file keeps {kept[format]}" if format in kept else "") + ".")
    return exporter


def refusals(format: str) -> dict[str, str]:
    """The options the raster writer of *format* knows but refuses, with the reason: ``Format.refused_options``.

    Examples
    --------
    >>> sorted(refusals("jpeg")), list(refusals("webp"))
    (['animate', 'duration', 'fps', 'loop', 'processes'], ['icc'])
    """
    refused: dict[str, str] = dict.fromkeys(() if format in ANIMATED_FORMATS else ANIMATION_OPTIONS, NO_ANIMATION)
    if format not in ICC_FORMATS:
        refused["icc"] = NO_ICC
    return refused


def gif(document: Document, *, scale: float | None = None, pixels: tuple[int, int] | int | None = None, padding: float = 0.0,
        background: ColorLike | None = None, animate: bool | None = None, fps: float = DEFAULT_GIF_FPS,
        duration: float | None = None, loop: int = 0, quality: int = DEFAULT_QUALITY,
        dpi: float | None = None, units_per_inch: float = PX_PER_INCH, processes: int | None = 1) -> bytes:
    """GIF: a still image, or an animated GIF of the document's SMIL animation.

    Parameters
    ----------
    document : Document
        The drawing.
    scale, pixels, padding, background : optional
        As for PNG.
    animate : bool, optional
        Write every frame of the SMIL animation. Defaults to None, which
        animates when the document contains animation elements.
    fps : float, optional
        Frames per second of an animated GIF. Defaults to 12.
    duration : float, optional
        Seconds to record. Defaults to None, the end of the last animation.
    loop : int, optional
        How many times the animation plays; 0 loops forever. Defaults to 0.
    quality : int, optional
        Accepted like the other raster formats; GIF is lossless. Defaults to 90.
    dpi, units_per_inch : float, optional
        As for PNG: pixels per printed inch instead of `scale`, and user units per inch of a page
        sized in plain numbers. Default to None and 96.
    processes : int, optional
        Worker processes for the frames; None uses every CPU. Defaults to 1.

    Returns
    -------
    bytes
        The GIF file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(20, 10)
    >>> ball = doc.circle(2, 5, 2)
    >>> _ = ball.add(svg.Animate(attribute_name="cx", from_=2, to=18, dur=1))
    >>> doc.export("gif").count(b"NETSCAPE2.0")
    1
    """
    from ...._internal._codecs._gif import encode_gif, encode_gif_animation
    from ...._internal._codecs._rgba import to_uint8
    from ....model.elements.animation import AnimationElement
    from ....motion.video import animation_duration

    del quality
    scale = raster_scale(document, scale, pixels, dpi, units_per_inch)
    options = {"scale": scale, "pixels": pixels, "padding": padding, "background": background}
    length = duration if duration is not None else animation_duration(document)
    moving = animate if animate is not None else document.root.find(AnimationElement) is not None
    if not moving or not length:
        return encode_gif(to_uint8(document.rasterize(**options)))
    frames = frames_of(document, fps, length, processes=processes, **options)
    return encode_gif_animation(frames, fps, loop=loop)


def raster_scale(document: Document, scale: float | None, pixels: tuple[int, int] | int | None, dpi: float | None,
                 units_per_inch: float = PX_PER_INCH) -> float:
    """Pixels per user unit for a raster of *document*: from *dpi*, else *scale*, else the document's own
    export resolution (``inkscape:export-xdpi``, which a raster read back keeps) when no size is given, else 1.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.inkscape import ExportHints, set_export_hints
    >>> doc = svg.Document(100, 50)
    >>> raster_scale(doc, None, None, None), raster_scale(doc, None, None, 192.0)
    (1.0, 2.0)
    >>> _ = set_export_hints(doc, ExportHints(dpi=288))
    >>> raster_scale(doc, None, None, None), raster_scale(doc, 1.5, None, None)
    (3.0, 1.5)
    """
    if dpi is None and scale is None and pixels is None:
        from ...inkscape import export_hints

        dpi = export_hints(document).dpi
    if dpi is not None:
        return dpi_scale(document, dpi, units_per_inch)
    return 1.0 if scale is None else scale


def resolution(document: Document, scale: float, pixels: tuple[int, int] | int | None, padding: float,
               units_per_inch: float = PX_PER_INCH) -> float:
    """The pixels per printed inch of a raster of *document* drawn at *scale* (or fitted to *pixels*).

    Parameters
    ----------
    document : Document
        The page.
    scale : float
        Pixels per user unit of the page size, when *pixels* is None.
    pixels : (int, int) or int, optional
        The output size the page is fitted to instead.
    padding : float
        Drawing units added around the page.
    units_per_inch : float, optional
        User units per inch of a page sized in plain numbers. Defaults to 96.

    Returns
    -------
    float
        The resolution to state in the file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> resolution(svg.Document(100, 50), 2.0, None, 0.0), resolution(svg.Document(100, 50), 1.0, 400, 0.0)
    (192.0, 384.0)
    """
    if pixels is not None:
        from ...._internal._raster_size import raster_size
        from ....ops._render import page_size

        width, height = page_size(document)
        if padding:
            box = document.root.view_box
            unit = width / box.width if box and box.width else 1.0
            width, height = width + 2 * padding * unit, height + 2 * padding * unit
        columns, rows = raster_size(pixels, width, height)
        scale = min(columns / width, rows / height)
    return scale * PX_PER_INCH / unit_scale(document, units_per_inch)


def described(document: Document, dpi: float | None = None) -> RasterInfo:
    """What a raster of *document* states besides its pixels: *dpi*, and the root's ``<title>`` and ``<desc>``.

    Parameters
    ----------
    document : Document
        The drawing.
    dpi : float, optional
        The resolution. Defaults to None.

    Returns
    -------
    RasterInfo
        The resolution, title and description.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.accessible_title("Logo")
    >>> described(doc, 96.0)
    RasterInfo(dpi=(96.0, 96.0), title='Logo', description=None)
    """
    from ...._internal._codecs._raster_info import RasterInfo
    from ....model.elements.structure import Desc, Title

    texts: dict[type, str] = {}
    for child in document.root.children:
        if isinstance(child, (Title, Desc)) and type(child) not in texts:
            words = "".join(part for part in child.children if isinstance(part, str)).strip()
            if words:
                texts[type(child)] = words
    return RasterInfo(None if dpi is None else (dpi, dpi), texts.get(Title), texts.get(Desc))


def frames_of(document: Document, fps: float, duration: float | None, **options: Any) -> list[Any]:
    """Every frame of the SMIL animation as uint8 RGBA, or an empty list when nothing animates."""
    from ...._internal._codecs._rgba import to_uint8
    from ....motion.video import animation_duration, frame_times
    from ....ops.parallel import rasterize_many

    processes = options.pop("processes", 1)
    length = duration if duration is not None else animation_duration(document)
    if not length:
        return []
    if processes == 1:
        return [to_uint8(document.snapshot(seconds).rasterize(**options)) for seconds in frame_times(fps, length)]
    snapshots = [document.snapshot(seconds) for seconds in frame_times(fps, length)]
    return rasterize_many(snapshots, processes=processes, dtype="uint8", **options)


def _animation_encoders() -> dict[str, Any]:
    from ._animated import encode_apng, encode_webp_animation

    return {"png": encode_apng, "webp": encode_webp_animation}


def _profiled(frames: list[Any], icc: IccLike | None, encoder: Callable[[list[Any]], bytes]) -> bytes:
    """Encode sRGB *frames*, first converted to the *icc* profile, with the profile embedded."""
    if icc is None:
        return encoder(frames)
    from ...._internal._color._icc_embedded import embed_profile
    from ...._internal._color._icc_output import output_profile, to_profile

    target = output_profile(icc)
    if target.space != "RGB":
        raise ValueError(f"PNG and JPEG take RGB profiles, not {target.space}; export CMYK as tiff or pdf")
    return embed_profile(encoder(frames if target.srgb else [to_profile(frame, target) for frame in frames]), target.data)


def _is_srgb(icc: IccLike) -> bool:
    """Whether *icc* names sRGB, so the rendered pixels are written as they are."""
    from ...._internal._color._icc_output import output_profile

    return output_profile(icc).srgb
