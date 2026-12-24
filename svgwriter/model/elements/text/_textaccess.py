"""
Layout, indexing and run access for ``<text>``.
"""

from __future__ import annotations

import importlib
import operator
from collections.abc import Callable, Iterator, Sequence
from typing import TYPE_CHECKING, Any, SupportsIndex, cast, overload

from ...._internal._boxes import measured_box
from ...._internal._constants import COLOR_GLYPH_PROVIDER, ISOLATION_HIDE
from ...._internal._typography._settled import settled_value
from ...attributes.names import PRESENTATION_ATTRIBUTES
from ...transform.matrix import Point
from ..core import Element
from ._character import Character, CharacterRange
from ._clusters import cluster_bounds
from ._constants import DECORATION_OFFSETS, DECORATION_THICKNESS, GLYPH_PROPERTIES
from ._parts import part_layers, parts, type_out
from ._selection import CharacterSelection
from ._textlayout import collect, layout

if TYPE_CHECKING:
    from ....ops._text_ops import GlyphBox
    from ...pathdata.data import BBox, PathData
    from ..shapes import Path
    from ..structure import Group
    from ._spans import TSpan
    from ._text import Text


__all__ = ["TextAccess"]

RUN_PROPERTIES = PRESENTATION_ATTRIBUTES | GLYPH_PROPERTIES


def _positions(index: Sequence[int] | Sequence[bool], count: int) -> list[int]:
    """Character positions from a list of indices (negatives count from the end) or a mask of *count* bools."""
    items = list(index)
    if items and all(type(item).__name__ in ("bool", "bool_") for item in items):
        if len(items) != count:
            raise IndexError(f"a mask needs one bool per character ({count}), got {len(items)}")
        return [position for position, chosen in enumerate(items) if chosen]
    positions = []
    for item in items:
        if not -count <= int(item) < count:
            raise IndexError(f"text has {count} characters, index {item} is out of range")
        positions.append(int(item) % count)
    return positions

if TYPE_CHECKING:
    from .._behavior import PathOperand as _Host
else:
    _Host = object


