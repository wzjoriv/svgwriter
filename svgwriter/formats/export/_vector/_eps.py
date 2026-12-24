"""
Encapsulated PostScript output from a flattened scene.
"""

from __future__ import annotations

import base64
import itertools
import math
import zlib
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._constants import PT_PER_INCH, PX_PER_INCH, PX_PER_PT
from ...._internal._flat._flatten import Item, flatten, to_cubic
from ...._internal._flat._paints import Shading
from ...._internal._losses import lost
from ...._internal._numbers import format_number
from ...._internal._typography._emoji import color_glyph_images
from ....model.transform.matrix import Matrix
from .._fallback import FALLBACK_DPI, Fallback, effect_scale
from .._metadata import title_of
from .._units import unit_scale
from ._constants import (
    AXIAL,
    BASE_LEVEL,
    DEFAULT_MITER,
    EPS_CAPS,
    EPS_CHANNEL_MAX,
    EPS_JOINS,
    EPS_PRECISION,
    HEX_LINE,
    MASK_COVERAGE,
    MONOSPACE_WORDS,
    POSTSCRIPT_FONTS,
    PS_ESCAPES,
    RADIAL,
    SERIF_WORDS,
    SHADING_LEVEL,
    ZLIB_LEVEL,
)

if TYPE_CHECKING:
    from ...._internal._flat._text_runs import TextRun
    from ....document import Document
    from ....model.color.color import Color
    from ....model.pathdata.data import PathData

__all__ = ["to_eps"]


def _n(value: float) -> str:
    return format_number(value, EPS_PRECISION)


def _path(data: PathData, height: float) -> str:
    parts = ["newpath"]
    for op, args in to_cubic(data):
        flipped = [v if i % 2 == 0 else height - v for i, v in enumerate(args)]
        coords = " ".join(_n(v) for v in flipped)
        parts.append({"M": f"{coords} moveto", "L": f"{coords} lineto", "C": f"{coords} curveto",
                      "Z": "closepath"}[op])
    return "\n".join(parts)


def _packed(data: bytes) -> list[str]:
    """*data* Flate-compressed and ASCII85-encoded in lines, ending with ``~>``; no line starts a DSC comment."""
    text = base64.a85encode(zlib.compress(data, ZLIB_LEVEL)).decode("ascii") + "~>"
    return [(" " if text[i] == "%" else "") + text[i:i + HEX_LINE] for i in range(0, len(text), HEX_LINE)]


def _interpolate(image: Any) -> str:
    """``/Interpolate`` for *image*: false for pixelated images, true for those a browser smooths."""
    from ...._internal._render._layers import pixelated

    nearest = getattr(image, "tag", None) == "image" and pixelated(image)
    return f"/Interpolate {'false' if nearest else 'true'}"


def _image(image: Any, matrix: Matrix, height: float) -> str:
    """An embedded image as an RGB ``image`` in its pixel grid; alpha is composited onto white (EPS has none)."""
    rgba = getattr(image, "pixels", image).rgba()  # an Image or bare Pixels
    rgb = rgba[..., :3] * rgba[..., 3:] + (1.0 - rgba[..., 3:])
    data = np.clip(np.rint(rgb * EPS_CHANNEL_MAX), 0, EPS_CHANNEL_MAX).astype(np.uint8).tobytes()
    rows, columns = rgba.shape[:2]
    flip = Matrix(1, 0, 0, -1, 0, height) @ matrix
    return "\n".join([
        "gsave", f"[{' '.join(_n(v) for v in flip.to_tuple())}] concat",
        "/DeviceRGB setcolorspace",
        f"<< /ImageType 1 /Width {columns} /Height {rows} /ImageMatrix [1 0 0 1 0 0] /BitsPerComponent 8",
        f"/Decode [0 1 0 1 0 1] {_interpolate(image)}",
        "/DataSource currentfile /ASCII85Decode filter /FlateDecode filter >> image",
        *_packed(data), "grestore",
    ])


