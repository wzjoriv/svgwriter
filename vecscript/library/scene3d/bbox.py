"""
3D values: :class:`Point3D`, a point that is also a vector, and :class:`BBox3D`, a box with 27 named points.

They mirror the 2D :class:`~vecscript.Point` and :class:`~vecscript.BBox`: named tuples that unpack, compare
with plain tuples and do element-wise arithmetic. The world is y up, so ``top`` is the highest y, ``left``
the lowest x and ``front`` the highest z (towards a viewer looking from the front).
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, NamedTuple, overload

from ..._internal._messages import count
from ._constants import ALIGN_SHARE, ALIGNMENTS, ANCHOR_AXES, ANCHOR_WORDS, AXES, CENTER_WORDS

if TYPE_CHECKING:
    from numpy.typing import DTypeLike

    from ...types import Point3DLike

__all__ = ["BBox3D", "Point3D", "anchor_names", "anchor_shares"]


class Point3D(NamedTuple):
    """A 3D point that is also a vector.

    A named tuple, so it unpacks and compares as ``(x, y, z)``. Arithmetic is element-wise like numpy:
    ``+`` and ``-`` take another point or triple, whose coordinates may be lengths (``("1cm", 0, 0)``), and ``*``
    and ``/`` a plain number or triple of them; ``abs(p)`` is the
    length.

    Parameters
    ----------
    x, y, z : float
        Coordinates.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> top = scene3d.Point3D(0, 1, 0)
    >>> top + (0, 0.25, 0), top * 2, -top
    (Point3D(x=0.0, y=1.25, z=0.0), Point3D(x=0.0, y=2.0, z=0.0), Point3D(x=-0.0, y=-1.0, z=-0.0))
    >>> abs(scene3d.Point3D(2, 3, 6))
    7.0
    """

    x: float
    y: float
    z: float

    def __add__(self, other: object) -> Point3D:  # type: ignore[override]
        ox, oy, oz = _offset(other)
        return Point3D(self.x + ox, self.y + oy, self.z + oz)

    __radd__ = __add__

    def __sub__(self, other: object) -> Point3D:
        ox, oy, oz = _offset(other)
        return Point3D(self.x - ox, self.y - oy, self.z - oz)

    def __rsub__(self, other: object) -> Point3D:
        ox, oy, oz = _offset(other)
        return Point3D(ox - self.x, oy - self.y, oz - self.z)

    def __mul__(self, other: object) -> Point3D:  # type: ignore[override]
        ox, oy, oz = _triple(other)
        return Point3D(self.x * ox, self.y * oy, self.z * oz)

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> Point3D:
        ox, oy, oz = _triple(other)
        return Point3D(self.x / ox, self.y / oy, self.z / oz)

    def __neg__(self) -> Point3D:
        return Point3D(-float(self.x), -float(self.y), -float(self.z))

    def __abs__(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def __array__(self, dtype: DTypeLike | None = None, copy: object = None) -> Any:
        import numpy as np

        return np.array((self.x, self.y, self.z), dtype=dtype or float)


class _Anchor:
    """A named point of a :class:`BBox3D`, read as a property."""

    def __init__(self) -> None:
        self.name = ""

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
        self.__doc__ = f"The point {name!r} of the box (see :meth:`BBox3D.point`)."

    @overload
    def __get__(self, box: None, owner: type | None = None) -> _Anchor: ...
    @overload
    def __get__(self, box: BBox3D, owner: type | None = None) -> Point3D: ...
    def __get__(self, box: BBox3D | None, owner: type | None = None) -> Point3D | _Anchor:
        return self if box is None else box.point(self.name)


class BBox3D(NamedTuple):
    """An axis-aligned 3D box: its lowest corner and its size.

    A named tuple, so it unpacks as ``x, y, z, width, height, depth``. A node that shows nothing has an
    *empty* box at its origin: zero size, :attr:`empty` true and a false truth value; unions skip it.
    Its 27 named points (corners, edge
    middles, face middles and the center) read as properties named ``vertical_horizontal_depth``:
    ``top_left_front``, ``bottom_center_back``...; the nine 2D names without a depth (``top_center``,
    ``center_left``, ``center``) are at middle depth, as in a 2D box seen from the front.

    Parameters
    ----------
    x, y, z : float
        The lowest corner: left, bottom, back.
    width, height, depth : float
        Sizes along x, y and z.

    See Also
    --------
    Node.bbox : The box of a node in its parent's coordinates.
    Node.world_bbox : The same in the world.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> box = scene3d.BBox3D(0, 0, 0, 2, 1, 4)
    >>> box.top_center, box.bottom_left_front
    (Point3D(x=1.0, y=1.0, z=2.0), Point3D(x=0.0, y=0.0, z=4.0))
    >>> box.top, box.front, box.size
    (1, 4, (2, 1, 4))
    """

    x: float
    y: float
    z: float
    width: float
    height: float
    depth: float

    _empty = False

    @classmethod
    def empty_at(cls, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> BBox3D:
        """An empty box at a point: what a node that shows nothing reports.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> box = scene3d.BBox3D.empty_at(1, 2, 3)
        >>> box.empty, box.size, bool(box)
        (True, (0.0, 0.0, 0.0), False)
        """
        return _EmptyBBox3D(float(x), float(y), float(z), 0.0, 0.0, 0.0)

    @property
    def empty(self) -> bool:
        """Whether nothing was measured: the node shows no mesh, so the box only marks its origin.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Group3D().bbox.empty, scene3d.box().bbox.empty
        (True, False)
        """
        return self._empty

    def __bool__(self) -> bool:
        return not self._empty

    @classmethod
    def from_points(cls, points: Iterable[Point3DLike]) -> BBox3D:
        """The smallest box around *points*.

        Parameters
        ----------
        points : iterable of (float, float, float) or array_like
            The points, or an ``(N, 3)`` array.

        Returns
        -------
        BBox3D
            The box; an empty input gives an empty box at the origin.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.BBox3D.from_points([(0, 0, 0), (2, 1, -1)])
        BBox3D(x=0.0, y=0.0, z=-1.0, width=2.0, height=1.0, depth=1.0)
        """
        import numpy as np

        array = np.asarray(list(points) if not isinstance(points, np.ndarray) else points, dtype=float).reshape(-1, 3)
        if not len(array):
            return BBox3D.empty_at()
        return cls.from_corners(array.min(axis=0), array.max(axis=0))

    @classmethod
    def from_corners(cls, low: Point3DLike, high: Point3DLike) -> BBox3D:
        """The box from its lowest corner to its highest.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.BBox3D.from_corners((-1, 0, -1), (1, 2, 1)).center
        Point3D(x=0.0, y=1.0, z=0.0)
        """
        (x, y, z), (a, b, c) = _triple(low), _triple(high)
        return cls(x + 0.0, y + 0.0, z + 0.0, a - x + 0.0, b - y + 0.0, c - z + 0.0)

    @property
    def low(self) -> Point3D:
        """The lowest corner (left, bottom, back)."""
        return Point3D(self.x, self.y, self.z)

    @property
    def high(self) -> Point3D:
        """The highest corner (right, top, front)."""
        return Point3D(self.right, self.top, self.front)

    @property
    def size(self) -> tuple[float, float, float]:
        """``(width, height, depth)``."""
        return (self.width, self.height, self.depth)

    @property
    def left(self) -> float:
        """Smallest x."""
        return self.x

    @property
    def right(self) -> float:
        """Largest x."""
        return self.x + self.width

    @property
    def bottom(self) -> float:
        """Smallest y (the world is y up)."""
        return self.y

    @property
    def top(self) -> float:
        """Largest y."""
        return self.y + self.height

    @property
    def back(self) -> float:
        """Smallest z."""
        return self.z

    @property
    def front(self) -> float:
        """Largest z (towards a viewer in front)."""
        return self.z + self.depth

    @staticmethod
    def point_names() -> tuple[str, ...]:
        """The 27 canonical names :meth:`point` accepts (it also takes them shortened or in any order).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> names = scene3d.BBox3D.point_names()
        >>> len(names), names[:3]
        (27, ('top_left_back', 'top_left', 'top_left_front'))
        """
        return anchor_names()

    @overload
    def point(self, name: str, /) -> Point3D: ...
    @overload
    def point(self, x: str | float, y: str | float, z: str | float, /) -> Point3D: ...
    def point(self, *where: str | float) -> Point3D:
        """A point on the box, by name or by where it lies along each axis.

        Parameters
        ----------
        *where : str, or three of {"start", "center", "end"} or float
            One name: words for the vertical (``top``, ``bottom``), horizontal (``left``, ``right``) and
            depth (``front``, ``back``) sides joined by ``_`` in any order, an axis left out (or said
            ``center``) meaning its middle: ``"top"`` is the middle of the top face, ``"top_front"`` the
            middle of the top front edge, ``"center"`` the middle of the box. Or three places along x, y
            and z: the low end, the middle or the high end, or a share of the size (0 at the low end, 1 at
            the high end, outside that range beyond it).

        Returns
        -------
        Point3D
            The point.

        Raises
        ------
        ValueError
            If a word is unknown or names one axis twice.
        TypeError
            If neither one name nor three places are given.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> box = scene3d.BBox3D(0, 0, 0, 2, 2, 2)
        >>> box.point("top"), box.point("front_left")
        (Point3D(x=1.0, y=2.0, z=1.0), Point3D(x=0.0, y=1.0, z=2.0))
        >>> box.point("start", 1.5, "end")
        Point3D(x=0.0, y=3.0, z=2.0)
        """
        shares = anchor_shares(where[0]) if len(where) == 1 and isinstance(where[0], str) else _places(where)
        low, size = (self.x, self.y, self.z), self.size
        return Point3D(*(a + share * span + 0.0 for a, span, share in zip(low, size, shares, strict=True)))

    def union(self, *others: BBox3D) -> BBox3D:
        """The smallest box around this one and *others*; empty boxes add nothing.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.BBox3D(0, 0, 0, 1, 1, 1).union(scene3d.BBox3D(2, 0, 0, 1, 1, 1)).width
        3.0
        >>> scene3d.BBox3D(2, 0, 0, 1, 1, 1).union(scene3d.BBox3D.empty_at()).x
        2
        """
        boxes = tuple(box for box in (self, *others) if not box.empty)
        if len(boxes) <= 1:
            return boxes[0] if boxes else self
        return BBox3D.from_corners(tuple(min(box.low[i] for box in boxes) for i in range(3)),  # type: ignore[arg-type]
                                   tuple(max(box.high[i] for box in boxes) for i in range(3)))

    def contains(self, point: Point3DLike) -> bool:
        """Whether *point* lies in the box or on its faces.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.BBox3D(0, 0, 0, 1, 1, 1).contains((0.5, 1, 0))
        True
        """
        return all(a <= v <= b for a, v, b in zip(self.low, _triple(point), self.high, strict=True))

    top_left_back = _Anchor()
    top_left = _Anchor()
    top_left_front = _Anchor()
    top_center_back = _Anchor()
    top_center = _Anchor()
    top_center_front = _Anchor()
    top_right_back = _Anchor()
    top_right = _Anchor()
    top_right_front = _Anchor()
    center_left_back = _Anchor()
    center_left = _Anchor()
    center_left_front = _Anchor()
    center_center_back = _Anchor()
    center = _Anchor()
    center_center_front = _Anchor()
    center_right_back = _Anchor()
    center_right = _Anchor()
    center_right_front = _Anchor()
    bottom_left_back = _Anchor()
    bottom_left = _Anchor()
    bottom_left_front = _Anchor()
    bottom_center_back = _Anchor()
    bottom_center = _Anchor()
    bottom_center_front = _Anchor()
    bottom_right_back = _Anchor()
    bottom_right = _Anchor()
    bottom_right_front = _Anchor()


for _name, _value in vars(BBox3D).items():
    if isinstance(_value, _Anchor) and not _value.name:
        _value.__set_name__(BBox3D, _name)


def anchor_names() -> tuple[str, ...]:
    """The 27 canonical names of a box's points, ``vertical_horizontal_depth``, top to bottom, left to right, back to front.

    Examples
    --------
    >>> from vecscript.library.scene3d.bbox import anchor_names
    >>> anchor_names()[12:15]
    ('center_center_back', 'center', 'center_center_front')
    """
    names = []
    for vertical in ("top", "center", "bottom"):
        for horizontal in ("left", "center", "right"):
            for depth in ("back", "center", "front"):
                words = [vertical, horizontal] + ([] if depth == "center" else [depth])
                names.append("center" if words == ["center", "center"] else "_".join(words))
    return tuple(names)


def anchor_shares(name: str) -> tuple[float, float, float]:
    """Where the point *name* lies along x, y and z, each 0 (low end) to 1 (high end).

    Examples
    --------
    >>> from vecscript.library.scene3d.bbox import anchor_shares
    >>> anchor_shares("top_left_front"), anchor_shares("back")
    ((0.0, 1.0, 1.0), (0.5, 0.5, 0.0))
    """
    shares = [0.5, 0.5, 0.5]
    seen: set[int] = set()
    for word in name.lower().split("_"):
        if word in CENTER_WORDS:
            continue
        if word not in ANCHOR_WORDS:
            raise ValueError(f"unknown point name {name!r}: use {', '.join(ANCHOR_WORDS)} and center, joined by '_'")
        axis, share = ANCHOR_WORDS[word]
        if axis in seen:
            raise ValueError(f"point name {name!r} names the {ANCHOR_AXES[axis]} side twice")
        seen.add(axis)
        shares[axis] = share
    return (shares[0], shares[1], shares[2])


class _EmptyBBox3D(BBox3D):
    """The box of a node that shows nothing: zero size at its origin (``BBox3D.empty_at``)."""

    __slots__ = ()

    _empty = True

    def __repr__(self) -> str:
        return f"BBox3D.empty_at({self.x!r}, {self.y!r}, {self.z!r})"

    def __reduce__(self) -> Any:
        return BBox3D.empty_at, (self.x, self.y, self.z)

    def _replace(self, **fields: float) -> BBox3D:
        return BBox3D(*self)._replace(**fields)


def _places(where: tuple[str | float, ...]) -> tuple[float, float, float]:
    if len(where) != 3:
        raise TypeError(f"point() takes one name or three places (x, y, z), got {count(len(where), 'value')}")
    shares = []
    for place, axis in zip(where, AXES, strict=True):
        if isinstance(place, str):
            if place not in ALIGNMENTS:
                raise ValueError(f"{axis} is one of {', '.join(map(repr, ALIGNMENTS))} or a number, got {place!r}")
            shares.append(ALIGN_SHARE[place])
        else:
            shares.append(float(place))
    return (shares[0], shares[1], shares[2])


def _triple(value: object) -> tuple[float, float, float]:
    """A plain number broadcast to ``(v, v, v)`` or a three-item sequence of them, as floats (factors: no units)."""
    from ._math import plain_number

    hint = "a point scales by plain numbers"
    if not isinstance(value, (tuple, list)) and not hasattr(value, "__array__"):
        number = plain_number(value, "a factor", hint)
        return number, number, number
    try:
        x, y, z = value  # type: ignore[misc]
    except (TypeError, ValueError):
        raise TypeError(f"expected a number or an (x, y, z) triple, got {value!r}") from None
    return plain_number(x, "a factor", hint), plain_number(y, "a factor", hint), plain_number(z, "a factor", hint)


def _offset(value: object) -> tuple[float, float, float]:
    """A number broadcast to ``(v, v, v)`` or a three-item sequence, as floats; lengths with units convert."""
    from ._units import world_length

    if not isinstance(value, (tuple, list)) and not hasattr(value, "__array__"):
        number = world_length(value, "offset")  # type: ignore[arg-type]
        return number, number, number
    try:
        x, y, z = value  # type: ignore[misc]
    except (TypeError, ValueError):
        raise TypeError(f"expected a number or an (x, y, z) triple, got {value!r}") from None
    return world_length(x, "offset"), world_length(y, "offset"), world_length(z, "offset")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
