"""
``Character`` and ``CharacterRange``: live handles on characters of a ``<text>``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any, NoReturn

from ...._internal._pictured import Pictured
from ...attributes.names import CSS_PROPERTIES, PRESENTATION_ATTRIBUTES, svg_name
from ._clusters import cluster_bounds
from ._isolate import RangeEffects
from ._textlayout import collect, number_list

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....ops._text_ops import GlyphBox
    from ....types import FontKerning, FontVariantLigatures, LengthLike, PaintLike
    from ...pathdata.data import BBox
    from ...transform.matrix import Point
    from ..shapes import Path
    from ._spans import TSpan
    from ._text import Text

__all__ = ["Character", "CharacterRange"]


class _Characters(RangeEffects):
    """Shared behavior of the characters ``[start, stop)`` of a text."""

    __slots__ = ("start", "stop", "text")

    text: Text
    start: int
    stop: int

    fill: PaintLike
    stroke: PaintLike
    stroke_width: LengthLike
    opacity: float
    fill_opacity: float
    stroke_opacity: float
    font_family: str
    font_size: LengthLike
    font_weight: str | int
    font_style: str
    font_kerning: FontKerning
    font_variant_ligatures: FontVariantLigatures
    text_decoration: str
    letter_spacing: LengthLike
    baseline_shift: LengthLike | str

    def __svgwriter__(self) -> Any:
        """The owning text with these characters highlighted (``doc.add(text[1:3])``, notebook display)."""
        from ...._internal._handle_previews import characters_picture

        return characters_picture(self.text, [(self.start, self.stop)], repr(self))

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def __init__(self, text: Text, start: int, stop: int) -> None:
        object.__setattr__(self, "text", text)
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "stop", stop)

    @property
    def chars(self) -> str:
        """The characters of the handle as a string.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("Hello", x=0, y=10)[1:4].chars
        'ell'
        """
        return self.text.characters[self.start:self.stop]

    def _boxes(self) -> list[GlyphBox]:
        return self.text.glyph_boxes()[self.start:self.stop]

    @property
    def bbox(self) -> BBox:
        """Tight box of these characters in the text's parent coordinates.

        Returns
        -------
        BBox
            The box; :attr:`BBox.empty` at the first character's pen position when the characters have
            no outline (for example spaces).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("Hi", x=0, y=20)[0].bbox.empty, svg.text("a b", x=0, y=20)[1].bbox.empty
        (False, True)
        """
        from ...pathdata.data import BBox, PathData

        boxes = self._boxes()
        data = sum((b.placed(color_glyphs=True) for b in boxes), PathData())
        if len(data):
            return data.transformed(self.text.matrix).bbox
        return BBox.empty_at(*self.text.matrix.map(boxes[0].x, boxes[0].y) if boxes else self.text.matrix.map(0.0, 0.0))

    def _shift(self, name: str, amount: float) -> None:
        count = len(self.text.characters)
        values = number_list(self.text.get(name))
        values += [0.0] * (count - len(values))
        values[self.start] += amount
        if self.stop < count:
            values[self.stop] -= amount
        while values and values[-1] == 0.0:
            values.pop()
        self.text.set(name, tuple(values) if values else None)

    def translate(self, dx: float, dy: float = 0.0) -> Self:
        """Move only these characters, leaving the rest where they are.

        The move is written into the text's ``dx`` and ``dy`` lists, so the
        text stays selectable.

        Parameters
        ----------
        dx : float
            Horizontal shift in user units.
        dy : float, optional
            Vertical shift in user units. Defaults to 0.

        Returns
        -------
        Character or CharacterRange
            This handle, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("abc", x=0, y=10)
        >>> _ = t[1].translate(0, -4)
        >>> t.dy
        (0.0, -4.0, 4.0)
        """
        if self.start == self.stop:
            return self
        if dx:
            self._shift("dx", dx)
        if dy:
            self._shift("dy", dy)
        return self

    def rotate(self, degrees: float) -> Self:
        """Rotate each of these characters about its own baseline origin.

        The angle is added to the text's per-character ``rotate`` list.

        Parameters
        ----------
        degrees : float
            Rotation to add, clockwise in degrees.

        Returns
        -------
        Character or CharacterRange
            This handle, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("abc", x=0, y=10)
        >>> _ = t[1].rotate(20)
        >>> t.rotate_
        (0.0, 20.0, 0.0)
        """
        count = len(self.text.characters)
        given = number_list(self.text.get("rotate"))
        angles = [given[i] if i < len(given) else (given[-1] if given else 0.0) for i in range(count)]
        for index in range(self.start, self.stop):
            angles[index] += degrees
        while len(angles) > 1 and angles[-1] == angles[-2]:
            angles.pop()
        self.text.set("rotate", None if angles == [0.0] else tuple(angles))
        return self

    def _unsupported(self, operation: str) -> NoReturn:
        raise TypeError(
            f"SVG text cannot {operation} part of a text; use text.glyphs()[{self._where()}] "
            "for outline paths you can transform freely"
        )

    def _where(self) -> str:
        return f"{self.start}:{self.stop}"

    def scale(self, *args: Any, **kwargs: Any) -> NoReturn:
        """Not supported: SVG text cannot scale part of a text.

        Raises
        ------
        TypeError
            Always; use :meth:`Text.glyphs` for outlines that can be scaled.

        See Also
        --------
        Character.to_path : One outline path for these characters.
        """
        self._unsupported("scale")

    def skew(self, *args: Any, **kwargs: Any) -> NoReturn:
        """Not supported: SVG text cannot skew part of a text.

        Raises
        ------
        TypeError
            Always; use :meth:`Text.glyphs` for outlines that can be skewed.

        See Also
        --------
        Character.to_path : One outline path for these characters.
        """
        self._unsupported("skew")

    def to_path(self, **kwargs: Any) -> Path:
        """These characters' outlines as one ``<path>``.

        The path is styled like the first character's run and includes the
        text's transform.

        Parameters
        ----------
        **kwargs
            Attributes set on the resulting path.

        Returns
        -------
        Path
            The outline path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.text("Hi", x=0, y=20, fill="red")[0].to_path(stroke="blue")
        >>> p.get("fill"), p.get("stroke")
        ('red', 'blue')
        """
        from ...pathdata.data import PathData

        boxes = self._boxes()
        data = sum((b.placed(color_glyphs=True) for b in boxes), PathData()).transformed(self.text.matrix)
        path = self.text._styled_path(data, boxes[0].source if boxes else None, authored=True)
        path.update(**kwargs)
        return path

    def wrap(self, **properties: Any) -> TSpan:
        """Wrap these characters in a ``<tspan>`` and return it.

        The characters are replaced in place by a span carrying *properties*.

        Parameters
        ----------
        **properties
            Attributes of the new :class:`TSpan`.

        Returns
        -------
        TSpan
            The new span.

        Raises
        ------
        ValueError
            When the range is empty or crosses existing ``<tspan>`` boundaries.

        Notes
        -----
        Collapsed whitespace inside the range is wrapped as written in the
        source, so it stays collapsed.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("Hello world", x=0, y=20)
        >>> str(t[0:5].wrap(font_weight="bold"))
        '<tspan font-weight="bold">Hello</tspan>'
        """
        from ._spans import TSpan

        chars = collect(self.text)[self.start:self.stop]
        if not chars:
            raise ValueError("cannot wrap an empty range")
        first, last = chars[0], chars[-1]
        if first.chain != last.chain or first.child != last.child:
            raise ValueError("the range crosses existing <tspan> boundaries; wrap smaller pieces")
        owner = first.chain[0]
        string = owner.children[first.child]
        assert isinstance(string, str)
        span = TSpan(string[first.offset:last.offset + 1], **properties)
        span.parent = owner
        pieces = [part for part in (string[:first.offset], span, string[last.offset + 1:]) if part]
        owner.children[first.child:first.child + 1] = pieces
        return span

    def __setattr__(self, name: str, value: Any) -> None:
        """``rng.fill = "red"`` (any presentation attribute) styles the range's ``<tspan>``.

        A ``<tspan>`` that holds exactly these characters takes the property, so
        setting several properties on one range writes one span; otherwise the
        range is wrapped in a new one.
        """
        if svg_name(name) in PRESENTATION_ATTRIBUTES or svg_name(name) in CSS_PROPERTIES:
            span = self._span()
            if span is None:
                self.wrap(**{name: value})
            else:
                setattr(span, name, value)
            return
        raise AttributeError(f"{type(self).__name__} has no attribute {name!r}")

    def _span(self) -> Any:
        """The innermost ``<tspan>`` holding exactly these characters, or None."""
        chars = collect(self.text)
        if not 0 <= self.start < self.stop <= len(chars):
            return None
        for owner in chars[self.start].chain:
            if owner is self.text or owner.tag != "tspan":
                break
            inside = [index for index, char in enumerate(chars) if any(item is owner for item in char.chain)]
            if inside == list(range(self.start, self.stop)):
                return owner
        return None


class Character(_Characters):
    """A live handle on character *index* of a ``<text>`` (``text[i]``).

    Parameters
    ----------
    text : Text
        The text the character belongs to.
    index : int
        Zero-based index into :attr:`Text.characters`.

    Notes
    -----
    Moves and rotations edit the text's ``dx``/``dy``/``rotate`` lists, so the
    result is still selectable SVG text. Scale and skew have no
    per-character form in SVG; use :meth:`Text.glyphs` for outlines that can
    be transformed freely.

    Examples
    --------
    >>> import svgwriter as svg
    >>> t = svg.text("abc", x=0, y=10)
    >>> t[1].translate(0, -4).rotate(20)
    Character('b', 1)
    >>> t.dy, t.rotate_
    ((0.0, -4.0, 4.0), (0.0, 20.0, 0.0))
    """

    __slots__ = ("_index",)

    def __init__(self, text: Text, index: int, start: int | None = None, stop: int | None = None) -> None:
        start = index if start is None else start
        super().__init__(text, start, start + 1 if stop is None else stop)
        object.__setattr__(self, "_index", index)

    @property
    def index(self) -> int:
        """Zero-based index of the character in the text.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("abc", x=0, y=10)[2].index
        2
        """
        return self._index

    def _where(self) -> str:
        return str(self.start)

    @property
    def char(self) -> str:
        """The character itself.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("abc", x=0, y=10)[1].char
        'b'
        """
        return self.text.characters[self.start:self.stop]

    @property
    def position(self) -> Point:
        """Baseline origin of the glyph in the text's local coordinates.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("abc", x=5, y=10)[0].position.y
        10.0
        """
        from ...transform.matrix import Point

        box = self._boxes()[0]
        return Point(box.x, box.y)

    @property
    def angle(self) -> float:
        """Per-character rotation in degrees.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("abc", x=0, y=10)
        >>> _ = t[1].rotate(20)
        >>> t[1].angle
        20.0
        """
        return self._boxes()[0].angle

    def __repr__(self) -> str:
        return f"Character({self.char!r}, {self._index})"


class CharacterRange(_Characters):
    """A live handle on characters ``[start, stop)`` of a ``<text>`` (``text[a:b]``).

    Setting a presentation attribute on the range wraps it in a styled ``<tspan>``.

    Parameters
    ----------
    text : Text
        The text the characters belong to.
    start : int
        Index of the first character.
    stop : int
        Index one past the last character.

    Examples
    --------
    >>> import svgwriter as svg
    >>> t = svg.text("Hello world", x=0, y=20)
    >>> t[6:11].fill = "red"
    >>> str(t)
    '<text x="0" y="20">Hello <tspan fill="red">world</tspan></text>'
    """

    __slots__ = ()

    def __len__(self) -> int:
        return self.stop - self.start

    def __iter__(self) -> Iterator[Character]:
        bounds = cluster_bounds(self.text.characters)
        return (Character(self.text, i, bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)
                if self.start <= bounds[i] < self.stop)

    def __repr__(self) -> str:
        return f"CharacterRange({self.chars!r}, {self.start}, {self.stop})"
