"""
``PathNode``: a live handle on one node of a ``<path>`` (``path[i]``), and the node slicing behind ``path[a:b]``.
"""

from __future__ import annotations

import operator
from dataclasses import replace
from typing import TYPE_CHECKING, Any, SupportsIndex, cast

from ...._internal._messages import count
from ...._internal._pictured import Pictured
from ...pathdata.commands import ClosePath, CurveTo, MoveTo, PathCommand, QuadTo, SmoothCurveTo, SmoothQuadTo
from ...pathdata.data import PathData
from ...transform.matrix import Point

if TYPE_CHECKING:
    from ....types import PointLike
    from ._path import Path

__all__ = ["PathNode", "node_commands", "node_index", "node_slice"]


def node_commands(data: PathData) -> list[int]:
    """The command numbers of *data* that end on a node: every command but ``Z``."""
    return [number for number, command in enumerate(data) if not isinstance(command, ClosePath)]


def node_index(index: object, count: int) -> int:
    """*index* as a node number in ``0..count``; floats and other non-integers raise :class:`TypeError`."""
    if isinstance(index, float):
        raise TypeError(f"path nodes are counted with integers, got {index!r}; for a place along the path use "
                        "at_length(d) or frame_at(t)")
    try:
        number = operator.index(cast("SupportsIndex", index))
    except TypeError:
        raise TypeError(f"path nodes are counted with integers or sliced, got {type(index).__name__}") from None
    if not -count <= number < count:
        raise IndexError(f"the path has {count} nodes, index {number} is out of range")
    return number % count


def node_slice(data: PathData, nodes: slice) -> PathData:
    """The nodes *nodes* of *data* as their own path data: the first of them, and each subpath's, starts with ``M``.

    A subpath closes with ``Z`` only when all its nodes are in the slice.

    Raises
    ------
    ValueError
        If the slice has a step other than 1.
    """
    numbers = node_commands(data)
    start, stop, step = nodes.indices(len(numbers))
    if step != 1:
        raise ValueError(f"path nodes slice in order, without a step; got step {step}")
    explicit = data.normalize()
    chosen = numbers[start:stop]
    commands: list[PathCommand] = []
    for position, number in enumerate(chosen):
        command = explicit[number]
        if position == 0 or isinstance(command, MoveTo):
            commands.append(MoveTo(command.x, command.y))  # type: ignore[attr-defined]
        else:
            commands.append(command)
        following = number + 1
        if following < len(explicit) and isinstance(explicit[following], ClosePath) and _opens_within(data, number, chosen):
            commands.append(ClosePath())
    return PathData(commands)


def _opens_within(data: PathData, number: int, chosen: list[int]) -> bool:
    """Whether the ``M`` that starts the subpath holding command *number* is among the *chosen* commands."""
    opening = next((index for index in range(number, -1, -1) if isinstance(data[index], MoveTo)), 0)
    return opening in chosen


def _point(value: PointLike) -> Point:
    x, y = value  # type: ignore[misc]
    return Point(float(x), float(y))


