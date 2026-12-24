"""
Windows enhanced metafiles (EMF) out: GDI paths, pens, brushes, text and alpha-blended pictures.
"""

from __future__ import annotations

import math
import struct
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from ._constants import (
    AC_SRC_ALPHA,
    BS_NULL,
    BS_SOLID,
    DEFAULT_FONT,
    DEVICE_MM,
    DEVICE_PX,
    DIB_RGB_COLORS,
    EMF_SIGNATURE,
    EMF_VERSION,
    EMR,
    FILL_MODES,
    FW_BOLD,
    FW_NORMAL,
    HUNDREDTHS_MM_PER_PX,
    MM_ANISOTROPIC,
    PS_CAPS,
    PS_GEOMETRIC,
    PS_JOINS,
    PS_NULL,
    PS_USERSTYLE,
    SUBUNITS,
    TA_BASELINE,
    TRANSPARENT_MODE,
)

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ...._internal._flat._text_runs import TextRun
    from ....document import Document
    from ....model.color.color import Color

__all__ = ["to_emf"]

_PEN, _BRUSH, _FONT = 1, 2, 3
_STOCK_NULL_BRUSH, _STOCK_NULL_PEN, _STOCK_FONT = 0x80000005, 0x80000008, 0x8000000D
_GENERIC = {"sans-serif": "Arial", "serif": "Times New Roman", "monospace": "Courier New", "cursive": "Comic Sans MS"}
_FACE_CHARS = 32


def _u(value: float) -> int:
    """A page coordinate in logical units."""
    return round(value * SUBUNITS)


def _colorref(color: Color | None) -> int:
    if color is None:
        return 0
    red, green, blue = (int(color.hex[index:index + 2], 16) for index in (1, 3, 5))
    return red | green << 8 | blue << 16


class _Records:
    """The records of one metafile, each padded to four bytes."""

    def __init__(self) -> None:
        self.parts: list[bytes] = []

    def add(self, kind: str, payload: bytes = b"") -> None:
        payload += b"\x00" * (-len(payload) % 4)
        self.parts.append(struct.pack("<II", EMR[kind], 8 + len(payload)) + payload)

    def select(self, handle: int) -> None:
        self.add("SELECTOBJECT", struct.pack("<I", handle))

    def drop(self, handle: int, stock: int) -> None:
        self.select(stock)
        self.add("DELETEOBJECT", struct.pack("<I", handle))


