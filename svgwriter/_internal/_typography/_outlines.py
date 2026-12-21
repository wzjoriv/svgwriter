"""
Glyph outlines kept once per face and glyph, at the size skia makes glyph paths, and scaled to each size.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from .._backend import lazy_backend
from .._presets import FONTS
from ._font_constants import OUTLINE_CACHE, PATH_EM

if TYPE_CHECKING:
    import skia as sk

    from ...model.pathdata import PathData
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["glyph_outline"]

_Outline = tuple[tuple[tuple[type, int], ...], np.ndarray]
_KEPT: dict[tuple[int, int], _Outline | None] = {}


def _scalable(path: Any) -> bool:
    """Whether scaling *path* gives exactly the path skia makes at the larger size (no conics, nonzero fill)."""
    return (path.getFillType() == sk.PathFillType.kWinding
            and not path.getSegmentMasks() & int(sk.Path.kConic_SegmentMask))


def _recorded(path: Any) -> _Outline:
    """The command kinds of *path* with their coordinate counts, and its coordinates as float32."""
    from ...ops import from_skia

    kinds: list[tuple[type, int]] = []
    values: list[float] = []
    for command in from_skia(path):
        fields = [value for name, value in vars(command).items() if name != "relative"]
        kinds.append((type(command), len(fields)))
        values.extend(fields)
    return tuple(kinds), np.asarray(values, dtype=np.float32)


def _unit_outline(font: Any, glyph: int) -> _Outline | None:
    """The kept outline of *glyph* at :data:`PATH_EM`, or None when it cannot be scaled exactly."""
    key = (font.getTypeface().uniqueID(), glyph)
    if key not in _KEPT:
        if len(_KEPT) >= OUTLINE_CACHE:
            _KEPT.clear()
        path = font.makeWithSize(PATH_EM).getPath(glyph)
        _KEPT[key] = _recorded(path) if path is not None and _scalable(path) else None
    return _KEPT[key]


def glyph_outline(font: Any, glyph: int) -> PathData | None:
    """The outline of *glyph* in *font* at the font's size, origin on the baseline; None when it has none.

    skia makes every glyph path unhinted at one size and scales it, so the outline is kept once per
    face (its variation position included, as each position is its own typeface) and glyph, and scaled
    here with the same single-precision arithmetic: the result equals ``from_skia(font.getPath(glyph))``.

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
    >>> from svgwriter.ops import from_skia
    >>> font = font_for("a", "sans-serif", 13.7)
    >>> glyph = font.textToGlyphs("a")[0]
    >>> glyph_outline(font, glyph) == from_skia(font.getPath(glyph))
    True
    """
    from ...model.pathdata import PathData
    from ...ops import from_skia

    unit = _unit_outline(font, glyph)
    if unit is None:
        path = font.getPath(glyph)
        return None if path is None else from_skia(path)
    kinds, values = unit
    scaled = (values * (np.float32(font.getSize()) / np.float32(PATH_EM))).tolist()
    commands = []
    start = 0
    for kind, count in kinds:
        commands.append(kind(*scaled[start:start + count]))
        start += count
    return PathData(commands)


FONTS.on_change(_KEPT.clear)
