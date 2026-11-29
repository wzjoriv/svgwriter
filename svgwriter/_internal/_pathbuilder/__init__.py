"""
Fluent construction of path data: the private builder behind ``svg.path()`` and the path library.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

from .._drawable import Drawable
from .._registry import chainable
from .._typing import Self
from . import _curves
from ._curves import CurveCommands

if TYPE_CHECKING:
    from ...model.pathdata.commands import ClosePath, HLineTo, LineTo, MoveTo, PathCommand, VLineTo
    from ...model.pathdata.data import PathData
    from ...model.transform.matrix import Point

__all__ = ["PathBuilder", "path_data"]


def _bind() -> None:
    """Import the command classes on first use: ``_internal`` loads no public package at import time."""
    from ...model.pathdata import commands
    from ...model.pathdata.data import PathData
    from ...model.transform.matrix import Point

    names = {name: getattr(commands, name) for name in commands.__all__} | {"PathData": PathData, "Point": Point}
    globals().update(names)
    for name, value in names.items():
        setattr(_curves, name, value)


class PathBuilder(CurveCommands, Drawable):
    """Accumulate path commands with chained method calls.

    Every drawing method returns the builder and accepts ``relative=True`` to
    emit the lowercase form of the command. The builder tracks the current
    point, so relative commands and closing behave as in SVG.

    Parameters
    ----------
    start : tuple of float, optional
        If given, a ``moveto`` to this point is issued immediately. Defaults to None.

    See Also
    --------
    PathData : The immutable result of `build`.

    Examples
    --------
    >>> from svgwriter._internal._pathbuilder import PathBuilder
    >>> d = PathBuilder().move_to(0, 0).line_to(10, 0).arc_to(5, 5, 0, False, True, 10, 10).close()
    >>> str(d.build())
    'M0 0 L10 0 A5 5 0 0 1 10 10 Z'
    """

    __slots__ = ("_commands", "_current", "_start")

    def __svgwriter__(self) -> Any:
        """The path built so far, outlined (``doc.add(builder)``, notebook display)."""
        from .._previews import path_picture

        return path_picture(self.build())

    def __init__(self, start: tuple[float, float] | None = None) -> None:
        if "Point" not in globals():
            _bind()
        self._commands: list[PathCommand] = []
        self._current = Point(0.0, 0.0)
        self._start = self._current
        if start is not None:
            self.move_to(*start)

    @property
    def current_point(self) -> Point:
        """The pen position after the most recent command.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> PathBuilder((1, 2)).line_to(5, 5, relative=True).current_point
        Point(x=6, y=7)
        """
        return self._current

    def _push(self, command: PathCommand) -> None:
        self._commands.append(command)
        self._current = command.end_point(self._current, self._start)
        if isinstance(command, MoveTo):
            self._start = self._current

    @chainable
    def move_to(self, x: float, y: float, *, relative: bool = False) -> Self:
        """Start a new subpath at a point.

        Lifts the pen and moves it without drawing.

        Parameters
        ----------
        x, y : float
            Target coordinates.
        relative : bool, optional
            Emit the lowercase (relative) form of the command. Defaults to False.

        Returns
        -------
        PathBuilder
            The builder itself, for chaining.

        See Also
        --------
        line_to : Draw to a point instead of moving.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> str(PathBuilder().move_to(1, 2))
        'M1 2'
        """
        self._push(MoveTo(x, y, relative=relative))
        return self

    @chainable
    def line_to(self, x: float, y: float, *, relative: bool = False) -> Self:
        """Draw a straight line to a point.

        Appends an ``L`` (or ``l``) command.

        Parameters
        ----------
        x, y : float
            End point of the line.
        relative : bool, optional
            Emit the lowercase (relative) form of the command. Defaults to False.

        Returns
        -------
        PathBuilder
            The builder itself, for chaining.

        See Also
        --------
        horizontal_to : Axis-aligned line along x.
        vertical_to : Axis-aligned line along y.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> str(PathBuilder().move_to(0, 0).line_to(10, 5))
        'M0 0 L10 5'
        """
        self._push(LineTo(x, y, relative=relative))
        return self

    @chainable
    def horizontal_to(self, x: float, *, relative: bool = False) -> Self:
        """Draw a horizontal line.

        Appends an ``H`` (or ``h``) command; the y coordinate is unchanged.

        Parameters
        ----------
        x : float
            Target x coordinate (an offset when relative).
        relative : bool, optional
            Emit the lowercase (relative) form of the command. Defaults to False.

        Returns
        -------
        PathBuilder
            The builder itself, for chaining.

        See Also
        --------
        line_to : Draw to an arbitrary point.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> str(PathBuilder().move_to(0, 0).horizontal_to(10))
        'M0 0 H10'
        """
        self._push(HLineTo(x, relative=relative))
        return self

    @chainable
    def vertical_to(self, y: float, *, relative: bool = False) -> Self:
        """Draw a vertical line.

        Appends a ``V`` (or ``v``) command; the x coordinate is unchanged.

        Parameters
        ----------
        y : float
            Target y coordinate (an offset when relative).
        relative : bool, optional
            Emit the lowercase (relative) form of the command. Defaults to False.

        Returns
        -------
        PathBuilder
            The builder itself, for chaining.

        See Also
        --------
        line_to : Draw to an arbitrary point.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> str(PathBuilder().move_to(0, 0).vertical_to(10, relative=True))
        'M0 0 v10'
        """
        self._push(VLineTo(y, relative=relative))
        return self

    @chainable
    def close(self) -> Self:
        """Close the current subpath.

        Appends a ``Z`` command and returns the pen to the subpath's start.


        Returns
        -------
        PathBuilder
            The builder itself, for chaining.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> str(PathBuilder().move_to(0, 0).line_to(5, 0).close())
        'M0 0 L5 0 Z'
        """
        self._push(ClosePath())
        return self

    def build(self) -> PathData:
        """Return the accumulated commands as immutable path data.

        Returns
        -------
        PathData
            A snapshot; later builder calls do not affect it.

        Examples
        --------
        >>> from svgwriter._internal._pathbuilder import PathBuilder
        >>> PathBuilder().move_to(0, 0).horizontal_to(5).build()
        PathData('M0 0 H5')
        """
        return PathData(self._commands)

    def __iter__(self) -> Iterator[PathCommand]:
        return iter(self._commands)

    def __len__(self) -> int:
        return len(self._commands)

    def __str__(self) -> str:
        return str(self.build())


def path_data(value: object) -> PathData:
    """*value* as path data: a ``<path>`` gives its ``d``, text is parsed, commands (or a builder) are collected."""
    if "PathData" not in globals():
        _bind()
    if isinstance(value, PathData):
        return value
    if isinstance(value, str):
        return PathData(value)
    d = getattr(value, "d", None)
    if isinstance(d, PathData):
        return d
    return PathData(value)  # type: ignore[arg-type]
