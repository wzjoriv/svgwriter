"""
Making icons: :func:`icon` places a registered icon's ``<symbol>`` through a ``<use>`` in an :class:`Icon` group.
"""

from __future__ import annotations

import inspect
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, cast, overload

from ..._internal._constants import DEFINITION_KEY
from ..._internal._generation import generation, set_generation
from ..._internal._numbers import is_real
from ..._internal._parts import Parts, adopt, part_map
from ...model.elements import Element, Group, Symbol, Use
from ._constants import BOARD, GRID, LINK, NAME, PART, SIDE, STYLE, SYMBOL_PREFIX, VARIANT_SUFFIX
from ._registry import ICONS, IconDrawing

if TYPE_CHECKING:
    from ...model.pathdata.data import BBox, PathData
    from ...types import LengthLike

__all__ = ["Icon", "icon"]

_TEMPLATES: dict[tuple[str, bool, IconDrawing], Symbol] = {}
"""The symbol of each icon drawn so far, by full name, variant and drawing function; placements use copies."""


class Icon(Group):
    """A placed icon: a group *size* wide showing the icon's shared ``<symbol>``, its pieces reached by part name.

    Made by :func:`vecscript.icon`. Everything a :class:`~vecscript.Group` does works on it. It holds a
    linked clone of the icon's symbol (a ``<use>``, see :meth:`~vecscript.Element.clone`), which the
    document defines once however many times the icon is placed. A string index (``icon["drops"]``) or
    :attr:`parts` first turns it into an unlinked clone (copy on write, :meth:`~vecscript.Use.unlinked`):
    the parts become the icon's own children, so a part can be restyled or animated without changing the
    other placements, and its edits are saved with the icon.

    Examples
    --------
    >>> import vecscript as vs
    >>> rain = vs.icon("rain")
    >>> rain.name, rain[0].tag
    ('weather.rain', 'use')
    >>> rain["drops"].tag, [child.tag for child in rain]
    ('path', ['path', 'path'])
    """

    @property
    def name(self) -> str:
        """The full name of the icon drawn (``"weather.rain"``).

        Examples
        --------
        >>> import vecscript as vs
        >>> search = vs.icon("search")
        >>> search.name
        'ui.search'
        """
        return str(self.__dict__.get(NAME, ""))

    @property
    def linked(self) -> bool:
        """Whether the icon still shows the shared symbol: False once a part was read and the drawing copied in.

        Examples
        --------
        >>> import vecscript as vs
        >>> sun = vs.icon("sun")
        >>> before = sun.linked
        >>> _ = sun["rays"]
        >>> before, sun.linked
        (True, False)
        """
        return self._link() is not None

    @property
    def parts(self) -> Parts:
        """The named parts (``icon.parts.drops``, ``icon.parts["drops"]``); reading one makes the drawing the icon's own.

        Examples
        --------
        >>> import vecscript as vs
        >>> sun = vs.icon("sun")
        >>> list(sun.parts)
        ['rays', 'disc']
        >>> sun.parts.rays.stroke = "orange"
        """
        return Parts(self)

    @overload
    def __getitem__(self, index: int) -> Element: ...
    @overload
    def __getitem__(self, index: slice) -> list[Element]: ...
    @overload
    def __getitem__(self, index: str) -> Element: ...
    def __getitem__(self, index: int | slice | str) -> Element | list[Element]:
        """A child by position, or a named part by name (making the drawing the icon's own first).

        Raises
        ------
        KeyError
            If *index* is a name no part has; the message lists the parts.
        """
        if not isinstance(index, str):
            return super().__getitem__(index)
        parts = part_map(self)
        if index not in parts:
            names = ", ".join(map(repr, parts)) or "none"
            raise KeyError(f"icon {self.name!r} has no part {index!r}; its parts are {names}")
        return parts[index]  # type: ignore[no-any-return]

    def _link(self) -> Use | None:
        """The ``<use>`` showing the icon's symbol, or None once the drawing is inline."""
        for child in self.children:
            if isinstance(child, Use) and LINK in child.__dict__:
                return child
        return None

    def _local_bbox(self) -> BBox | None:
        """The box of the drawing the ``<use>`` shows, and of any other children."""
        with self._drawing_in():
            return super()._local_bbox()

    def _layout_bbox(self) -> BBox | None:
        """The icon's square, *size* wide and tall, so icons of one size line up in a layout whatever they draw."""
        side = self.__dict__.get(SIDE)
        if side is None:
            return super()._layout_bbox()
        from ...model.pathdata.data import BBox

        corners = ((0.0, 0.0), (side, 0.0), (0.0, side), (side, side))
        return BBox.from_points(self.matrix.map(x, y) for x, y in corners)

    def _visual_bbox(self) -> BBox | None:
        """The painted box, the drawing's strokes taking this icon's style."""
        with self._drawing_in():
            return super()._visual_bbox()

    def local_outline(self) -> PathData:
        """Union of the outlines of the icon's drawing and any other children."""
        with self._drawing_in():
            return super().local_outline()

    @contextmanager
    def _drawing_in(self) -> Iterator[None]:
        """Measure with the drawing in place of the ``<use>``, styled as the symbol is drawn here."""
        link = self._link()
        if link is None:
            yield
            return
        board = self._board(link)
        at = self.children.index(link)
        object.__setattr__(board, "parent", self)
        list.__setitem__(self.children, at, board)
        try:
            yield
        finally:
            list.__setitem__(self.children, at, link)
            object.__setattr__(board, "parent", None)

    def _board(self, link: Use) -> Group:
        """The unlinked copy of the ``<use>``, kept for measuring until it changes; a throwaway, so making it
        leaves the tree's generation (and the caches keyed on it) as it was."""
        symbol = link.referenced()
        drawing = symbol.__dict__.get(DEFINITION_KEY, id(symbol)) if symbol is not None else None
        key = (id(self), drawing, link.width, link.height)
        kept = self.__dict__.get(BOARD)
        if kept is not None and kept[0] == key:
            return cast("Group", kept[1])
        marker = generation()
        try:
            board = link.unlinked()
        finally:
            set_generation(marker)
        vars(self)[BOARD] = (key, board)
        return board

    def _own_parts(self) -> None:
        """Turn the linked clone into an unlinked one whose pieces are the icon's children, named as drawn."""
        link = self._link()
        if link is None:
            return
        board = link.unlinked()
        vars(self).pop(BOARD, None)
        at = self.children.index(link)
        self.remove(link)
        if board.attributes.keys() - {"transform"}:
            self.insert(at, board)  # the <use> carried attributes of its own: keep them on one group
            return
        named: dict[str, Element] = {}
        for offset, piece in enumerate([child for child in board.children if isinstance(child, Element)]):
            board.remove(piece)
            piece.matrix = board.matrix @ piece.matrix  # type: ignore[attr-defined]
            self.insert(at + offset, piece)
            label = piece.__dict__.get(PART)
            if isinstance(label, str):
                named.setdefault(label, piece)
        adopt(self, named)