def _masked_image(image: Any, matrix: Matrix, height: float) -> str:
    """Pixels with transparency (an emoji or a fallback picture) as a level 3 masked ``image``.

    PostScript masks are one bit deep: fully transparent pixels are left unpainted, and partly
    transparent ones are composited onto white, which looks right on white paper.
    """
    rgba = getattr(image, "pixels", image).rgba()  # an Image or bare Pixels
    rows, columns = rgba.shape[:2]
    alpha = rgba[..., 3:]
    rgb = rgba[..., :3] * alpha + (1.0 - alpha)
    color = np.clip(np.rint(rgb * EPS_CHANNEL_MAX), 0, EPS_CHANNEL_MAX).astype(np.uint8).tobytes()
    mask = np.packbits(rgba[..., 3] >= MASK_COVERAGE, axis=1).tobytes()
    flip = Matrix(1, 0, 0, -1, 0, height) @ matrix
    grid = f"/Width {columns} /Height {rows} /ImageMatrix [1 0 0 1 0 0]"
    return "\n".join([
        "gsave", f"[{' '.join(_n(v) for v in flip.to_tuple())}] concat", "/DeviceRGB setcolorspace",
        "<< /ImageType 3 /InterleaveType 3",
        f"/MaskDict << /ImageType 1 {grid} /BitsPerComponent 1 /Decode [1 0] /DataSource",
        "<~" + "\n".join(_packed(mask)) + " /FlateDecode filter >>",
        f"/DataDict << /ImageType 1 {grid} /BitsPerComponent 8 /Decode [0 1 0 1 0 1] {_interpolate(image)}",
        "/DataSource currentfile /ASCII85Decode filter /FlateDecode filter >>",
        ">> image", *_packed(color), "grestore",
    ])


def _dsc_text(text: str) -> str:
    """*text* on one line for a DSC comment: as it is when ASCII, else a PostScript string of its UTF-8 bytes."""
    line = " ".join(text.split())
    if line.isascii() and not line.startswith("("):
        return line
    return "(" + "".join(chr(b) if 32 <= b < 127 and b not in b"()\\" else f"\\{b:03o}" for b in line.encode()) + ")"


def _ink(color: Color) -> bool:
    """Whether *color* is ink PostScript sets directly: ``"cmyk"`` or a CMYK profile's values."""
    space = color.space
    return space.device and space.size == 4 and (space.profile is None or space.channels[-1] in ("k", "black"))


def _rgb(color: Color, ink: bool | None = None) -> str:
    return " ".join(_n(v) for v in (color._channels if (_ink(color) if ink is None else ink) else color.rgb))


def _set_color(color: Color) -> str:
    """``setcmykcolor`` for ink, ``setrgbcolor`` for every other color."""
    return f"{_rgb(color)} {'setcmykcolor' if _ink(color) else 'setrgbcolor'}"


def _function(stops: list[tuple[float, Color]]) -> str:
    """A PostScript color function through the stops (exponential pieces stitched together)."""
    points = list(stops)
    ink = _ink_stops(stops)
    if points[0][0] > 0:
        points.insert(0, (0.0, points[0][1]))
    if points[-1][0] < 1:
        points.append((1.0, points[-1][1]))
    pieces = [f"<< /FunctionType 2 /Domain [0 1] /C0 [{_rgb(a, ink)}] /C1 [{_rgb(b, ink)}] /N 1 >>"
              for (_, a), (_, b) in zip(points, points[1:], strict=False)]
    if len(pieces) == 1:
        return pieces[0]
    bounds = " ".join(_n(offset) for offset, _ in points[1:-1])
    encode = " ".join("0 1" for _ in pieces)
    return (f"<< /FunctionType 3 /Domain [0 1] /Functions [{' '.join(pieces)}] /Bounds [{bounds}] "
            f"/Encode [{encode}] >>")


def _ink_stops(stops: list[tuple[float, Color]]) -> bool:
    return all(_ink(color) and color.space is stops[0][1].space for _, color in stops)


def _shfill(shading: Shading, height: float) -> str:
    """``concat`` into gradient space, then an axial or radial ``shfill`` (PostScript level 3)."""
    flip = Matrix(1, 0, 0, -1, 0, height) @ shading.matrix
    kind = AXIAL if shading.kind == "axial" else RADIAL
    coords = " ".join(_n(v) for v in shading.coords)
    return (f"[{' '.join(_n(v) for v in flip.to_tuple())}] concat\n"
            f"<< /ShadingType {kind} /ColorSpace /{'DeviceCMYK' if _ink_stops(shading.stops) else 'DeviceRGB'} /Coords [{coords}] /Extend [true true] "
            f"/Function {_function(shading.stops)} >> shfill")