class PathNode(Pictured):
    """One node of a ``<path>``: its anchor point and the curve handles on either side; ``path[i]``.

    A node is the end point of a drawing command (``M``, ``L``, ``H``, ``V``, ``C``, ``S``, ``Q``, ``T``,
    ``A``); ``Z`` closes a subpath and is not one. The handle arriving at the anchor is the second control
    point of a cubic or the control point of a quadratic; the handle leaving it belongs to the next command.
    Lines and arcs have no handles (an arc's radii stay on its command). Coordinates are the path's own,
    as in ``d`` and :attr:`~svgwriter.Path.nodes`.

    The handle is live: reading it reads the path's current data, and writing rewrites ``d`` in absolute
    form, with ``H``/``V`` widened to ``L`` and a smooth command whose implied control point is set written
    out in full.

    Attributes
    ----------
    path : Path
        The path the node belongs to.
    index : int
        Its number among the path's nodes, counted from 0 in drawing order.

    See Also
    --------
    svgwriter.Path.nodes : Every end and control point as one array.

    Examples
    --------
    >>> import svgwriter as svg
    >>> p = svg.path("M0 0 C10 0 20 10 30 10 L40 10")
    >>> p[1]
    PathNode(index=1, point=Point(x=30.0, y=10.0), handle_in=Point(x=20.0, y=10.0), handle_out=None)
    >>> p[0].handle_out = (5, -5)
    >>> p[-1].x += 5
    >>> str(p.d)
    'M0 0 C5 -5 20 10 30 10 L45 10'
    """

    __slots__ = ("index", "path")

    path: Path
    index: int

    def __init__(self, path: Path, index: int) -> None:
        self.path = path
        self.index = index

    def __svgwriter__(self) -> Any:
        """The path with this node, its handles and its number marked (``doc.add(path[1])``, notebook display).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.path("M0 0 C10 0 20 10 30 10")[1]._repr_svg_().startswith("<svg")
        True
        """
        from ...._internal._previews import path_node_picture

        return path_node_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def _number(self) -> int:
        """The number of this node's command in ``d``."""
        numbers = node_commands(self.path.d)
        if self.index >= len(numbers):
            raise IndexError(f"the path has {count(len(numbers), 'node')} now, node {self.index} is gone")
        return numbers[self.index]

    def _rewrite(self, number: int, command: PathCommand) -> None:
        commands = self.path.d._editable()
        commands[number] = command
        self.path.d = PathData(commands)

    @property
    def command(self) -> PathCommand:
        """The drawing command ending on this node, in absolute form.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path("M0 0 a5 5 0 0 1 10 0")[1].command)
        'A5 5 0 0 1 10 0'
        """
        return self.path.d.to_absolute()[self._number()]

    @property
    def point(self) -> Point:
        """The anchor; assign a point to move it (its handles stay where they are).

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.path("M0 0 H10 V10")
        >>> p[1].point
        Point(x=10.0, y=0.0)
        >>> p[2].point = (12, 8)
        >>> str(p.d)
        'M0 0 L10 0 L12 8'
        """
        command = self.path.d.normalize()[self._number()]
        return Point(command.x, command.y)  # type: ignore[attr-defined]

    @point.setter
    def point(self, value: PointLike) -> None:
        x, y = _point(value)
        number = self._number()
        self._rewrite(number, replace(self.path.d._editable()[number], x=x, y=y))  # type: ignore[call-arg]

    @property
    def x(self) -> float:
        """The anchor's x; assign to move it across.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.path("M0 0 L10 0")
        >>> p[-1].x += 5
        >>> str(p.d)
        'M0 0 L15 0'
        """
        return self.point.x

    @x.setter
    def x(self, value: float) -> None:
        self.point = (value, self.point.y)

    @property
    def y(self) -> float:
        """The anchor's y; assign to move it up or down.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.path("M0 0 L10 0")
        >>> p[0].y = -4
        >>> str(p.d)
        'M0 -4 L10 0'
        """
        return self.point.y

    @y.setter
    def y(self, value: float) -> None:
        self.point = (self.point.x, value)

    @property
    def handle_in(self) -> Point | None:
        """The control point the curve arrives from, or None where the node ends a line, an arc or a move.

        Raises
        ------
        ValueError
            On assignment, if the node has no such handle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.path("M0 0 Q10 10 20 0 T40 0")
        >>> p[1].handle_in, p[2].handle_in
        (Point(x=10.0, y=10.0), Point(x=30.0, y=-10.0))
        >>> p[2].handle_in = (30, -20)
        >>> str(p.d)
        'M0 0 Q10 10 20 0 Q30 -20 40 0'
        """
        command = self.path.d.normalize()[self._number()]
        if isinstance(command, CurveTo):
            return Point(command.x2, command.y2)
        if isinstance(command, QuadTo):
            return Point(command.x1, command.y1)
        return None

    @handle_in.setter
    def handle_in(self, value: PointLike) -> None:
        x, y = _point(value)
        number = self._number()
        command = self.path.d._editable()[number]
        if isinstance(command, (CurveTo, SmoothCurveTo)):
            command = replace(command, x2=x, y2=y)
        elif isinstance(command, QuadTo):
            command = replace(command, x1=x, y1=y)
        elif isinstance(command, SmoothQuadTo):
            command = QuadTo(x, y, command.x, command.y)
        else:
            raise ValueError(f"node {self.index} ends {_kind(command)}, which has no handle; draw a curve to it "
                             "(curve_to, quad_to) to give it one")
        self._rewrite(number, command)

    @property
    def handle_out(self) -> Point | None:
        """The control point the curve leaves towards, or None where a line, an arc or nothing follows.

        Raises
        ------
        ValueError
            On assignment, if the node has no such handle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.path("M0 0 C0 10 20 10 20 0 S40 -10 40 0")
        >>> p[1].handle_out
        Point(x=20.0, y=-10.0)
        >>> p[1].handle_out = (25, -10)
        >>> str(p.d)
        'M0 0 C0 10 20 10 20 0 C25 -10 40 -10 40 0'
        """
        following = self._number() + 1
        explicit = self.path.d.normalize()
        command = explicit[following] if following < len(explicit) else None
        if isinstance(command, (CurveTo, QuadTo)):
            return Point(command.x1, command.y1)
        return None

    @handle_out.setter
    def handle_out(self, value: PointLike) -> None:
        x, y = _point(value)
        following = self._number() + 1
        commands = self.path.d._editable()
        command = commands[following] if following < len(commands) else None
        if isinstance(command, (CurveTo, QuadTo)):
            command = replace(command, x1=x, y1=y)
        elif isinstance(command, SmoothCurveTo):
            command = CurveTo(x, y, command.x2, command.y2, command.x, command.y)
        elif isinstance(command, SmoothQuadTo):
            command = QuadTo(x, y, command.x, command.y)
        else:
            after = "nothing" if command is None else _kind(command)
            raise ValueError(f"node {self.index} is followed by {after}, so it has no outgoing handle")
        self._rewrite(following, command)

    def __repr__(self) -> str:
        return (f"PathNode(index={self.index}, point={self.point!r}, handle_in={self.handle_in!r}, "
                f"handle_out={self.handle_out!r})")


def _kind(command: Any) -> str:
    """*command* named for messages, with its article."""
    if isinstance(command, MoveTo):
        return "a move"
    if isinstance(command, ClosePath):
        return "a close (Z)"
    return "a line" if command.code in "LHV" else "an arc"