def icon(name: str, size: LengthLike = GRID, *, filled: bool = False, **properties: Any) -> Icon:
    """Place the icon *name*, *size* wide and tall, in the current color.

    Every icon is drawn on a 24-unit grid with round-capped 2-unit strokes in ``currentColor``, so the
    color comes from ``color=`` (or ``stroke=``), a theme role that sets ``color`` or the parent's color.
    Stroke widths stay in grid units at every size. The drawing is a ``<symbol>`` the document defines once
    per icon (and once more for its solid variant); each placement is a ``<use>`` of it. Reading a part
    (``icon["drops"]``) gives that placement its own copy of the drawing to restyle or animate.

    Parameters
    ----------
    name : str
        The icon's full name (``"weather.rain"``) or the last part of it when it finds one icon (``"rain"``).
        ``vs.icons.list()`` names them all.
    size : length, optional
        Width and height: user units or a length (``vs.mm(6)``). Defaults to 24, one user unit per grid unit.
    filled : bool, optional
        Draw the solid variant: the main shapes filled instead of outlined. An icon without one draws its
        outline. Defaults to False.
    **properties
        Presentation attributes for the icon's group (``color="tomato"``, ``stroke_width=1.5``, ``opacity=``).
        ``stroke=`` sets the color of the filled shapes too.

    Returns
    -------
    Icon
        The icon, its top left corner at the origin; ``icon["drops"]`` is one of its named parts.

    Raises
    ------
    UnknownNameError
        If no icon has the name, or more than one ends with it; the message names the closest ones.
    ValueError
        If `size` is not a positive length.

    See Also
    --------
    vecscript.icons : Browse the icons (``list``, ``get``, ``swatches``).
    vecscript.registry.icon : Add your own.

    Notes
    -----
    The icon is a component (``icon``): a saved file keeps the name and size, and the edits of its parts,
    and opens as the icon again.

    Examples
    --------
    >>> import vecscript as vs
    >>> doc = vs.Document(96, 48)
    >>> rain = doc.add(vs.icon("rain", size=48, color="steelblue"))
    >>> more = doc.add(vs.icon("rain", size=48)).translate(48, 0)
    >>> rain.name, str(rain.get("color")), doc.to_string().count("<symbol")
    ('weather.rain', 'steelblue', 1)
    >>> vs.icon("heart", filled=True)["heart"].get("fill")
    'currentColor'
    """
    number = size if is_real(size) else getattr(size, "value", None)
    if not is_real(number) or number <= 0:  # type: ignore[operator]
        raise ValueError(f"an icon's size is a positive length, got {size!r}")
    full = ICONS.resolve(name) or name
    draw = ICONS.get(full)
    style: dict[str, Any] = {**STYLE, **properties}
    if "stroke" in properties and "color" not in properties:
        style["color"] = properties["stroke"]
        style["stroke"] = STYLE["stroke"]
    holder = Icon(**style)
    cast("dict[str, Any]", holder.__dict__)[NAME] = full
    cast("dict[str, Any]", holder.__dict__)[SIDE] = float(size) if is_real(size) else size.to_user_units()  # type: ignore[union-attr, arg-type]
    solid = filled and _takes_filled(draw)
    link = _symbol(full, draw, solid).clone(linked=True)
    if size != GRID:
        link.width = link.height = size
    link.__dict__[LINK] = True
    holder.add(link)
    return holder