def _postscript_font(run: TextRun) -> str:
    names = run.family.lower()
    kind = "mono" if any(w in names for w in MONOSPACE_WORDS) else (
        "serif" if any(w in names for w in SERIF_WORDS) or ("serif" in names and "sans" not in names) else "sans")
    return POSTSCRIPT_FONTS[(kind, run.bold, run.italic)]


def _shown(run: TextRun) -> str:
    """The show operator of *run*: ``xshow`` with its laid-out (kerned) advances, else plain ``show``."""
    if len(run.advances) != len(run.text):
        return "show"
    return f"[{' '.join(_n(advance) for advance in run.advances)}] xshow"


def _charpath(run: TextRun) -> str:
    """The glyph outlines of *run* as the current path, each character at its laid-out advance when it has them."""
    def escaped(text: str) -> str:
        return "".join(PS_ESCAPES.get(char, char) for char in text)

    if len(run.advances) != len(run.text):
        return f"newpath 0 0 moveto ({escaped(run.text)}) false charpath"
    offsets = itertools.accumulate(run.advances, initial=0.0)
    return "\n".join(["newpath", *(f"{_n(x)} 0 moveto ({escaped(char)}) false charpath"
                                    for x, char in zip(offsets, run.text, strict=False))])


def _stroke_style(width: float) -> str:
    """A text outline's line: *width* wide with the default miter joins of SVG."""
    return f"{_n(width)} setlinewidth 0 setlinecap 0 setlinejoin {_n(DEFAULT_MITER)} setmiterlimit [] 0 setdash"


def _text(run: TextRun, height: float) -> str:
    """A text run as PostScript ``show`` in a standard font.

    Its outline is stroked over the fill, or under it when its ``paint-order`` asks for the stroke first.
    """
    frame = Matrix(1, 0, 0, -1, 0, height) @ run.matrix @ Matrix.scale(1, -1)
    escaped = "".join(PS_ESCAPES.get(char, char) for char in run.text)
    fill = [_set_color(run.fill), f"0 0 moveto ({escaped}) {_shown(run)}"] if run.fill is not None else []
    stroke = ([_charpath(run), _set_color(run.stroke), _stroke_style(run.stroke_width), "stroke"]
              if run.stroke is not None and run.stroke_width > 0 else [])
    return "\n".join([
        "gsave", f"[{' '.join(_n(v) for v in frame.to_tuple())}] concat",
        f"/{_postscript_font(run)} findfont {_n(run.size)} scalefont setfont",
        *(stroke + fill if run.stroke_first else fill + stroke), "grestore",
    ])


def _shown_text(text: Any) -> bool:
    """Whether a text of the render tree is written with ``show``: ASCII the standard fonts hold, drawn as real glyphs."""
    from ...._internal._render._rendering import native_text

    return text.text_content.isascii() and native_text(text)


def _painted(item: Item, height: float) -> list[str]:
    """The PostScript that fills (or shades) and strokes *item*."""
    lines: list[str] = []
    path = _path(item.data, height)
    if item.shading is not None:
        lines += ["gsave", path, "eoclip" if item.evenodd else "clip", _shfill(item.shading, height), "grestore"]
    elif item.fill is not None:
        lines += [path, _set_color(item.fill), "eofill" if item.evenodd else "fill"]
    if item.stroke is not None and item.stroke_width > 0:
        dashes = " ".join(_n(d) for d in item.dashes)
        lines += [path, _set_color(item.stroke), f"{_n(item.stroke_width)} setlinewidth",
                  f"{EPS_CAPS.get(item.linecap, 0)} setlinecap {EPS_JOINS.get(item.linejoin, 0)} setlinejoin",
                  f"{_n(item.miter_limit)} setmiterlimit [{dashes}] {_n(item.dash_offset if dashes else 0)} setdash",
                  "stroke"]
    return lines


def _translucent(item: Item) -> bool:
    return ((item.fill is not None or item.shading is not None) and item.fill_opacity < 1) or (
        item.stroke is not None and item.stroke_width > 0 and item.stroke_opacity < 1) or (
        item.shading is not None and any(opacity < 1 for opacity in item.shading.opacities))