def _bounds(points: list[tuple[int, int]]) -> bytes:
    xs, ys = [p[0] for p in points] or [0], [p[1] for p in points] or [0]
    return struct.pack("<4i", min(xs) // SUBUNITS, min(ys) // SUBUNITS, max(xs) // SUBUNITS, max(ys) // SUBUNITS)


def _pen(records: _Records, item: Item) -> None:
    if item.stroke is None or item.stroke_width <= 0:
        records.add("EXTCREATEPEN", struct.pack("<5I6I", _PEN, 0, 0, 0, 0, PS_NULL, 0, BS_SOLID, 0, 0, 0))
        return
    style = PS_GEOMETRIC | PS_CAPS.get(item.linecap, PS_CAPS["butt"]) | PS_JOINS.get(item.linejoin, PS_JOINS["miter"])
    dashes = [max(_u(dash), 1) for dash in item.dashes]
    if dashes:
        style |= PS_USERSTYLE
    records.add("EXTCREATEPEN", struct.pack(f"<5I6I{len(dashes)}I", _PEN, 0, 0, 0, 0, style, max(_u(item.stroke_width), 1),
                                            BS_SOLID, _colorref(item.stroke), 0, len(dashes), *dashes))


def _path(records: _Records, item: Item) -> list[tuple[int, int]]:
    from ...._internal._flat._flatten import to_cubic

    records.add("BEGINPATH")
    seen: list[tuple[int, int]] = []
    for letter, values in to_cubic(item.data):
        points = [(_u(values[index]), _u(values[index + 1])) for index in range(0, len(values), 2)]
        seen += points
        if letter == "M":
            records.add("MOVETOEX", struct.pack("<2i", *points[0]))
        elif letter == "L":
            records.add("LINETO", struct.pack("<2i", *points[0]))
        elif letter == "C":
            records.add("POLYBEZIERTO", _bounds(points) + struct.pack("<I6i", 3, *(c for p in points for c in p)))
        else:
            records.add("CLOSEFIGURE")
    records.add("ENDPATH")
    return seen


def _shape(records: _Records, item: Item) -> bool:
    """Draw one painted outline; whether it was translucent (EMF paths have no transparency)."""
    filled = item.fill is not None
    stroked = item.stroke is not None and item.stroke_width > 0
    if not (filled or stroked) or not len(item.data):
        return False
    _pen(records, item)
    records.select(_PEN)
    records.add("CREATEBRUSHINDIRECT", struct.pack("<4I", _BRUSH, BS_SOLID if filled else BS_NULL,
                                                   _colorref(item.fill), 0))
    records.select(_BRUSH)
    records.add("SETPOLYFILLMODE", struct.pack("<I", FILL_MODES[item.evenodd]))
    bounds = _bounds(_path(records, item))
    records.add("STROKEANDFILLPATH" if filled and stroked else "FILLPATH" if filled else "STROKEPATH", bounds)
    records.drop(_PEN, _STOCK_NULL_PEN)
    records.drop(_BRUSH, _STOCK_NULL_BRUSH)
    return (filled and item.fill_opacity < 1) or (stroked and item.stroke_opacity < 1)


def _face(family: str) -> str:
    first = family.split(",")[0].strip().strip("'\"")
    return (_GENERIC.get(first.lower(), first) or DEFAULT_FONT)[:_FACE_CHARS - 1]


def _text(records: _Records, run: TextRun) -> None:
    """One text run as a font and an ``ExtTextOutW`` at its baseline, each character at its laid-out advance."""
    if run.fill is None or not run.text:
        return
    matrix = run.matrix
    stretch = math.sqrt(abs(matrix.determinant))
    angle = -round(math.degrees(math.atan2(matrix.b, matrix.a)) * 10)
    decorations = run.decorations
    face = _face(run.family).encode("utf-16-le").ljust(_FACE_CHARS * 2, b"\x00")
    records.add("EXTCREATEFONTINDIRECTW", struct.pack(
        "<I5i8B", _FONT, -max(_u(run.size * stretch), 1), 0, angle, angle, FW_BOLD if run.bold else FW_NORMAL,
        run.italic, "underline" in decorations, "line-through" in decorations, 1, 0, 0, 4, 0) + face)
    records.select(_FONT)
    records.add("SETTEXTCOLOR", struct.pack("<I", _colorref(run.fill)))
    records.add("SETTEXTALIGN", struct.pack("<I", TA_BASELINE))
    text = run.text.encode("utf-16-le")
    count = len(text) // 2
    advances = list(run.advances) if len(run.advances) == count else [run.width / max(count, 1)] * count
    dx = [_u(advance * stretch) for advance in advances]
    x, y = _u(matrix.e), _u(matrix.f)
    head = 76
    padded = text + b"\x00" * (-len(text) % 4)
    width = sum(dx)
    records.add("EXTTEXTOUTW", struct.pack("<4iIff2iIII4iI", x // SUBUNITS, y // SUBUNITS, (x + width) // SUBUNITS,
                                           y // SUBUNITS, 1, 0.0, 0.0, x, y, count, head, 0, 0, 0, -1, -1,
                                           head + len(padded)) + padded + struct.pack(f"<{count}i", *dx))
    records.drop(_FONT, _STOCK_FONT)


def _picture(records: _Records, image: Any, matrix: Any) -> None:
    """An image alpha-blended over its page box at its opacity (premultiplied BGRA, bottom-up rows).

    A turned, mirrored, skewed or clipped picture is drawn upright into its page box first: GDI only stretches.
    """
    import numpy as np

    from .._pictures import place_picture

    placed = place_picture(image, matrix)
    if placed.angle or placed.flip_x or placed.flip_y or placed.clip is not None:
        image, box = replace(placed, opacity=1.0).upright()
    else:
        image, box = placed.image, placed.bbox
    rgba = np.clip(getattr(image, "pixels", image).rgba(), 0, 1)
    height, width = rgba.shape[:2]
    alpha = rgba[..., 3:4]
    bgra = np.concatenate([rgba[..., 2::-1] * alpha, alpha], axis=-1)[::-1]
    bits = np.rint(bgra * 255).astype(np.uint8).tobytes()
    x, y, w, h = _u(box.x), _u(box.y), _u(box.width), _u(box.height)
    header = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 32, 0, len(bits), 0, 0, 0, 0)
    fixed = 108
    records.add("ALPHABLEND", struct.pack("<4i4iBBBB2i6fIIIIIIii", x // SUBUNITS, y // SUBUNITS, (x + w) // SUBUNITS,
                                          (y + h) // SUBUNITS, x, y, w, h, 0, 0, round(placed.opacity * 255), AC_SRC_ALPHA, 0, 0,
                                          1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0, DIB_RGB_COLORS, fixed, len(header),
                                          fixed + len(header), len(bits), width, height) + header + bits)