def _symbol(full: str, draw: IconDrawing, filled: bool) -> Symbol:
    """A fresh copy of the symbol drawing icon *full*, made the first time it is asked for."""
    key = (full, filled, draw)
    template = _TEMPLATES.get(key)
    if template is None:
        template = Symbol(view_box=(0, 0, GRID, GRID), id=SYMBOL_PREFIX + full.replace(".", "-")
                          + (VARIANT_SUFFIX if filled else ""))
        _fill(template, draw(filled=True) if filled else draw())
        vars(template)[DEFINITION_KEY] = key
        _TEMPLATES[key] = template
    return cast("Symbol", template.clone())


def _takes_filled(draw: IconDrawing) -> bool:
    """Whether *draw* has a solid variant (takes ``filled``)."""
    try:
        return "filled" in inspect.signature(draw).parameters
    except (TypeError, ValueError):
        return False


def _fill(board: Element, drawn: Any) -> None:
    """Add what a drawing function returned: a mapping of part names to pieces, an element or a list."""
    if isinstance(drawn, Mapping):
        for label, piece in drawn.items():
            part = _piece(piece)
            part.__dict__[PART] = str(label)
            board.add(part)
    elif isinstance(drawn, Element):
        board.add(drawn)
    elif isinstance(drawn, Iterable):
        board.add_all([_piece(piece) for piece in drawn])
    else:
        raise TypeError(f"an icon drawing returns an element, a list or a mapping of part names, not {type(drawn).__name__}")


def _piece(piece: Any) -> Element:
    """One element for *piece*: itself, or a group of a list of elements."""
    if isinstance(piece, Element):
        return piece
    return Group(*piece)