def to_eps(document: Document, *, text: bool = True, units_per_inch: float = PX_PER_INCH, fallback: Fallback = "image",
           dpi: float = FALLBACK_DPI) -> str:
    """EPS (PostScript level 2) at the document's physical size, 96 user units per inch (3/4 point each).

    The document is flattened first, so gradients become solid colors. Images are embedded, and
    emoji are drawn as masked images (PostScript level 3) since PostScript has no color fonts.

    Parameters
    ----------
    document : Document
        The document to convert.
    text : bool, optional
        Write text with PostScript fonts; False draws the exact glyph outlines. Defaults to True.
    units_per_inch : float, optional
        User units per inch of a document sized in pixels; 72 draws one unit as one point.
        Sizes in ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks, which PostScript cannot draw: ``"image"`` embeds a picture
        of the element as it looks, ``"drop"`` keeps it as shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    str
        PostScript source.

    See Also
    --------
    svgwriter.formats.export._vector._tikz.to_tikz : Another flattened vector format.

    Notes
    -----
    PostScript has no transparency; translucent paints are written opaque. The standard
    PostScript fonts have no ligatures, so text set with ``font_variant_ligatures`` is written
    letter by letter (its joined letters share the ligature's width); ``text=False`` draws the
    ligatures as outlines. Image data is
    Flate-compressed and ASCII85-encoded, so a file with images needs PostScript level 3. Pictures
    with transparency carry a one-bit mask: fully transparent pixels stay unpainted and partly
    transparent ones are blended onto white.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._eps import to_eps
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> to_eps(doc).splitlines()[:2]
    ['%!PS-Adobe-3.0 EPSF-3.0', '%%BoundingBox: 0 0 8 8']
    """
    from ...._internal._flat._text_runs import TextRun

    points = PX_PER_PT / unit_scale(document, units_per_inch)
    scene = flatten(document, handled=frozenset({"image"}), keep_text=_shown_text if text else None,
                    color_glyphs=False, effect_scale=effect_scale(fallback, dpi, points * PT_PER_INCH),
                    native_clips=True)
    level = BASE_LEVEL
    width, height = scene.width / points, scene.height / points
    lines = [
        "%!PS-Adobe-3.0 EPSF-3.0",
        f"%%BoundingBox: 0 0 {math.ceil(width)} {math.ceil(height)}",
        f"%%HiResBoundingBox: 0 0 {_n(width)} {_n(height)}",
        "%%Creator: svgwriter",
        *([f"%%Title: {_dsc_text(title)}"] if (title := title_of(document)) else []),
        "%%LanguageLevel: {level}",
        "%%EndComments",
        "gsave",
        f"{_n(1 / points)} {_n(1 / points)} scale",
    ]
    translucent = 0
    clip: str | None = None
    for entry in scene.painted_with_text():
        source = entry[0] if isinstance(entry, tuple) else entry.source
        region = scene.clips.get(id(source)) if source is not None else None
        outline = None if region is None else _path(region, scene.height)
        if outline != clip:
            lines += ["grestore"] if clip is not None else []
            lines += ["gsave", outline, "clip"] if outline is not None else []
            clip = outline
        if isinstance(entry, tuple):
            level = SHADING_LEVEL
            lines.append(_masked_image(*entry, scene.height) if id(entry[0]) in scene.fallbacks
                         else _image(*entry, scene.height))
        elif isinstance(entry, TextRun):
            lines.append(_text(entry, scene.height))
        elif len(entry.data):
            translucent += _translucent(entry)
            level = SHADING_LEVEL if entry.shading is not None else level
            lines += _painted(entry, scene.height)
    lines += ["grestore"] if clip is not None else []
    for image, matrix in color_glyph_images(document):
        level = SHADING_LEVEL
        lines.append(_masked_image(image, matrix, scene.height))
    lost("translucent shape written opaque (PostScript has no transparency)",
         "translucent shapes written opaque (PostScript has no transparency)", translucent)
    lines += ["grestore", "showpage", "%%EOF"]
    lines[lines.index("%%LanguageLevel: {level}")] = f"%%LanguageLevel: {level}"
    return "\n".join(lines) + "\n"