def to_emf(document: Document, *, effect_scale: float | None = None) -> bytes:
    """An enhanced metafile of *document*: GDI outlines with their fill and line, text as text, pictures.

    Parameters
    ----------
    document : Document
        The drawing.
    effect_scale : float, optional
        Pixels per page unit for pictures of elements with filters or masks; None keeps their shapes
        without the effect. Defaults to None.

    Returns
    -------
    bytes
        The metafile.

    Examples
    --------
    >>> import struct
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._metafile._emf import to_emf
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(5, 5, 30, 10, fill="teal")
    >>> data = to_emf(doc)
    >>> struct.unpack_from("<I", data, 40)[0] == 0x464D4520, struct.unpack_from("<I", data, 48)[0] == len(data)
    (True, True)
    """
    from ...._internal._flat._flatten import flatten
    from ...._internal._flat._text_runs import TextRun
    from .._fallback import every_text

    scene = flatten(document, handled=frozenset({"image"}), keep_text=every_text, effect_scale=effect_scale)
    width, height = max(scene.width, 1.0), max(scene.height, 1.0)
    records = _Records()
    records.add("SETMAPMODE", struct.pack("<I", MM_ANISOTROPIC))
    records.add("SETWINDOWEXTEX", struct.pack("<2i", _u(width), _u(height)))
    records.add("SETVIEWPORTEXTEX", struct.pack("<2i", round(width), round(height)))
    records.add("SETBKMODE", struct.pack("<I", TRANSPARENT_MODE))
    translucent = shaded = outlined = 0
    for entry in scene.painted_with_text():
        if isinstance(entry, tuple):
            _picture(records, *entry)
        elif isinstance(entry, TextRun):
            _text(records, entry)
            outlined += entry.stroke is not None and entry.stroke_width > 0
        else:
            translucent += _shape(records, entry)
            shaded += (entry.shading is not None) + (entry.stroke_shading is not None and entry.stroke is not None)
    lost("translucent shape written opaque (EMF has no transparency)",
         "translucent shapes written opaque (EMF has no transparency)", translucent)
    lost("gradient drawn as its average color", "gradients drawn as their average colors", shaded)
    lost("text outline dropped (EMF text has no outline)", "text outlines dropped (EMF text has no outline)", outlined)
    records.add("EOF", struct.pack("<III", 0, 16, 20))
    body = b"".join(records.parts)
    size = 108 + len(body)
    frame = (0, 0, round(width * HUNDREDTHS_MM_PER_PX), round(height * HUNDREDTHS_MM_PER_PX))
    header = struct.pack("<II4i4iIIIIHHIII2i2iIII2i", EMR["HEADER"], 108, 0, 0, math.ceil(width) - 1,
                         math.ceil(height) - 1, *frame, EMF_SIGNATURE, EMF_VERSION, size, len(records.parts) + 1,
                         4, 0, 0, 0, 0, DEVICE_PX, DEVICE_PX, DEVICE_MM, DEVICE_MM, 0, 0, 0,
                         DEVICE_MM * 1000, DEVICE_MM * 1000)
    return header + body
