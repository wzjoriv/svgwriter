"""
``FontBuilder``: turn drawings into an OpenType font, a web font or an icon font.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._pictured import Pictured
from ...model.elements import Element
from ._compile import FontInfo, GlyphRecord, compile_font
from ._constants import (
    CSS_FORMATS,
    DEFAULT_ASCENT,
    DEFAULT_CAP_HEIGHT,
    DEFAULT_DESCENT,
    DEFAULT_FAMILY,
    DEFAULT_ICON_PREFIX,
    DEFAULT_STYLE,
    DEFAULT_UNITS_PER_EM,
    DEFAULT_VERSION,
    DEFAULT_WEIGHT,
    DEFAULT_X_HEIGHT,
    PRIVATE_USE_END,
    PRIVATE_USE_START,
)
from ._glyphs import base_records, char_name, font_format, icon_name, place
from ._sheet import cheatsheet, icon_css

if TYPE_CHECKING:
    from ...document import Document
    from ...ops.typeface import Typeface
    from ...types import PathLike

__all__ = ["FontBuilder"]


class FontBuilder:
    """Build a font from drawings: letters from shapes, icons on private-use code points.

    Drawings keep svgwriter's y-down coordinates. A glyph's baseline is the
    drawing's ``y=0`` (move it with ``baseline=``), so letters are drawn
    above the baseline at negative y and descenders below it at positive y;
    one drawing unit is ``scale`` font units. The outline is shifted so its
    left edge sits ``left`` units after the glyph origin. A drawing with a
    gradient or several colors becomes a color glyph (COLR layers, version 1
    when it has gradients); ``color=`` on :meth:`glyph` and :meth:`icon` decides
    it outright.

    Parameters
    ----------
    family : str, optional
        The family name. Defaults to "Untitled".
    style : str, optional
        The style name ("Regular", "Bold", "Italic", ...). Defaults to "Regular".
    weight : int, optional
        The CSS weight, 100 to 900. Defaults to 400.
    units_per_em : int, optional
        Font units per em. Defaults to 1000.
    ascent, descent : int, optional
        Height above and depth below the baseline, in font units. Default to 800 and 200.
    cap_height, x_height : int, optional
        Height of capitals and of lowercase "x". Default to 700 and 500.
    line_gap : int, optional
        Extra space between lines. Defaults to 0.
    scale : float, optional
        Font units per drawing unit for every glyph. Defaults to 1.0.
    version : str, optional
        The font version. Defaults to "1.000".

    See Also
    --------
    svgwriter.Typeface : Use the built font for text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> fb = svg.FontBuilder(family="Blocks")
    >>> fb.glyph("I", svg.rect(0, -700, 120, 700), left=60, right=60)
    >>> fb.advance("I")
    240
    >>> fb.icon("dot", svg.circle(0, 0, 10))
    '\\ue000'
    >>> blocks = fb.typeface()
    >>> round(svg.text("I", font_family=blocks, font_size=1000).to_path().bbox.height)
    700
    """

    def __svgwriter__(self) -> Any:
        """The glyphs so far as a :meth:`cheatsheet` (``doc.add(builder)``, notebook display)."""
        return self.cheatsheet()

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def __init__(self, family: str = DEFAULT_FAMILY, style: str = DEFAULT_STYLE, weight: int = DEFAULT_WEIGHT, *,
                 units_per_em: int = DEFAULT_UNITS_PER_EM, ascent: int = DEFAULT_ASCENT,
                 descent: int = DEFAULT_DESCENT, cap_height: int = DEFAULT_CAP_HEIGHT,
                 x_height: int = DEFAULT_X_HEIGHT, line_gap: int = 0, scale: float = 1.0,
                 version: str = DEFAULT_VERSION) -> None:
        self.info = FontInfo(family, style, weight, units_per_em, ascent, descent, cap_height, x_height, line_gap,
                             version)
        self.scale = scale
        self._glyphs: dict[str, GlyphRecord] = {}
        self._icons: dict[str, str] = {}
        self._kerning: dict[tuple[str, str], int] = {}

    def glyph(self, char: str, shape: Element | None = None, *, advance: float | None = None, left: float = 0,
              right: float = 0, baseline: float = 0, scale: float | None = None, color: bool | None = None) -> None:
        """Add (or replace) the glyph for one character.

        Parameters
        ----------
        char : str
            The character the glyph draws.
        shape : Element, optional
            Any shape, text or group; fills and strokes both become outline,
            overlaps merge. Defaults to None, an empty glyph such as a space.
        advance : float, optional
            The advance width in font units. Defaults to None: the outline's
            width plus *left* and *right*.
        left, right : float, optional
            Side bearings in font units. Default to 0.
        baseline : float, optional
            The drawing y that becomes the baseline. Defaults to 0.
        scale : float, optional
            Font units per drawing unit. Defaults to None, the builder's *scale*.
        color : bool, optional
            Keep the drawing's colors as a color glyph (COLR layers). Defaults to None: a drawing with
            a gradient or more than one color becomes a color glyph, a one-color drawing a plain glyph
            that takes the text's color. True keeps even one color; False never makes layers.

        Raises
        ------
        ValueError
            If *char* is not one character, an icon already draws it, or an empty glyph has no *advance*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder(scale=10)
        >>> fb.glyph("l", svg.path("M0 -70 V0", stroke="black", stroke_width=8, fill="none"), left=40, right=40)
        >>> fb.advance("l")
        160
        """
        if len(char) != 1:
            raise ValueError(f"glyph() takes one character, got {char!r}")
        self._add(char_name(char), self._claimed(char_name(char), char), shape, advance, left, right, baseline, scale,
                  color)

    def icon(self, name: str, shape: Element, *, char: str | None = None, size: float | None = None,
             color: bool | None = None) -> str:
        """Add an icon: a drawing fitted to the em, on *char* or the next free private-use code point.

        The drawing is scaled to fit the em (ascent plus descent, or *size*)
        and centered in a square advance. Without *char* it takes the next free
        private-use code point (U+E000 upward, in call order); with it, that
        character, so an emoji such as ``"\\U0001f42f"`` shows the drawing. Adding a
        name again replaces its drawing and keeps its code point unless *char*
        names another.

        Parameters
        ----------
        name : str
            The icon's name: its glyph name and CSS class suffix.
        shape : Element
            The drawing, in any coordinates.
        char : str, optional
            The character the icon draws. Defaults to None, a private-use code point.
        size : float, optional
            The icon's box in font units. Defaults to None, ascent plus descent.
        color : bool, optional
            Keep the drawing's colors as a color glyph, as in :meth:`glyph`. Defaults to None (a drawing
            with a gradient or several colors keeps them).

        Returns
        -------
        str
            The character that shows the icon.

        Raises
        ------
        ValueError
            If *char* is not one character, or another glyph or icon already draws it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> hex(ord(fb.icon("home", svg.rect(0, 0, 24, 24))))
        '0xe000'
        >>> fb.icon("tiger", svg.circle(0, 0, 12, fill="orange"), char="\\U0001f42f") == "\\U0001f42f"
        True
        """
        from ...ops.silhouette import silhouette

        glyph_name = icon_name(name)
        codepoint = self._codepoint(glyph_name) if char is None else self._claimed(glyph_name, char)
        box = size if size is not None else self.info.ascent + self.info.descent
        bounds = silhouette(shape).bbox
        extent = max(bounds.width, bounds.height) if bounds else 0
        fit = box / extent if extent else 1.0
        middle = (self.info.ascent - self.info.descent) / 2
        baseline = (bounds.y + bounds.height / 2 if bounds else 0) + middle / fit
        side = (box - (bounds.width if bounds else 0) * fit) / 2
        self._add(glyph_name, codepoint, shape, box, side, side, baseline, fit, color)
        self._icons[name] = glyph_name
        return chr(codepoint)

    def kern(self, left: str, right: str, value: float) -> None:
        """Adjust the space between two glyphs.

        Parameters
        ----------
        left, right : str
            Characters or icon names, already added.
        value : float
            Font units; negative pulls the pair together.

        Raises
        ------
        KeyError
            If either glyph is missing.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> fb.glyph("A", svg.path("M0 0 L300 -700 L600 0 Z"))
        >>> fb.glyph("V", svg.path("M0 -700 L300 0 L600 -700 Z"))
        >>> fb.kern("A", "V", -80)
        """
        self._kerning[self._name(left), self._name(right)] = round(value)

    def advance(self, glyph: str) -> int:
        """A glyph's advance width in font units.

        Parameters
        ----------
        glyph : str
            A character or icon name.

        Returns
        -------
        int
            The advance.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> fb.glyph(" ", advance=250)
        >>> fb.advance(" ")
        250
        """
        return self._glyphs[self._name(glyph)].advance

    @property
    def icons(self) -> dict[str, str]:
        """Each icon name with the character that shows it, in code point order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> _ = fb.icon("a", svg.rect(0, 0, 1, 1)), fb.icon("b", svg.rect(0, 0, 1, 1))
        >>> list(fb.icons.values())
        ['\\ue000', '\\ue001']
        """
        return {name: chr(self._glyphs[glyph].codepoint or 0) for name, glyph in self._icons.items()}

    def to_bytes(self, file_format: str = "otf") -> bytes:
        """The compiled font.

        Parameters
        ----------
        file_format : {"otf", "ttf", "woff", "woff2"}, optional
            The container, with or without a leading dot. ``otf``, ``woff``
            and ``woff2`` keep the cubic outlines (CFF); ``ttf`` converts them
            to quadratic TrueType curves. Defaults to "otf".

        Returns
        -------
        bytes
            The font file's content. It is dated with ``SOURCE_DATE_EPOCH`` when set, else 1980-01-01, so the
            same glyphs always give the same bytes.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> fb.glyph("o", svg.circle(250, -250, 250))
        >>> fb.to_bytes(".ttf")[:4]
        b'\\x00\\x01\\x00\\x00'
        """
        return compile_font(self.info, self._records(), self._kerning, font_format(file_format))

    def save(self, path: PathLike) -> Path:
        """Write the font; the suffix (``.otf``, ``.ttf``, ``.woff``, ``.woff2``) picks the format.

        Parameters
        ----------
        path : str or os.PathLike
            The file to write.

        Returns
        -------
        pathlib.Path
            The written file.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder(family="Hand")
        >>> # fb.save("Hand.otf"); fb.save("Hand.woff2")
        """
        target = Path(path)
        target.write_bytes(self.to_bytes(target.suffix))
        return target

    def typeface(self) -> Typeface:
        """The font as a :class:`~svgwriter.Typeface`, registered so text can use it at once.

        Returns
        -------
        Typeface
            The family, named after *family*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder(family="Squares")
        >>> fb.glyph("x", svg.rect(0, -500, 500, 500))
        >>> fb.typeface().name
        'Squares'
        """
        from ...ops.typeface import Typeface

        return Typeface.from_files(self.to_bytes(), name=self.info.family)

    def to_css(self, font: str, *, prefix: str = DEFAULT_ICON_PREFIX) -> str:
        """An icon stylesheet: ``@font-face`` for *font* and a ``.prefix-name::before`` class per icon.

        Parameters
        ----------
        font : str
            The font file's URL as the page sees it; its suffix names the format.
        prefix : str, optional
            The class prefix. Defaults to "icon".

        Returns
        -------
        str
            The CSS.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder(family="Icons")
        >>> _ = fb.icon("rocket", svg.rect(0, 0, 24, 24))
        >>> '.icon-rocket::before { content: "\\\\e000"; }' in fb.to_css("Icons.woff2")
        True
        """
        return icon_css(self.info.family, font, CSS_FORMATS[font_format(font)], prefix, self.icons)

    def save_css(self, path: PathLike, font: str, *, prefix: str = DEFAULT_ICON_PREFIX) -> Path:
        """Write :meth:`to_css` to *path*.

        Parameters
        ----------
        path : str or os.PathLike
            The stylesheet to write.
        font : str
            The font file's URL relative to the stylesheet.
        prefix : str, optional
            The class prefix. Defaults to "icon".

        Returns
        -------
        pathlib.Path
            The written stylesheet.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder(family="Icons")
        >>> # fb.save("Icons.woff2"); fb.save_css("icons.css", font="Icons.woff2")
        """
        target = Path(path)
        target.write_text(self.to_css(font, prefix=prefix), encoding="utf-8")
        return target

    def cheatsheet(self, columns: int | None = None) -> Document:
        """A document showing every glyph with its name and code point, color glyphs in their colors.

        Parameters
        ----------
        columns : int, optional
            Cells per row. Defaults to None, six.

        Returns
        -------
        Document
            The sheet; glyphs are drawn as paths, so it needs no font.

        Examples
        --------
        >>> import svgwriter as svg
        >>> fb = svg.FontBuilder()
        >>> _ = fb.icon("star", svg.paths.star(0, 0, 10))
        >>> cheatsheet = fb.cheatsheet()
        >>> "U+E000" in cheatsheet.to_string()
        True
        """
        shown = [record for record in self._glyphs.values() if record.outline]
        return cheatsheet(self.info, shown, columns)

    def _codepoint(self, glyph_name: str) -> int:
        if glyph_name in self._glyphs:
            return self._glyphs[glyph_name].codepoint or PRIVATE_USE_START
        taken = {record.codepoint for record in self._glyphs.values()}
        return next(code for code in range(PRIVATE_USE_START, PRIVATE_USE_END + 1) if code not in taken)

    def _claimed(self, glyph_name: str, char: str) -> int:
        if len(char) != 1:
            raise ValueError(f"an icon draws one character, got char={char!r}")
        holder = next((name for name, record in self._glyphs.items() if record.codepoint == ord(char)), glyph_name)
        if holder != glyph_name:
            owner = next((icon for icon, name in self._icons.items() if name == holder), char)
            raise ValueError(f"{char!r} is already drawn by the icon {owner!r}" if owner != char
                             else f"{char!r} is already drawn by another glyph")
        return ord(char)

    def _name(self, glyph: str) -> str:
        drawn = (next((name for name, record in self._glyphs.items() if record.codepoint == ord(glyph)), None)
                 if len(glyph) == 1 else None)
        name = self._icons.get(glyph) or drawn or (char_name(glyph) if len(glyph) == 1 else glyph)
        if name not in self._glyphs:
            raise KeyError(f"no glyph {glyph!r}; add it with glyph() or icon() first")
        return name

    def _add(self, name: str, codepoint: int, shape: Element | None, advance: float | None, left: float,
             right: float, baseline: float, scale: float | None, color: bool | None = None) -> None:
        factor = self.scale if scale is None else scale
        self._glyphs[name] = place(name, codepoint, shape, advance, left, right, baseline, factor, color)

    def _records(self) -> list[GlyphRecord]:
        return base_records(self.info, set(self._glyphs)) + list(self._glyphs.values())
