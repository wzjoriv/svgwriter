"""
Walking, normalizing, sampling and node editing of path data.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from ..._internal._lazy import lazy_numpy
from ..transform.matrix import Matrix, Point
from ..transform.transform import as_transform
from ._affine import transform_commands
from ._constants import ARC_SAMPLES, ARC_TURN_SPAN, CURVE_EPSILON, CURVE_SAMPLES, NORMALIZED
from .arc import CenterArc, endpoint_to_center
from .commands import (
    ArcTo,
    ClosePath,
    CurveTo,
    HLineTo,
    LineTo,
    MoveTo,
    PathCommand,
    QuadTo,
    SmoothCurveTo,
    SmoothQuadTo,
    VLineTo,
)

if TYPE_CHECKING:
    import numpy as np

    from ...types import TransformLike
    from .data import PathData
else:
    np = lazy_numpy(globals())

__all__ = ["PathGeometry"]

ORIGIN: Final = Point(0.0, 0.0)


def _cubic(p0: Point, p1: Point, p2: Point, p3: Point, t: float) -> Point:
    u = 1.0 - t
    return Point(
        u**3 * p0.x + 3 * u * u * t * p1.x + 3 * u * t * t * p2.x + t**3 * p3.x,
        u**3 * p0.y + 3 * u * u * t * p1.y + 3 * u * t * t * p2.y + t**3 * p3.y,
    )


def _quadratic(p0: Point, p1: Point, p2: Point, t: float) -> Point:
    u = 1.0 - t
    return Point(
        u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
        u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
    )


def _cubic_roots(a: float, b: float, c: float, d: float) -> list[float]:
    """The parameters in (0, 1) where one coordinate of a cubic Bezier with controls *a* to *d* turns."""
    qa, qb, qc = -a + 3 * b - 3 * c + d, 2 * (a - 2 * b + c), b - a
    if abs(qa) < CURVE_EPSILON:
        return [-qc / qb] if abs(qb) > CURVE_EPSILON and 0 < -qc / qb < 1 else []
    discriminant = qb * qb - 4 * qa * qc
    if discriminant < 0:
        return []
    root = discriminant ** 0.5
    return [t for t in ((-qb + root) / (2 * qa), (-qb - root) / (2 * qa)) if 0 < t < 1]


def _quadratic_root(a: float, b: float, c: float) -> list[float]:
    """The parameter in (0, 1) where one coordinate of a quadratic Bezier with controls *a* to *c* turns."""
    denominator = a - 2 * b + c
    return [(a - b) / denominator] if abs(denominator) > CURVE_EPSILON and 0 < (a - b) / denominator < 1 else []


def _arc_turns(arc: CenterArc) -> list[float]:
    """The parameters in (0, 1) where *arc* reaches its extreme x or y."""
    phi = math.radians(arc.rotation)
    cos_phi, sin_phi = math.cos(phi), math.sin(phi)
    turns = []
    for base in (math.atan2(-arc.ry * sin_phi, arc.rx * cos_phi), math.atan2(arc.ry * cos_phi, arc.rx * sin_phi)):
        for k in range(-ARC_TURN_SPAN, ARC_TURN_SPAN + 1):
            t = (base + k * math.pi - arc.start_angle) / arc.sweep if arc.sweep else -1.0
            if 0 < t < 1:
                turns.append(t)
    return turns


def _pairs(command: PathCommand) -> list[tuple[str, str]]:
    names = command.coordinates
    return [(names[i], names[i + 1]) for i in range(0, len(names), 2)] if len(names) % 2 == 0 else []


def _reflect(control: Point, about: Point) -> Point:
    return Point(2 * about.x - control.x, 2 * about.y - control.y)


def _normal(path: PathGeometry, normal: PathData) -> PathData:
    """*normal*, kept as the normalized form of *path* and of itself."""
    path.__dict__[NORMALIZED] = normal
    normal.__dict__[NORMALIZED] = normal
    return normal


class PathGeometry:
    """Absolute walking, normalization, sampling and node editing for :class:`~svgwriter.model.pathdata.PathData`."""

    _commands: tuple[PathCommand, ...]

    def transformed(self, transform: TransformLike) -> PathData:
        """Bake a transform into the coordinates.

        The data is normalized first, so the result uses only absolute
        ``M``, ``L``, ``C``, ``Q``, ``A`` and ``Z``; arcs stay exact arcs.

        Parameters
        ----------
        transform : Matrix or Transform or str
            The transform to apply; text is parsed as an SVG transform list.

        Returns
        -------
        PathData
            New path data with the transform applied.

        See Also
        --------
        normalize : The simplification step used first.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> str(PathData("M0 0 h10").transformed("translate(5 5)"))
        'M5 5 L15 5'
        """
        from .data import PathData

        matrix = transform if isinstance(transform, Matrix) else as_transform(transform).to_matrix()
        moved = PathData(transform_commands(self.normalize(), matrix))
        return _normal(moved, moved)

    def subpaths(self) -> list[PathData]:
        """Split at each ``moveto``.

        Every piece is made absolute, so each can be used on its own.

        Returns
        -------
        list of PathData
            One path per subpath.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> [str(p) for p in PathData("M0 0 h10 M20 20 h5").subpaths()]
        ['M0 0 H10', 'M20 20 H25']
        """
        from .data import PathData

        pieces: list[list[PathCommand]] = []
        for _, command in self.walk():
            if isinstance(command, MoveTo) or not pieces:
                pieces.append([])
            pieces[-1].append(command)
        return [PathData(piece) for piece in pieces]


    def walk(self) -> Iterator[tuple[Point, PathCommand]]:
        """Iterate the commands in absolute form with the pen position before each.

        Yields
        ------
        tuple of (Point, PathCommand)
            The current point before the command, and the command made absolute.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> [(tuple(p), str(c)) for p, c in PathData("M1 1 h2").walk()]
        [((0.0, 0.0), 'M1 1'), ((1.0, 1.0), 'H3')]
        """
        current = start = ORIGIN
        for command in self._commands:
            absolute = command.to_absolute(current)
            yield current, absolute
            current = absolute.end_point(current, start)
            if isinstance(absolute, MoveTo):
                start = current
            elif isinstance(absolute, ClosePath):
                current = start

    def _editable(self) -> list[PathCommand]:
        """Absolute commands with ``H``/``V`` widened to ``L`` so every node has x and y."""
        commands: list[PathCommand] = []
        for current, command in self.walk():
            if isinstance(command, HLineTo):
                command = LineTo(command.x, current.y)
            elif isinstance(command, VLineTo):
                command = LineTo(current.x, command.y)
            commands.append(command)
        return commands

    @property
    def nodes(self) -> np.ndarray:
        """Every coordinate pair (end points and control points) as an ``(N, 2)`` array.

        Coordinates are absolute; ``H``/``V`` count as points on their line.
        Arc radii and flags are not nodes.

        Returns
        -------
        numpy.ndarray
            Array of shape ``(N, 2)``.

        See Also
        --------
        with_nodes : Rebuild the path from edited nodes.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> PathData("M0 0 h10 Q15 5 10 10").nodes.tolist()
        [[0.0, 0.0], [10.0, 0.0], [15.0, 5.0], [10.0, 10.0]]
        """
        pairs = [
            (getattr(c, x), getattr(c, y))
            for c in self._editable()
            for x, y in _pairs(c)
        ]
        return np.array(pairs, dtype=float).reshape(-1, 2)

    def with_nodes(self, nodes: object) -> PathData:
        """Return the same commands with coordinates taken from an ``(N, 2)`` array.

        The commands are made absolute and ``H``/``V`` become ``L`` so every
        node has both coordinates.

        Parameters
        ----------
        nodes : array_like
            New coordinates, in the order and shape returned by `nodes`.

        Returns
        -------
        PathData
            Path data with the new coordinates.

        Raises
        ------
        ValueError
            If the array's shape does not match the path's node count.

        See Also
        --------
        nodes : The coordinate array this method consumes.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> d = PathData("M0 0 L10 0")
        >>> str(d.with_nodes(d.nodes + 1))
        'M1 1 L11 1'
        """
        from .data import PathData

        commands = self._editable()
        array = np.asarray(nodes, dtype=float)
        count = sum(len(_pairs(c)) for c in commands)
        if array.shape != (count, 2):
            raise ValueError(f"expected nodes of shape ({count}, 2), got {array.shape}")
        values = iter(array.tolist())
        rebuilt = []
        for command in commands:
            changes = {}
            for x, y in _pairs(command):
                changes[x], changes[y] = next(values)
            rebuilt.append(replace(command, **changes) if changes else command)
        return PathData(rebuilt)

    def to_absolute(self) -> PathData:
        """Return the path with every command in absolute form.

        Returns
        -------
        PathData
            Equivalent path data using only uppercase commands.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> str(PathData("M1 1 l2 2").to_absolute())
        'M1 1 L3 3'
        """
        from .data import PathData

        return PathData(command for _, command in self.walk())

    def normalize(self) -> PathData:
        """Return absolute commands using only ``M``, ``L``, ``C``, ``Q``, ``A`` and ``Z``.

        ``H`` and ``V`` become ``L``, and smooth curves get their reflected
        control point written out.

        Returns
        -------
        PathData
            Normalized path data.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> str(PathData("M0 0 h10 v5").normalize())
        'M0 0 L10 0 L10 5'
        """
        from .data import PathData

        known: PathData | None = self.__dict__.get(NORMALIZED)
        if known is not None:
            return known
        result: list[PathCommand] = []
        previous: PathCommand | None = None
        last_control: Point | None = None
        for current, command in self.walk():
            if isinstance(command, HLineTo):
                command = LineTo(command.x, current.y)
            elif isinstance(command, VLineTo):
                command = LineTo(current.x, command.y)
            elif isinstance(command, SmoothCurveTo):
                c1 = _reflect(last_control, current) if isinstance(previous, CurveTo) and last_control else current
                command = CurveTo(c1.x, c1.y, command.x2, command.y2, command.x, command.y)
            elif isinstance(command, SmoothQuadTo):
                c1 = _reflect(last_control, current) if isinstance(previous, QuadTo) and last_control else current
                command = QuadTo(c1.x, c1.y, command.x, command.y)
            if isinstance(command, CurveTo):
                last_control = Point(command.x2, command.y2)
            elif isinstance(command, QuadTo):
                last_control = Point(command.x1, command.y1)
            else:
                last_control = None
            result.append(command)
            previous = command
        return _normal(self, PathData(result))

    def extremes(self) -> Iterator[Point]:
        """Iterate the points that bound the outline: every segment's ends and the turning points of its curves.

        The box around them is exact: curves contribute the points where their x or y turns, found
        analytically, instead of samples.

        Yields
        ------
        Point
            Segment ends and curve extremes.

        See Also
        --------
        points : Points sampled along the outline.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> [tuple(p) for p in PathData("M0 0 Q5 10 10 0").extremes()]
        [(0.0, 0.0), (5.0, 5.0), (10.0, 0.0)]
        """
        current = start = ORIGIN
        for command in self.normalize():
            if isinstance(command, ClosePath):
                current = start
                continue
            if isinstance(command, MoveTo):
                start = Point(command.x, command.y)
            end = Point(command.x, command.y)  # type: ignore[attr-defined]
            if isinstance(command, CurveTo):
                c1, c2 = Point(command.x1, command.y1), Point(command.x2, command.y2)
                for t in (*_cubic_roots(current.x, c1.x, c2.x, end.x), *_cubic_roots(current.y, c1.y, c2.y, end.y)):
                    yield _cubic(current, c1, c2, end, t)
            elif isinstance(command, QuadTo):
                c1 = Point(command.x1, command.y1)
                for t in (*_quadratic_root(current.x, c1.x, end.x), *_quadratic_root(current.y, c1.y, end.y)):
                    yield _quadratic(current, c1, end, t)
            elif isinstance(command, ArcTo):
                arc = endpoint_to_center(current, end, command.rx, command.ry, command.rotation, command.large_arc,
                                         command.sweep)
                if arc is not None:
                    yield from (arc.at(t) for t in _arc_turns(arc))
            yield end
            current = end

    def points(self) -> Iterator[Point]:
        """Iterate points sampled along the path's outline.

        Curves and arcs are sampled at fixed resolution; lines contribute their end points.

        Yields
        ------
        Point
            Successive outline points.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> [tuple(p) for p in PathData("M0 0 L1 1").points()]
        [(0.0, 0.0), (1.0, 1.0)]
        """
        current = start = ORIGIN
        for command in self.normalize():
            if isinstance(command, ClosePath):
                current = start
                continue
            if isinstance(command, MoveTo):
                start = Point(command.x, command.y)
            if isinstance(command, (MoveTo, LineTo)):
                yield Point(command.x, command.y)
            elif isinstance(command, CurveTo):
                c1, c2, end = Point(command.x1, command.y1), Point(command.x2, command.y2), Point(command.x, command.y)
                for i in range(1, CURVE_SAMPLES + 1):
                    yield _cubic(current, c1, c2, end, i / CURVE_SAMPLES)
            elif isinstance(command, QuadTo):
                c1, end = Point(command.x1, command.y1), Point(command.x, command.y)
                for i in range(1, CURVE_SAMPLES + 1):
                    yield _quadratic(current, c1, end, i / CURVE_SAMPLES)
            elif isinstance(command, ArcTo):
                end = Point(command.x, command.y)
                arc = endpoint_to_center(current, end, command.rx, command.ry, command.rotation, command.large_arc, command.sweep)
                yield from ([Point(x, y) for x, y in arc.sample(ARC_SAMPLES).tolist()] if arc else [end])
            current = Point(command.x, command.y)  # type: ignore[attr-defined]