class TextAccess(_Host):
    """Characters, layout, runs and glyphs; mixed into :class:`~svgwriter.model.elements.Text`."""

    __slots__ = ()

    @property
    def characters(self) -> str:
        """The rendered characters as one string.

        All character data (``tspan`` content included) after SVG's ``xml:space``
        handling: newlines dropped, tabs to spaces, runs of spaces collapsed and
        ends trimmed, unless ``xml:space="preserve"``.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> t = Text("a  b", x=0, y=0)
        >>> span = t.span("c")
        >>> t.characters
        'a bc'
        """
        return "".join(c.char for c in collect(self))

    def _baseline_point(self) -> Point:
        """Start of the first baseline: the first glyph's origin, or ``(0, 0)`` for empty text."""
        boxes = self.glyph_boxes()
        return Point(boxes[0].x, boxes[0].y) if boxes else Point(0.0, 0.0)

    def glyph_boxes(self) -> list[GlyphBox]:
        """Place every character of the text.

        Fonts come from each run's computed style, SVG positioning lists apply
        (innermost ``tspan`` first) and ``text-anchor`` is honored per text chunk.

        Returns
        -------
        list of GlyphBox
            One box per rendered character.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> boxes = Text("Hi", x=0, y=20).glyph_boxes()
        >>> len(boxes)
        2
        """
        return layout(self)

    def _local_bbox(self) -> BBox | None:
        """Tight box of the glyph outlines in local coordinates.

        Returns
        -------
        BBox or None
            ``None`` when no character has an outline.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> Text("Hi", x=0, y=20).local_bbox.empty
        False
        """
        return settled_value(self, "bbox", self._glyph_bbox)

    def _glyph_bbox(self) -> BBox | None:
        from ...pathdata.data import BBox

        left = top = float("inf")
        right = bottom = float("-inf")
        for box in self.glyph_boxes():
            found = box.placed_bbox()
            if found is not None:
                left, top = min(left, found.x), min(top, found.y)
                right, bottom = max(right, found.x + found.width), max(bottom, found.y + found.height)
        return BBox(left, top, right - left, bottom - top) if left <= right else None

    def local_outline(self) -> PathData:
        """Glyph outlines of the text in local coordinates.

        An emoji counts with its silhouette, the union of its color layers' outlines (bitmap emoji
        have none), so ``to_path()``, boolean operations and clipping keep its shape.

        Returns
        -------
        PathData
            All characters' outlines combined.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> len(Text("Hi", x=0, y=20).local_outline()) > 0
        True
        """
        from ...pathdata.data import PathData

        return sum((box.placed(color_glyphs=True) for box in self.glyph_boxes()), PathData())

    def __len__(self) -> int:
        """Number of user-perceived characters (grapheme clusters)."""
        return len(cluster_bounds(self.characters)) - 1

    @overload
    def __getitem__(self, index: int) -> Character: ...
    @overload
    def __getitem__(self, index: slice[int | None, int | None, None]) -> CharacterRange: ...
    @overload
    def __getitem__(self, index: slice) -> CharacterRange | CharacterSelection: ...
    @overload
    def __getitem__(self, index: Sequence[int] | Sequence[bool]) -> CharacterSelection: ...
    def __getitem__(
        self, index: int | slice | Sequence[int] | Sequence[bool]
    ) -> Character | CharacterRange | CharacterSelection:
        """A live :class:`Character` (``text[i]``), :class:`CharacterRange` (``text[a:b]``) or selection.

        A list of positions (``text[[0, 3]]``), a mask with one bool per character, or a stepped slice
        (``text[::2]``) gives a :class:`CharacterSelection` of contiguous runs.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> t = Text("Hello world", x=0, y=20)
        >>> t[-1].char, t[6:].chars, len(t)
        ('d', 'world', 11)
        >>> accented = Text("café!", x=0, y=20)
        >>> len(accented), accented[3].char == "é"
        (5, True)
        """
        bounds = cluster_bounds(self.characters)
        count = len(bounds) - 1
        if isinstance(index, slice):
            start, stop, step = index.indices(count)
            if step != 1:
                return CharacterSelection.of(self, range(start, stop, step), bounds)  # type: ignore[arg-type]
            return CharacterRange(cast("Text", self), bounds[start], bounds[max(start, stop)])
        if not isinstance(index, int) and hasattr(index, "__index__") and getattr(index, "ndim", 0) == 0:
            index = operator.index(cast("SupportsIndex", index))  # a numpy integer scalar
        if not isinstance(index, int):
            return CharacterSelection.of(self, _positions(index, count), bounds)  # type: ignore[arg-type]
        if not -count <= index < count:
            raise IndexError(f"text has {count} characters, index {index} is out of range")
        index %= count
        return Character(cast("Text", self), index, bounds[index], bounds[index + 1])

    def _parts(self, by: str) -> list[tuple[int, int]]:
        """Character ranges, one per ``"letter"``, ``"word"`` or ``"line"`` (for ``Motion.stagger``)."""
        return parts(self, by)

    def _part_layers(self, ranges: Sequence[tuple[int, int]]) -> list[Element] | None:
        """One small ``<text>`` per character range, placed after this one (for ``Motion.stagger``)."""
        return part_layers(self, ranges)

    @staticmethod
    def _type_out(texts: Sequence[Element], shown: Callable[[float], float]) -> None:
        """Type *texts* out letter by letter in place (for ``Motion.typewriter``); see ``type_out``."""
        type_out(texts, shown)

    def __iter__(self) -> Iterator[Character]:  # type: ignore[override]
        """The characters (grapheme clusters) as :class:`Character` handles; ``children`` holds the runs and spans."""
        bounds = cluster_bounds(self.characters)
        text = cast("Text", self)
        return (Character(text, i, bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1))

    @property
    def _local_visible_bbox(self) -> BBox | None:
        """Tight box, in local coordinates, of the characters not hidden with ``visibility="hidden"``.

        Cached like the other boxes (``bbox``, ``local_bbox``, ``visual_bbox``, ``exact_bbox``) and
        refreshed after any change.

        Returns
        -------
        BBox or None
            The box, or None when no visible character has an outline.

        See Also
        --------
        svgwriter.CharacterRange.isolate : Leaves a layer whose visible characters are the range.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> layer = line[6:11].isolate()
        >>> layer._local_visible_bbox.x > line.local_bbox.x
        True
        """
        from ...._internal._boxes import cached_box
        from ._isolate import visible_bbox

        return cached_box(cast("Element", self), "local_visible", lambda: visible_bbox(self))  # type: ignore[arg-type]

    def _pivot_box(self) -> BBox | None:
        """The box of the characters shown: an isolated range turns and scales about its own characters."""
        from ._isolate import HIDDEN

        if any(str(element.get("visibility", "")) == HIDDEN for element in cast("Element", self).iter()):
            return self._local_visible_bbox
        return measured_box(cast("Element", self).local_bbox)  # type: ignore[attr-defined]

    def _run_style(self, source: Element, *, authored: bool = False) -> dict[str, object]:
        """Presentation attributes that apply to glyphs coming from *source*.

        The text's own presentation attributes come first, then those of each
        enclosing ``tspan`` from outermost to innermost, so inner ones win.

        Parameters
        ----------
        source : Element
            The text itself or a descendant run.
        authored : bool, optional
            Leave out the ``visibility`` of spans that only hide characters shown by an isolated copy
            (:meth:`isolate`), for a new element standing on its own. Defaults to False.

        Returns
        -------
        dict
            Attribute names mapped to values.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> t = Text("a", fill="red")
        >>> s = t.span("b", fill="blue")
        >>> t._run_style(t), t._run_style(s)
        ({'fill': 'red'}, {'fill': 'blue'})
        """
        chain = []
        node: Element | None = source
        while node is not None and node is not self:
            chain.append(node)
            node = node.parent
        style = {k: v for k, v in self.attributes.items()
                 if k in RUN_PROPERTIES and k not in self.geometry_attributes and k != "clip-path"}
        for element in reversed(chain):
            internal = authored and element.__dict__.get(ISOLATION_HIDE)
            style.update((k, v) for k, v in element.attributes.items()
                         if k in RUN_PROPERTIES and k not in self.geometry_attributes
                         and not (internal and k == "visibility"))
        return style

    def _styled_path(self, data: PathData, source: Element | None = None, *, authored: bool = False) -> Path:
        from ..shapes import Path

        path = Path(data)
        path.attributes.update(self._run_style(source if source is not None else self, authored=authored))
        return path

    def run_outlines(self) -> list[Path]:
        """Outline paths split by run.

        Consecutive characters that come from the same element share one
        ``<path>``, styled like that element; an emoji adds its silhouette (see
        :meth:`local_outline`). A run with ``text-decoration`` lines
        (its own or its ``tspan`` and ``<text>`` ancestors') is followed by a
        ``<path>`` of those lines in the same style.

        Returns
        -------
        list of Path
            Outline paths in local coordinates.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> t = Text("Hi", x=0, y=20)
        >>> span = t.span("yo", fill="red")
        >>> len(t.run_outlines())
        2
        """
        return self._run_outlines(self.glyph_boxes())

    def _run_outlines(self, boxes: list[GlyphBox], *, color_glyphs: bool = True) -> list[Path]:
        """:meth:`run_outlines` from glyph boxes already laid out; without *color_glyphs* emoji are left out."""
        from ...pathdata.data import PathData

        paths: list[Path] = []
        current: Element | None = None
        data = lines = PathData()
        for index, box in enumerate(boxes):
            if box.source is not current and (len(data) or len(lines)):
                paths += self._run_paths(data, lines, current)
                data = lines = PathData()
            current = box.source
            data = data + box.placed(color_glyphs=color_glyphs)
            lines = lines + self._decoration_lines(box, boxes[index + 1] if index + 1 < len(boxes) else None)
        if len(data) or len(lines):
            paths += self._run_paths(data, lines, current)
        return paths

    def _run_paths(self, data: PathData, lines: PathData, source: Element | None) -> list[Path]:
        """The outline path of a run, then its decoration lines (when it has any)."""
        return [self._styled_path(part, source) for part in (data, lines) if len(part)]

    def _decoration_lines(self, box: GlyphBox, following: GlyphBox | None) -> PathData:
        """The ``text-decoration`` lines under one glyph box, placed like its outline.

        A line reaches on to the *following* box on the same upright baseline, bridging letter and
        word spacing.
        """
        from ...._internal._constants import DECORATION_LINES, DEFAULT_SIZE
        from ...._internal._typography._fonts import font_size
        from ...attributes.cascade import computed
        from ...pathdata.data import PathData
        from ...transform.matrix import Matrix

        source = box.source if isinstance(box.source, Element) else self
        found: set[str] = set()
        node: Element | None = source
        while node is not None:
            found |= set(str(computed(node, "text-decoration", "", []) or "").split()) & DECORATION_LINES
            if node is self:
                break
            node = node.parent
        if not found or not box.advance:
            return PathData()
        size = font_size(computed(source, "font-size", DEFAULT_SIZE, []))
        thickness = size * DECORATION_THICKNESS
        length = box.advance
        if following is not None and box.angle == following.angle == 0 and following.y == box.y:
            gap = following.x - box.x - box.advance
            if 0 < gap < size:
                length += gap
        place = Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle)
        lines = PathData()
        for name in sorted(found):
            top = size * DECORATION_OFFSETS[name] - thickness / 2
            lines = lines + PathData(f"M0 {top}h{length}v{thickness}h{-length}z").transformed(place)
        return lines

    def glyphs(self, *, skip_blank: bool = False) -> Group:
        """One outline ``<path>`` per character, in a ``<g>`` carrying this text's transform.

        Each path is styled like its run (``tspan`` styles included). An emoji becomes a ``<g>`` of its
        color layers instead (paths with their colors and gradients, or an image for bitmap emoji), whose
        layers drawn in the text color take the run's fill; the characters it joins after its first
        (skin tones, ZWJ partners) are empty paths.

        Parameters
        ----------
        skip_blank : bool, optional
            Leave out characters without an outline (spaces); otherwise the
            group's children line up with the character indices. Defaults to
            False.

        Returns
        -------
        Group
            A ``<g>`` of outline paths.

        See Also
        --------
        Text.run_outlines : Outlines merged per run instead.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> g = Text("Hi", x=0, y=20, fill="red").glyphs()
        >>> len(g), g[1].get("fill")
        (2, 'red')
        """
        from ..structure import Group

        group = Group(transform=self.matrix)
        for box in self.glyph_boxes():
            if box.color is not None:
                group.add(self._emoji(box))
                continue
            data = box.placed()
            if skip_blank and not len(data):
                continue
            group.add(self._styled_path(data, box.source))
        return group

    def _emoji(self, box: GlyphBox) -> Group:
        """The color layers of *box*'s emoji placed like the glyph, drawn in its run's style."""
        from ...transform.matrix import Matrix

        assert box.color is not None
        emoji = importlib.import_module(COLOR_GLYPH_PROVIDER).color_group(box.color)
        style = self._run_style(box.source if box.source is not None else self)
        emoji.transform = Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle)
        if "fill" in style and "url(" not in str(style["fill"]):
            emoji.set("color", style["fill"])
        opacity = float(style.get("opacity", 1)) * float(style.get("fill-opacity", 1))  # type: ignore[arg-type]
        if opacity != 1:
            emoji.set("opacity", opacity)
        for name in ("visibility", "display"):
            if name in style:
                emoji.set(name, style[name])
        return emoji

    def span(self, text: str, **kwargs: Any) -> TSpan:
        """Append a ``<tspan>`` and return it.

        Parameters
        ----------
        text : str
            The span's character data.
        **kwargs
            Attributes of the :class:`TSpan`.

        Returns
        -------
        TSpan
            The new span, already a child of this text.

        Examples
        --------
        >>> from svgwriter.model.elements.text import Text
        >>> t = Text("Hello ", x=0, y=20)
        >>> span = t.span("world", fill="red")
        >>> str(span)
        '<tspan fill="red">world</tspan>'
        >>> str(t)
        '<text x="0" y="20">Hello <tspan fill="red">world</tspan></text>'
        """
        from ._spans import TSpan

        return self.add(TSpan(text, **kwargs))
