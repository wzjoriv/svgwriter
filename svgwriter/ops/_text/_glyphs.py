"""
Per-character glyph placement following SVG 1.1's positioning rules.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from ..._internal._constants import ANCHOR_SHIFT
from ..._internal._drawable import Drawable
from ..._internal._typography._font_constants import KERNING_OFF
from ..._internal._typography._fonts import resolve_font
from ..._internal._typography._outlines import glyph_outline
from ..._internal._typography._shaping import pair_kerning
from ...model.pathdata.data import BBox, PathData
from ...model.transform.matrix import Matrix
from .._constants import DEFAULT_FAMILY, DEFAULT_FONT_SIZE

if TYPE_CHECKING:
    from ..._internal._typography._shaping import ShapedGlyphs
    from ...types import Anchor, FontKerning, FontWeight

__all__ = ["GlyphBox", "layout_glyphs"]


@dataclass
class GlyphBox:
    """One laid-out character: its outline in local glyph space and where it sits.

    Attributes
    ----------
    char : str
        The character.
    outline : PathData
        Glyph outline with its origin on the baseline.
    x, y : float
        Position of the glyph origin.
    angle : float
        Rotation in degrees.
    advance : float
        Advance width of the glyph.
    source : object, optional
        The element the character came from, if any. Defaults to None.
    color : ShapedGlyphs, optional
        Colour glyphs (an emoji) drawn for the cluster this character starts, which have no
        outline. Defaults to None.
    ligature : ShapedGlyphs, optional
        The ligature glyph drawn for the characters starting here, when ``font-variant-ligatures``
        joins them; the characters it joins after this one have no outline. Defaults to None.

    See Also
    --------
    layout_glyphs : Produce glyph boxes for a string.

    Examples
    --------
    >>> from svgwriter.ops._text_ops import layout_glyphs
    >>> box = layout_glyphs("A", x=(5.0,), y=(7.0,))[0]
    >>> (box.char, box.x, box.y)
    ('A', 5.0, 7.0)
    """

    char: str
    outline: PathData
    x: float
    y: float
    angle: float
    advance: float
    source: Any = None
    color: ShapedGlyphs | None = None
    ligature: ShapedGlyphs | None = None

    def __svgwriter__(self) -> Any:
        """The outline enlarged with its baseline, advance box and origin (``doc.add(box)``, notebook display)."""
        from ..._internal._handle_previews import glyph_picture

        return glyph_picture(self)

    _repr_svg_ = Drawable._repr_svg_
    _repr_png_ = Drawable._repr_png_

    def placed(self) -> PathData:
        """The outline rotated by ``angle`` and moved to ``(x, y)``.

        Returns
        -------
        PathData
            The glyph outline in text space.

        Examples
        --------
        >>> from svgwriter.ops._text_ops import layout_glyphs
        >>> len(layout_glyphs("A")[0].placed()) > 0
        True
        """
        return self.outline.transformed(Matrix.translate(self.x, self.y) @ Matrix.rotate(self.angle))

    def placed_bbox(self) -> BBox | None:
        """The box of :meth:`placed` without moving the outline when the glyph is upright.

        The outline's own box is computed once per glyph shape (outlines are shared through the
        glyph cache), so measuring text costs one shift per character.

        Returns
        -------
        BBox or None
            The glyph's box in text space; None for a glyph without outline.

        Examples
        --------
        >>> from svgwriter.ops._text_ops import layout_glyphs
        >>> box = layout_glyphs("A", x=[5.0])[0]
        >>> box.placed_bbox() == box.placed().bbox
        True
        """
        if self.angle:
            return self.placed().bbox
        found = self.outline.bbox
        return None if found is None else BBox(found.x + self.x, found.y + self.y, found.width, found.height)


def _pick(values: Sequence[float], index: int) -> float | None:
    return values[index] if index < len(values) else None


def layout_glyphs(
    text: str,
    font_family: str = DEFAULT_FAMILY,
    size: float = DEFAULT_FONT_SIZE,
    *,
    x: Sequence[float] = (0.0,),
    y: Sequence[float] = (0.0,),
    dx: Sequence[float] = (),
    dy: Sequence[float] = (),
    rotate: Sequence[float] = (),
    anchor: Anchor = "start",
    weight: FontWeight = "normal",
    italic: bool = False,
    font_kerning: FontKerning = "auto",
) -> list[GlyphBox]:
    """Place each character following SVG 1.1's per-character positioning rules.

    Parameters
    ----------
    text : str
        Characters to lay out.
    font_family : str, optional
        Family name or comma-separated fallback list. Defaults to "sans-serif".
    size : float, optional
        Font size in user units. Defaults to 16.0.
    x, y : sequence of float, optional
        Absolute positions for the first characters; later ones follow on. Defaults to ``(0.0,)``.
    dx, dy : sequence of float, optional
        Relative shifts per character (each shift carries to the following ones). Defaults to none.
    rotate : sequence of float, optional
        Per-character rotation in degrees; the last value repeats. Defaults to none.
    anchor : {"start", "middle", "end"}, optional
        ``text-anchor`` applied to the whole run. Defaults to "start".
    weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to "normal".
    italic : bool, optional
        Use the italic style. Defaults to False.
    font_kerning : {"auto", "normal", "none"}, optional
        ``"none"`` turns off the font's pair kerning, as the CSS property. Defaults to "auto".

    Returns
    -------
    list of GlyphBox
        One entry per character, whitespace included.

    See Also
    --------
    text_outline : Outline a whole string without per-character control.

    Examples
    --------
    >>> from svgwriter.ops._text_ops import layout_glyphs
    >>> boxes = layout_glyphs("ab", x=(0.0,), y=(10.0,), rotate=(90.0,))
    >>> [(b.char, b.angle) for b in boxes]
    [('a', 90.0), ('b', 90.0)]
    """
    font = resolve_font(font_family, size, weight, italic)
    glyphs = font.textToGlyphs(text)
    advances = font.getWidths(glyphs)
    kerns = [0.0] * len(text)
    for index in range(len(text) - 1 if font_kerning != KERNING_OFF else 0):
        if _pick(x, index + 1) is None and _pick(y, index + 1) is None:
            before, after = pair_kerning(font, text[index:index + 2])
            kerns[index] += before
            kerns[index + 1] += after
    pen_x, pen_y = (x[0] if x else 0.0), (y[0] if y else 0.0)
    boxes = []
    for index, (char, glyph, width) in enumerate(zip(text, glyphs, advances, strict=False)):
        advance = float(width) + kerns[index]
        given_x, given_y = _pick(x, index), _pick(y, index)
        pen_x = given_x if given_x is not None else pen_x
        pen_y = given_y if given_y is not None else pen_y
        pen_x += _pick(dx, index) or 0.0
        pen_y += _pick(dy, index) or 0.0
        angle = _pick(rotate, index)
        angle = angle if angle is not None else (rotate[-1] if rotate else 0.0)
        outline = glyph_outline(font, glyph)
        data = outline if outline is not None else PathData()
        boxes.append(GlyphBox(char, data, pen_x, pen_y, angle, advance))
        pen_x += advance
    if boxes and anchor != "start" and len(x) <= 1:
        shift = ANCHOR_SHIFT[anchor] * (boxes[-1].x + boxes[-1].advance - boxes[0].x)
        boxes = [replace(b, x=b.x - shift) for b in boxes]
    return boxes
