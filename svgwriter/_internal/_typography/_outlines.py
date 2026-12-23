"""
Glyph outlines kept once per face and glyph in font units, and scaled to each size.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from .._backend import lazy_backend
from .._presets import FONTS
from ._font_constants import DEFAULT_EM, OUTLINE_CACHE

if TYPE_CHECKING:
    import skia as sk

    from ...model.pathdata import PathData
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["glyph_outline"]

_Outline = tuple[tuple[tuple[type, int], ...], np.ndarray, float]
_KEPT: dict[tuple[int, int], _Outline | None] = {}


def _scalable(path: Any) -> bool:
    """Whether scaling *path* gives exactly the path skia makes at the larger size (no conics, nonzero fill)."""
    return (path.getFillType() == sk.PathFillType.kWinding
            and not path.getSegmentMasks() & int(sk.Path.kConic_SegmentMask))


def _recorded(path: Any, em: float) -> _Outline:
    """The command kinds of *path* with their coordinate counts, its coordinates as float32, and the size *em*."""
    from ...ops import from_skia

    kinds: list[tuple[type, int]] = []
    values: list[float] = []
    for command in from_skia(path):
        fields = [value for name, value in vars(command).items() if name != "relative"]
        kinds.append((type(command), len(fields)))
        values.extend(fields)
    return tuple(kinds), np.asarray(values, dtype=np.float32), em


class _Pen:
    """Collects a HarfBuzz outline into a skia path in font units, y down.

    A line back to the contour's start right before its close is left out, as skia leaves it out.
    """

    def __init__(self) -> None:
        self.path = sk.Path()
        self._start = (0.0, 0.0)
        self._line: tuple[float, float] | None = None

    def _flush(self) -> None:
        if self._line is not None:
            self.path.lineTo(*self._line)
            self._line = None

    def moveTo(self, point: tuple[float, float]) -> None:  # noqa: N802
        self._flush()
        self._start = (point[0], -point[1])
        self.path.moveTo(*self._start)

    def lineTo(self, point: tuple[float, float]) -> None:  # noqa: N802
        self._flush()
        self._line = (point[0], -point[1])

    def qCurveTo(self, control: tuple[float, float], end: tuple[float, float]) -> None:  # noqa: N802
        self._flush()
        self.path.quadTo(control[0], -control[1], end[0], -end[1])

    def curveTo(self, first: tuple[float, float], second: tuple[float, float],  # noqa: N802
                end: tuple[float, float]) -> None:
        self._flush()
        self.path.cubicTo(first[0], -first[1], second[0], -second[1], end[0], -end[1])

    def closePath(self) -> None:  # noqa: N802
        if self._line == self._start:
            self._line = None
        self._flush()
        self.path.close()


def _font_units(font: Any, glyph: int) -> tuple[Any, float] | None:
    """The outline of *glyph* in font units read from the font file by HarfBuzz, with the units per em.

    None without ``uharfbuzz``, for a color glyph (drawn by its layers, not its plain outline) and for a glyph
    the file draws no outline for. The points are the file's own, so the outline is the same on every
    platform, the layer glyphs of color fonts included; skia's paths come back rounded to 1/4096 em where
    FreeType makes them.
    """
    from ._color_tables import glyph_kind
    from ._fonts import color_font
    from ._shaping import harfbuzz, hb_font

    typeface = font.getTypeface()
    if harfbuzz() is None or (color_font(typeface) and glyph_kind(typeface, glyph) is not None):
        return None
    shaper, upem = hb_font(typeface)[:2]
    pen = _Pen()
    shaper.draw_glyph_with_pen(glyph, pen)
    return (pen.path, float(upem or DEFAULT_EM)) if pen.path.countVerbs() else None


def _unit_outline(font: Any, glyph: int) -> _Outline | None:
    """The kept outline of *glyph* in font units, or None when it cannot be scaled exactly."""
    key = (font.getTypeface().uniqueID(), glyph)
    if key not in _KEPT:
        if len(_KEPT) >= OUTLINE_CACHE:
            _KEPT.clear()
        drawn = _font_units(font, glyph)
        if drawn is None:
            em = float(font.getTypeface().getUnitsPerEm() or DEFAULT_EM)
            drawn = font.makeWithSize(em).getPath(glyph), em
        path, em = drawn
        _KEPT[key] = _recorded(path, em) if path is not None and _scalable(path) else None
    return _KEPT[key]


def glyph_outline(font: Any, glyph: int) -> PathData | None:
    """The outline of *glyph* in *font* at the font's size, origin on the baseline; None when it has none.

    The outline is read once per face (its variation position included, as each position is its own
    typeface) and glyph from the font file in font units, so it is the same on every platform, and scaled
    here in single precision.

    Parameters
    ----------
    font : skia.Font
        The font, at its size.
    glyph : int
        The glyph id.

    Returns
    -------
    PathData or None
        The outline in user units, or None when the font has no path for the glyph.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._outlines import glyph_outline
    >>> font = font_for("a", "sans-serif", 13.7)
    >>> glyph = font.textToGlyphs("a")[0]
    >>> glyph_outline(font, glyph).bbox.height > 0
    True
    """
    from ...model.pathdata import PathData
    from ...ops import from_skia

    unit = _unit_outline(font, glyph)
    if unit is None:
        path = font.getPath(glyph)
        return None if path is None else from_skia(path)
    kinds, values, em = unit
    scaled = (values * (np.float32(font.getSize()) / np.float32(em))).tolist()
    commands = []
    start = 0
    for kind, count in kinds:
        commands.append(kind(*scaled[start:start + count]))
        start += count
    return PathData(commands)


FONTS.on_change(_KEPT.clear)
