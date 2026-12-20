"""
Making icons: :func:`icon` draws a registered icon into an :class:`Icon` group with its parts named.
"""

from __future__ import annotations

import inspect
from collections.abc import Iterable, Mapping
from typing import Any, cast, overload

from ...model.elements import Element, Group
from ._constants import GRID, NAME, PART, STYLE
from ._registry import ICONS, IconDrawing

__all__ = ["Icon", "icon"]


class Icon(Group):
    """A drawn icon: a group *size* wide whose pieces are reached by part name (``icon["drops"]``).

    Made by :func:`svgwriter.icon`. Everything a :class:`~svgwriter.Group` does works on it; a string index
    returns a named part, so a part can be restyled or animated on its own.

    Examples
    --------
    >>> import svgwriter as svg
    >>> rain = svg.icon("rain")
    >>> rain.name, sorted(rain.parts)
    ('weather.rain', ['cloud', 'drops'])
    >>> rain["drops"].tag
    'path'
    """

    @property
    def name(self) -> str:
        """The full name of the icon drawn (``"weather.rain"``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.icon("search").name
        'ui.search'
        """
        return str(self.__dict__.get(NAME, ""))

    @property
    def parts(self) -> dict[str, Element]:
        """The named parts, by name, in drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> list(svg.icon("sun").parts)
        ['rays', 'disc']
        """
        found: dict[str, Element] = {}
        for element in self.iter():
            label = element.__dict__.get(PART)
            if isinstance(label, str):
                found.setdefault(label, element)
        return found

    @overload
    def __getitem__(self, index: int) -> Element: ...
    @overload
    def __getitem__(self, index: slice) -> list[Element]: ...
    @overload
    def __getitem__(self, index: str) -> Element: ...
    def __getitem__(self, index: int | slice | str) -> Element | list[Element]:
        """A child by position, or a named part by name.

        Raises
        ------
        KeyError
            If *index* is a name no part has; the message lists the parts.
        """
        if not isinstance(index, str):
            return super().__getitem__(index)
        parts = self.parts
        if index not in parts:
            names = ", ".join(map(repr, parts)) or "none"
            raise KeyError(f"icon {self.name!r} has no part {index!r}; its parts are {names}")
        return parts[index]


def icon(name: str, size: float = GRID, *, filled: bool = False, **properties: Any) -> Icon:
    """Draw the icon *name*, *size* wide and tall, in the current color.

    Every icon is drawn on a 24-unit grid with round-capped 2-unit strokes in ``currentColor``, so the
    color comes from ``color=`` (or ``stroke=``), a theme role that sets ``color`` or the parent's color.
    Stroke widths stay in grid units at every size.

    Parameters
    ----------
    name : str
        The icon's full name (``"weather.rain"``) or the last part of it when no other icon ends with it
        (``"rain"``). ``svg.icons.list()`` names them all.
    size : float, optional
        Width and height in user units. Defaults to 24, one user unit per grid unit.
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

    See Also
    --------
    svgwriter.icons : Browse the icons (``list``, ``get``, ``swatches``).
    svgwriter.registry.icon : Add your own.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(48, 48)
    >>> rain = doc.add(svg.icon("rain", size=48, color="steelblue"))
    >>> rain.name, str(rain.get("color"))
    ('weather.rain', 'steelblue')
    >>> svg.icon("heart", filled=True)["heart"].get("fill")
    'currentColor'
    """
    full = ICONS.resolve(name) or name
    draw = ICONS.get(full)
    style: dict[str, Any] = {**STYLE, **properties}
    if "stroke" in properties and "color" not in properties:
        style["color"] = properties["stroke"]
        style["stroke"] = STYLE["stroke"]
    holder = Icon(**style)
    cast("dict[str, Any]", holder.__dict__)[NAME] = full
    board = holder.group()
    if size != GRID:
        board.scale(size / GRID, about=(0, 0))
    _fill(board, _drawn(draw, filled=filled))
    return holder


def _drawn(draw: IconDrawing, *, filled: bool) -> Any:
    """What *draw* returns, asking for the solid variant when it takes ``filled``."""
    try:
        takes = "filled" in inspect.signature(draw).parameters
    except (TypeError, ValueError):
        takes = False
    return draw(filled=filled) if takes else draw()


def _fill(board: Group, drawn: Any) -> None:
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
