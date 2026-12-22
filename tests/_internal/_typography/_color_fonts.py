"""Small color fonts built with fontTools for the color glyph tests: COLRv0, COLRv1, OpenType SVG and sbix."""

from __future__ import annotations

import io
import struct
import zlib
from typing import Any

import pytest

import svgwriter as svg

UNITS = 1000
ADVANCE = 1000
RED, BLUE, GREEN, WHITE = (1.0, 0.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0), (0.0, 0.5, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)
FOREGROUND = 0xFFFF
SOLID, LINEAR, RADIAL, SWEEP, GLYPH, COLR_GLYPH, TRANSLATE, COMPOSITE, LAYERS = 2, 4, 6, 8, 10, 11, 14, 32, 1


def _square(pen: Any, left: float, bottom: float, size: float) -> None:
    pen.moveTo((left, bottom))
    pen.lineTo((left, bottom + size))
    pen.lineTo((left + size, bottom + size))
    pen.lineTo((left + size, bottom))
    pen.closePath()


def _outlines(ttf: Any) -> dict[str, Any]:
    """``.notdef``, a full square ``box`` (0..800), a smaller ``inner`` (200..600) and an empty ``space``."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    shapes = {}
    for name, (left, bottom, size) in {"box": (0, 0, 800), "inner": (200, 200, 400), "right": (400, 0, 400)}.items():
        pen = TTGlyphPen(None)
        _square(pen, left, bottom, size)
        shapes[name] = pen.glyph()
    shapes[".notdef"] = TTGlyphPen(None).glyph()
    return shapes


def build(family: str, colors: dict[str, Any] | None = None, *, palette: list[tuple[float, ...]] | None = None,
          extra: dict[str, Any] | None = None) -> bytes:
    """A TrueType font: letters A to H map to base glyphs drawn as the box, plus *colors* as COLR glyphs.

    Parameters
    ----------
    family : str
        The family name.
    colors : dict, optional
        ``setupCOLR`` input keyed by base glyph name (``"A"`` ...).
    palette : list of tuple, optional
        The CPAL palette.
    extra : dict of str to table, optional
        Tables added as they are (``"SVG "``, ``"sbix"``).
    """
    from fontTools.fontBuilder import FontBuilder

    letters = "ABCDEFGH"
    order = [".notdef", "box", "inner", "right", *letters]
    builder = FontBuilder(UNITS, isTTF=True)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap({ord(letter): letter for letter in letters})
    shapes = _outlines(builder)
    for letter in letters:
        shapes[letter] = shapes["box"]
    builder.setupGlyf(shapes)
    glyf = builder.font["glyf"]
    builder.setupHorizontalMetrics({name: (ADVANCE, getattr(glyf[name], "xMin", 0)) for name in order})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": family, "styleName": "Regular"})
    builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    builder.setupPost()
    if colors:
        builder.setupCOLR(colors)
        builder.setupCPAL([palette or [RED, BLUE, GREEN, WHITE]])
    for tag, table in (extra or {}).items():
        builder.font[tag] = table
    stream = io.BytesIO()
    builder.font.save(stream)
    return stream.getvalue()


def line(stops: list[tuple[float, int]], extend: str = "pad") -> dict[str, Any]:
    return {"Extend": extend, "ColorStop": [{"StopOffset": offset, "PaletteIndex": index, "Alpha": 1.0}
                                            for offset, index in stops]}


def solid(glyph: str, index: int, alpha: float = 1.0) -> dict[str, Any]:
    return {"Format": GLYPH, "Glyph": glyph, "Paint": {"Format": SOLID, "PaletteIndex": index, "Alpha": alpha}}


def colrv1() -> bytes:
    """A: red box under a horizontal blue-to-green inner square; B: radial; C: sweep; D: SRC_IN composite;
    E: A moved 100 right; F: foreground box; G: inner square scaled by a transform."""
    linear = {"Format": LINEAR, "ColorLine": line([(0, 1), (1, 2)]), "x0": 200, "y0": 0, "x1": 600, "y1": 0,
              "x2": 200, "y2": 400}
    radial = {"Format": RADIAL, "ColorLine": line([(0, 3), (1, 0)]), "x0": 400, "y0": 400, "r0": 0,
              "x1": 400, "y1": 400, "r1": 400}
    sweep = {"Format": SWEEP, "ColorLine": line([(0, 0), (0.5, 1), (1, 0)]), "centerX": 400, "centerY": 400,
             "startAngle": 0.0, "endAngle": 360.0}
    return build("Test COLRv1", {
        "A": {"Format": LAYERS, "Layers": [solid("box", 0), {"Format": GLYPH, "Glyph": "inner", "Paint": linear}]},
        "B": {"Format": GLYPH, "Glyph": "box", "Paint": radial},
        "C": {"Format": GLYPH, "Glyph": "box", "Paint": sweep},
        "D": {"Format": COMPOSITE, "SourcePaint": solid("box", 1), "CompositeMode": "src_in",
              "BackdropPaint": solid("right", 0)},
        "E": {"Format": TRANSLATE, "dx": 100, "dy": 0, "Paint": {"Format": COLR_GLYPH, "Glyph": "A"}},
        "F": solid("box", FOREGROUND),
        "G": {"Format": 16, "scaleX": 0.5, "scaleY": 0.5, "Paint": solid("box", 2)},
    })


def colrv0() -> bytes:
    """A: red box under a blue inner square (COLR version 0)."""
    return build("Test COLRv0", {"A": [("box", 0), ("inner", 1)]})


SVG_DOCUMENT = ('<svg xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="g"><stop offset="0" '
                'stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient></defs>'
                '<rect id="glyph{gid}" x="0" y="-800" width="800" height="800" fill="url(#g)"/>'
                '<circle id="glyph{other}" cx="400" cy="-400" r="300" fill="green"/></svg>')


def ot_svg() -> bytes:
    """A: a gradient-filled square from an OpenType SVG document that also holds glyph B."""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables.S_V_G_ import SVGDocument

    first = 4
    table: Any = newTable("SVG ")
    table.docList = [SVGDocument(SVG_DOCUMENT.format(gid=first, other=first + 1), first, first + 1, False)]
    return build("Test SVG", extra={"SVG ": table})


def png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    """A solid-color PNG."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    rows = b"".join(b"\x00" + bytes(rgba) * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def sbix() -> bytes:
    """A: a 64-pixel red PNG at 100 pixels per em, its lower left corner 10 pixels right of the origin."""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables.sbixGlyph import Glyph
    from fontTools.ttLib.tables.sbixStrike import Strike

    table: Any = newTable("sbix")
    strike = Strike(ppem=100, resolution=72)
    strike.glyphs["A"] = Glyph(glyphName="A", graphicType="png ", imageData=png(64, 64, (255, 0, 0, 255)),
                               originOffsetX=10, originOffsetY=0)
    table.strikes[100] = strike
    return build("Test sbix", extra={"sbix": table})


def typeface(data: bytes) -> svg.Typeface:
    """The font registered as a typeface, read back by the text engine."""
    pytest.importorskip("fontTools")
    return svg.Typeface.from_files(data)
