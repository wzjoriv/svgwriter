"""
Points, sizes, rectangles and matrices with skia-python's methods, in plain Python: CanvasKit passes them as arrays.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from typing import Any

from ._support import Partial

__all__ = ["IPoint", "IRect", "ISize", "Matrix", "Point", "Point3", "Rect", "Size"]

IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


class Point(Partial):
    """A point or vector, as ``skia.Point``."""

    __slots__ = ("fX", "fY")

    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        self.fX, self.fY = float(x), float(y)

    def x(self) -> float:
        """The x coordinate."""
        return self.fX

    def y(self) -> float:
        """The y coordinate."""
        return self.fY

    def length(self) -> float:
        """The distance from the origin."""
        return math.hypot(self.fX, self.fY)

    def __iter__(self) -> Iterator[float]:
        return iter((self.fX, self.fY))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and (self.fX, self.fY) == (other.fX, other.fY)

    __hash__ = None  # type: ignore[assignment]

    def __add__(self, other: Point) -> Point:
        return Point(self.fX + other.fX, self.fY + other.fY)

    def __sub__(self, other: Point) -> Point:
        return Point(self.fX - other.fX, self.fY - other.fY)

    def __repr__(self) -> str:
        return f"Point({self.fX:g}, {self.fY:g})"


class IPoint(Point):
    """An integer point, as ``skia.IPoint``."""

    __slots__ = ()

    def __init__(self, x: int = 0, y: int = 0) -> None:
        self.fX, self.fY = int(x), int(y)  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"IPoint({self.fX}, {self.fY})"


class Point3(Partial):
    """A 3D point, as ``skia.Point3``."""

    __slots__ = ("fX", "fY", "fZ")

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        self.fX, self.fY, self.fZ = float(x), float(y), float(z)

    def x(self) -> float:
        """The x coordinate."""
        return self.fX

    def y(self) -> float:
        """The y coordinate."""
        return self.fY

    def z(self) -> float:
        """The z coordinate."""
        return self.fZ

    def __iter__(self) -> Iterator[float]:
        return iter((self.fX, self.fY, self.fZ))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point3) and tuple(self) == tuple(other)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Point3({self.fX:g}, {self.fY:g}, {self.fZ:g})"


class Size(Partial):
    """A width and height, as ``skia.Size``."""

    __slots__ = ("fHeight", "fWidth")

    def __init__(self, width: float = 0.0, height: float = 0.0) -> None:
        self.fWidth, self.fHeight = float(width), float(height)

    def width(self) -> float:
        """The width."""
        return self.fWidth

    def height(self) -> float:
        """The height."""
        return self.fHeight

    def __iter__(self) -> Iterator[float]:
        return iter((self.fWidth, self.fHeight))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Size) and tuple(self) == tuple(other)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.fWidth:g}, {self.fHeight:g})"


class ISize(Size):
    """An integer width and height, as ``skia.ISize``."""

    __slots__ = ()

    def __init__(self, width: int = 0, height: int = 0) -> None:
        self.fWidth, self.fHeight = int(width), int(height)  # type: ignore[assignment]


class Rect(Partial):
    """A rectangle by its edges, as ``skia.Rect``."""

    __slots__ = ("fBottom", "fLeft", "fRight", "fTop")
    _number: Any = float

    def __init__(self, *edges: float) -> None:
        number = self._number
        if len(edges) == 2:
            edges = (0, 0, *edges)
        left, top, right, bottom = (edges or (0, 0, 0, 0))
        self.fLeft, self.fTop, self.fRight, self.fBottom = number(left), number(top), number(right), number(bottom)

    @classmethod
    def MakeLTRB(cls, left: float, top: float, right: float, bottom: float) -> Rect:
        """The rectangle with these edges."""
        return cls(left, top, right, bottom)

    @classmethod
    def MakeXYWH(cls, x: float, y: float, width: float, height: float) -> Rect:
        """The rectangle at ``(x, y)`` of this size."""
        return cls(x, y, x + width, y + height)

    @classmethod
    def MakeWH(cls, width: float, height: float) -> Rect:
        """The rectangle at the origin of this size."""
        return cls(0, 0, width, height)

    @classmethod
    def MakeEmpty(cls) -> Rect:
        """The empty rectangle at the origin."""
        return cls(0, 0, 0, 0)

    def left(self) -> float:
        """The left edge."""
        return self.fLeft

    def top(self) -> float:
        """The top edge."""
        return self.fTop

    def right(self) -> float:
        """The right edge."""
        return self.fRight

    def bottom(self) -> float:
        """The bottom edge."""
        return self.fBottom

    def x(self) -> float:
        """The left edge."""
        return self.fLeft

    def y(self) -> float:
        """The top edge."""
        return self.fTop

    def width(self) -> float:
        """The distance from left to right."""
        return self.fRight - self.fLeft

    def height(self) -> float:
        """The distance from top to bottom."""
        return self.fBottom - self.fTop

    def centerX(self) -> float:
        """The middle between left and right."""
        return (self.fLeft + self.fRight) / 2

    def centerY(self) -> float:
        """The middle between top and bottom."""
        return (self.fTop + self.fBottom) / 2

    def isEmpty(self) -> bool:
        """Whether the rectangle has no area."""
        return not (self.fLeft < self.fRight and self.fTop < self.fBottom)

    def contains(self, x: float, y: float) -> bool:
        """Whether ``(x, y)`` is inside, the right and bottom edges excluded."""
        return self.fLeft <= x < self.fRight and self.fTop <= y < self.fBottom

    def intersect(self, other: Rect) -> bool:
        """Shrink to the overlap with *other* and say whether there is one; unchanged when there is none."""
        left, top = max(self.fLeft, other.fLeft), max(self.fTop, other.fTop)
        right, bottom = min(self.fRight, other.fRight), min(self.fBottom, other.fBottom)
        if not (left < right and top < bottom):
            return False
        self.fLeft, self.fTop, self.fRight, self.fBottom = left, top, right, bottom
        return True

    def join(self, other: Rect) -> None:
        """Grow to cover *other* too; an empty rectangle adds nothing."""
        if other.isEmpty():
            return
        if self.isEmpty():
            self.fLeft, self.fTop, self.fRight, self.fBottom = other
            return
        self.fLeft, self.fTop = min(self.fLeft, other.fLeft), min(self.fTop, other.fTop)
        self.fRight, self.fBottom = max(self.fRight, other.fRight), max(self.fBottom, other.fBottom)

    def roundOut(self) -> IRect:
        """The smallest integer rectangle holding this one."""
        return IRect(math.floor(self.fLeft), math.floor(self.fTop), math.ceil(self.fRight), math.ceil(self.fBottom))

    def offset(self, dx: float, dy: float) -> None:
        """Move by ``(dx, dy)``."""
        self.fLeft, self.fTop, self.fRight, self.fBottom = (self.fLeft + dx, self.fTop + dy, self.fRight + dx,
                                                            self.fBottom + dy)

    def __iter__(self) -> Iterator[float]:
        return iter((self.fLeft, self.fTop, self.fRight, self.fBottom))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Rect) and tuple(self) == tuple(other)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.fLeft:g}, {self.fTop:g}, {self.fRight:g}, {self.fBottom:g})"


class IRect(Rect):
    """An integer rectangle, as ``skia.IRect``."""

    __slots__ = ()
    _number = int


class Matrix(Partial):
    """A 3x3 transform in row order (scale x, skew x, translate x, skew y, ...), as ``skia.Matrix``."""

    __slots__ = ("_values",)

    def __init__(self, values: Sequence[float] = IDENTITY) -> None:
        self._values = [float(value) for value in values]

    @classmethod
    def MakeAll(cls, scale_x: float, skew_x: float, translate_x: float, skew_y: float, scale_y: float,
                translate_y: float, perspective_0: float, perspective_1: float, perspective_2: float) -> Matrix:
        """The matrix with these nine values, row by row."""
        return cls((scale_x, skew_x, translate_x, skew_y, scale_y, translate_y, perspective_0, perspective_1,
                    perspective_2))

    @classmethod
    def Translate(cls, dx: float, dy: float) -> Matrix:
        """The matrix moving by ``(dx, dy)``."""
        return cls((1, 0, dx, 0, 1, dy, 0, 0, 1))

    @classmethod
    def Scale(cls, sx: float, sy: float) -> Matrix:
        """The matrix scaling by *sx* and *sy*."""
        return cls((sx, 0, 0, 0, sy, 0, 0, 0, 1))

    @classmethod
    def RotateDeg(cls, degrees: float) -> Matrix:
        """The matrix turning by *degrees* about the origin."""
        sin, cos = math.sin(math.radians(degrees)), math.cos(math.radians(degrees))
        return cls((cos, -sin, 0, sin, cos, 0, 0, 0, 1))

    @staticmethod
    def _product(first: Sequence[float], second: Sequence[float]) -> list[float]:
        return [sum(first[row * 3 + k] * second[k * 3 + column] for k in range(3))
                for row in range(3) for column in range(3)]

    def preConcat(self, other: Matrix) -> Matrix:
        """Apply *other* before this matrix (this times *other*); returns this matrix."""
        self._values = self._product(self._values, other._values)
        return self

    def postConcat(self, other: Matrix) -> Matrix:
        """Apply *other* after this matrix (*other* times this); returns this matrix."""
        self._values = self._product(other._values, self._values)
        return self

    def invert(self, inverse: Matrix) -> bool:
        """Write the inverse into *inverse* and say whether there is one."""
        a, b, c, d, e, f, g, h, i = self._values
        cofactors = [e * i - f * h, c * h - b * i, b * f - c * e, f * g - d * i, a * i - c * g, c * d - a * f,
                     d * h - e * g, b * g - a * h, a * e - b * d]
        determinant = a * cofactors[0] + b * cofactors[3] + c * cofactors[6]
        if not determinant or not math.isfinite(determinant):
            return False
        inverse._values = [value / determinant for value in cofactors]
        return True

    def mapXY(self, x: float, y: float) -> Point:
        """Where the point ``(x, y)`` lands."""
        a, b, c, d, e, f, g, h, i = self._values
        w = g * x + h * y + i
        return Point((a * x + b * y + c) / w, (d * x + e * y + f) / w)

    def mapPoints(self, points: Sequence[Point]) -> list[Point]:
        """Where each point lands."""
        return [self.mapXY(point.fX, point.fY) for point in points]

    def mapRect(self, rect: Rect) -> Rect:
        """The bounds of *rect*'s corners once mapped."""
        corners = self.mapPoints([Point(rect.fLeft, rect.fTop), Point(rect.fRight, rect.fTop),
                                  Point(rect.fRight, rect.fBottom), Point(rect.fLeft, rect.fBottom)])
        xs, ys = [point.fX for point in corners], [point.fY for point in corners]
        return Rect(min(xs), min(ys), max(xs), max(ys))

    def get(self, index: int) -> float:
        """The value at *index*, row by row."""
        return self._values[index]

    def getScaleX(self) -> float:
        """The x scale."""
        return self._values[0]

    def getScaleY(self) -> float:
        """The y scale."""
        return self._values[4]

    def getSkewX(self) -> float:
        """The x skew."""
        return self._values[1]

    def getSkewY(self) -> float:
        """The y skew."""
        return self._values[3]

    def getTranslateX(self) -> float:
        """The x translation."""
        return self._values[2]

    def getTranslateY(self) -> float:
        """The y translation."""
        return self._values[5]

    def hasPerspective(self) -> bool:
        """Whether the last row is not ``0 0 1``."""
        return self._values[6:] != [0.0, 0.0, 1.0]

    def isIdentity(self) -> bool:
        """Whether the matrix changes nothing."""
        return self._values == list(IDENTITY)

    def __getitem__(self, index: int) -> float:
        return self._values[index]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Matrix) and self._values == other._values

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Matrix({', '.join(f'{value:g}' for value in self._values)})"
