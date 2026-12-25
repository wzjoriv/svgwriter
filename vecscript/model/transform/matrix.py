"""
2-D affine matrices in SVG's ``[a b c d e f]`` layout.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, NamedTuple, overload

from ..._internal._lazy import lazy_numpy
from ..._internal._pictured import Pictured, matrix_picture
from ..._internal._typing import Matrix6
from ._constants import EPSILON
from ._matrix_constructors import MatrixConstructors
from ._matrix_text import MatrixText

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import DTypeLike

    from ...types import PointLike, PointsLike
    from ..units.angles import Angle
else:
    np = lazy_numpy(globals())

__all__ = ["IDENTITY", "Decomposition", "Matrix", "Point"]


class Decomposition(NamedTuple):
    """The parts of a :class:`Matrix`: ``M = translate(tx, ty) rotate(angle) skewX(skew_x) scale(sx, sy)``.

    A named tuple, so it unpacks as ``tx, ty, angle, skew_x, sx, sy``.

    Parameters
    ----------
    tx, ty : float
        Translation.
    angle : float
        Rotation in degrees.
    skew_x : float
        Skew along x in degrees.
    sx, sy : float
        Scale factors.

    Examples
    --------
    >>> from vecscript.model.transform import Matrix
    >>> tx, ty, angle, skew_x, sx, sy = Matrix.translate(4.5, 0).decompose()
    >>> tx, Matrix.scale(2, 3).decompose().sy
    (4.5, 3.0)
    """

    tx: float
    ty: float
    angle: float
    skew_x: float
    sx: float
    sy: float

    def __vecscript__(self) -> Any:
        """A unit grid before and after the recomposed transform (``doc.add(parts)``, notebook display)."""
        from ..._internal._previews import decomposition_picture

        return decomposition_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_


class Point(NamedTuple):
    """A 2-D point that is also a vector.

    A named tuple, so it unpacks and compares as ``(x, y)``. Arithmetic is
    element-wise like numpy: ``+`` and ``-`` take another point or pair,
    ``*`` and ``/`` a number or pair; ``abs(p)`` is the length and
    :meth:`normalize` the direction.

    Parameters
    ----------
    x, y : float
        Coordinates.

    Examples
    --------
    >>> from vecscript.model.transform import Point
    >>> x, y = Point(1, 2)
    >>> Point(1, 2) == (1, 2)
    True
    >>> Point(1, 2) + (3, 4), Point(1, 2) * 2, -Point(1, 2)
    (Point(x=4.0, y=6.0), Point(x=2.0, y=4.0), Point(x=-1.0, y=-2.0))
    >>> abs(Point(3, 4))
    5.0

    As a vector it has a :attr:`length` and an :attr:`angle`, and turns with :meth:`rotate`:

    >>> hub = Point(50, 50)
    >>> spoke = hub + Point(20, 0).rotate(90)
    >>> spoke, (spoke - hub).angle.degrees
    (Point(x=50.0, y=70.0), 90.0)
    """

    x: float
    y: float

    def __vecscript__(self) -> Any:
        """A dot at the point with its coordinates (``doc.add(point)``, notebook display)."""
        from ..._internal._previews import point_picture

        return point_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def __add__(self, other: object) -> Point:  # type: ignore[override]
        ox, oy = _pair(other)
        return Point(self.x + ox, self.y + oy)

    __radd__ = __add__

    def __sub__(self, other: object) -> Point:
        ox, oy = _pair(other)
        return Point(self.x - ox, self.y - oy)

    def __rsub__(self, other: object) -> Point:
        ox, oy = _pair(other)
        return Point(ox - self.x, oy - self.y)

    def __mul__(self, other: object) -> Point:  # type: ignore[override]
        ox, oy = _pair(other)
        return Point(self.x * ox, self.y * oy)

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> Point:
        ox, oy = _pair(other)
        return Point(self.x / ox, self.y / oy)

    def __neg__(self) -> Point:
        return Point(-float(self.x), -float(self.y))

    def __abs__(self) -> float:
        return math.hypot(self.x, self.y)

    def normalize(self) -> Point:
        """The vector of length 1 pointing the same way.

        Returns
        -------
        Point
            ``self / abs(self)``.

        Raises
        ------
        ValueError
            If the point is the origin, which points nowhere.

        See Also
        --------
        Element.normal_at : The unit normal of an outline.

        Notes
        -----
        A direction times a distance is an offset, so ``a + (b - a).normalize() * d`` is the point *d* from
        *a* toward *b*.

        Examples
        --------
        >>> from vecscript.model.transform import Point
        >>> Point(3, 4).normalize()
        Point(x=0.6, y=0.8)
        >>> Point(0, 0) + (Point(10, 0) - Point(0, 0)).normalize() * 4
        Point(x=4.0, y=0.0)
        """
        length = abs(self)
        if length == 0:
            raise ValueError("the origin has no direction to normalize")
        return Point(self.x / length, self.y / length)

    @property
    def length(self) -> float:
        """The distance from the origin, as ``abs(point)``; ``abs(b - a)`` is the distance between two points.

        Examples
        --------
        >>> from vecscript.model.transform import Point
        >>> Point(3, 4).length, (Point(1, 1) - (4, 5)).length
        (5.0, 5.0)
        """
        return abs(self)

    @property
    def angle(self) -> Angle:
        """The direction of the vector, as the angle :meth:`rotate` turns by.

        0 points along +x and 90 along +y (down the page, as SVG's y axis points down), so
        ``Point(r, 0).rotate(v.angle)`` points the same way as *v*.

        Raises
        ------
        ValueError
            If the point is the origin, which points nowhere.

        Examples
        --------
        >>> from vecscript.model.transform import Point
        >>> Point(0, 5).angle.degrees, Point(-1, -1).angle.degrees
        (90.0, -135.0)
        >>> start, end = Point(10, 10), Point(40, 40)
        >>> (end - start).angle.degrees
        45.0
        """
        from ..units.angles import Angle

        if self.x == 0 and self.y == 0:
            raise ValueError("the origin has no direction, so no angle")
        return Angle(math.degrees(math.atan2(self.y, self.x)), "deg")

    def rotate(self, degrees: float | Angle | str, *, about: PointLike = (0.0, 0.0)) -> Point:
        """The point turned by *degrees* (clockwise on screen) about another point.

        Parameters
        ----------
        degrees : float, Angle or str
            The turn (numbers are degrees); positive turns from +x towards +y, as an element's
            :meth:`~vecscript.model.elements.Transformable.rotate` does.
        about : (float, float), optional
            The point that stays put. Defaults to the origin, which turns the point as a vector.

        Returns
        -------
        Point
            A new point; points are values and never change.

        Examples
        --------
        >>> from vecscript.model.transform import Point
        >>> Point(10, 0).rotate(90)
        Point(x=0.0, y=10.0)
        >>> Point(60, 50).rotate(180, about=(50, 50))
        Point(x=40.0, y=50.0)
        >>> center = Point(100, 100)
        >>> [center + Point(30, 0).rotate(k * 120) for k in range(3)][1]
        Point(x=85.0, y=125.98076211353316)
        """
        from ..units.angles import Angle

        turn = Angle.from_string(degrees).degrees
        ox, oy = _pair(about)
        quarter, rest = divmod(turn, 90.0)
        if rest == 0:
            cos, sin = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[int(quarter) % 4]
        else:
            radians = math.radians(turn)
            cos, sin = math.cos(radians), math.sin(radians)
        dx, dy = self.x - ox, self.y - oy
        return Point(ox + dx * cos - dy * sin, oy + dx * sin + dy * cos)

    def __array__(self, dtype: DTypeLike | None = None, copy: object = None) -> Any:
        import numpy as np

        return np.array((self.x, self.y), dtype=dtype or float)


def _pair(value: object) -> tuple[float, float]:
    """A number broadcast to ``(v, v)`` or any two-item sequence, as floats."""
    if isinstance(value, (int, float)):
        return float(value), float(value)
    try:
        x, y = value  # type: ignore[misc]
        return float(x), float(y)
    except (TypeError, ValueError):
        raise TypeError(f"expected a number or an (x, y) pair, got {value!r}") from None


@dataclass(frozen=True, slots=True)
class Matrix(MatrixConstructors, MatrixText, Pictured):
    """An affine transform ``[a c e; b d f; 0 0 1]``.

    Matrices compose with ``@`` in SVG order: ``m1 @ m2`` applies ``m2``
    first, matching ``transform="m1 m2"``. Instances are immutable.

    Parameters
    ----------
    a, b, c, d, e, f : float, optional
        The six SVG matrix entries; ``e`` and ``f`` are the translation.
        Default to the identity (1, 0, 0, 1, 0, 0).

    See Also
    --------
    Transform : An ordered list of transform operations.

    Examples
    --------
    >>> from vecscript.model.transform import Matrix
    >>> (Matrix.translate(10, 0) @ Matrix.scale(2)).map(1, 1)
    Point(x=12.0, y=2.0)
    >>> Matrix.scale(3) @ (1, 2)
    Point(x=3.0, y=6.0)
    """

    a: float = 1.0
    b: float = 0.0
    c: float = 0.0
    d: float = 1.0
    e: float = 0.0
    f: float = 0.0

    @overload
    def __matmul__(self, other: Matrix) -> Matrix: ...
    @overload
    def __matmul__(self, other: PointLike) -> Point: ...
    @overload
    def __matmul__(self, other: np.ndarray) -> np.ndarray: ...
    def __matmul__(self, other: Matrix | Point | tuple[float, float] | np.ndarray) -> Matrix | Point | np.ndarray:
        """Compose with a matrix, or map a point or an array of points."""
        if isinstance(other, np.ndarray):
            return self.map(other)
        if isinstance(other, tuple):
            return self.map(*other)
        if not isinstance(other, Matrix):
            return NotImplemented
        return Matrix(
            self.a * other.a + self.c * other.b,
            self.b * other.a + self.d * other.b,
            self.a * other.c + self.c * other.d,
            self.b * other.c + self.d * other.d,
            self.a * other.e + self.c * other.f + self.e,
            self.b * other.e + self.d * other.f + self.f,
        )

    @property
    def determinant(self) -> float:
        """The determinant ``a*d - b*c``; negative when the transform mirrors.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> Matrix.scale(2, 3).determinant
        6.0
        """
        return self.a * self.d - self.b * self.c

    @property
    def is_identity(self) -> bool:
        """Whether the matrix equals the identity within tolerance.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> Matrix().is_identity
        True
        >>> Matrix.translate(1).is_identity
        False
        """
        return self.isclose(IDENTITY)

    def inverse(self) -> Matrix:
        """Return the inverse transform.

        Returns
        -------
        Matrix
            The matrix that undoes this one.

        Raises
        ------
        ValueError
            If the matrix is singular.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> str(Matrix.translate(5, 0).inverse())
        'translate(-5)'
        """
        det = self.determinant
        if abs(det) < EPSILON:
            raise ValueError("matrix is not invertible")
        return Matrix(
            self.d / det,
            -self.b / det,
            -self.c / det,
            self.a / det,
            (self.c * self.f - self.d * self.e) / det,
            (self.b * self.e - self.a * self.f) / det,
        )

    @overload
    def map(self, x: float, y: float) -> Point: ...
    @overload
    def map(self, x: PointLike) -> Point: ...
    @overload
    def map(self, x: PointsLike) -> np.ndarray: ...
    def map(self, x: float | PointLike | PointsLike, y: float | None = None) -> Point | np.ndarray:
        """Map a point, or an array of points, through the matrix.

        Mapping returns new coordinates; ``element.apply(transform)`` is the
        verb that changes an element.

        Parameters
        ----------
        x : float, (float, float), Point or array-like
            The x coordinate with `y`, or a point, or an ``(..., 2)`` array of points.
        y : float, optional
            The y coordinate when `x` is a number. Defaults to None.

        Returns
        -------
        Point or numpy.ndarray
            The mapped point; a float array of the same shape for an array.

        Raises
        ------
        ValueError
            If an array's last axis does not have length 2.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.model.transform import Matrix
        >>> Matrix.translate(1, 2).map(1, 1)
        Point(x=2.0, y=3.0)
        >>> Matrix.translate(1, 2).map((1, 1))
        Point(x=2.0, y=3.0)
        >>> Matrix.translate(1, 2).map(np.array([[0, 0], [1, 1]]))
        array([[1., 2.],
               [2., 3.]])
        """
        px: float
        py: float
        if y is not None:
            px, py = x, y  # type: ignore[assignment]
        elif isinstance(x, tuple) and len(x) == 2:
            px, py = x  # type: ignore[assignment]
        else:
            array = np.asarray(x, dtype=float)
            if array.shape[-1:] != (2,):
                raise ValueError(f"points must have a last axis of length 2, got shape {array.shape}")
            if array.ndim > 1:
                return array @ np.array([[self.a, self.b], [self.c, self.d]]) + np.array([self.e, self.f])
            px, py = float(array[0]), float(array[1])
        return Point(self.a * px + self.c * py + self.e, self.b * px + self.d * py + self.f)

    def __array__(self, dtype: DTypeLike | None = None, copy: object = None) -> np.ndarray:
        """The 3x3 homogeneous matrix."""
        return np.array([[self.a, self.c, self.e], [self.b, self.d, self.f], [0.0, 0.0, 1.0]], dtype=dtype)

    @classmethod
    def from_array(cls, array: object) -> Matrix:
        """Build a matrix from a 3x3 (or 2x3) array.

        Parameters
        ----------
        array : array_like
            Array in ``[[a, c, e], [b, d, f]]`` layout; a third row is ignored.

        Returns
        -------
        Matrix
            The matrix with those entries.

        Raises
        ------
        ValueError
            If the array is not 2x3 or 3x3.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> str(Matrix.from_array([[1, 0, 5], [0, 1, 6]]))
        'translate(5 6)'
        """
        m = np.asarray(array, dtype=float)
        if m.shape not in ((3, 3), (2, 3)):
            raise ValueError(f"expected a 2x3 or 3x3 array, got shape {m.shape}")
        return cls(m[0, 0], m[1, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2])

    def to_tuple(self) -> Matrix6:
        """Return the entries as ``(a, b, c, d, e, f)``.

        Returns
        -------
        tuple of float
            The six matrix entries in SVG ``matrix()`` order.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> Matrix.translate(5, 6).to_tuple()
        (1.0, 0.0, 0.0, 1.0, 5.0, 6.0)
        """
        return (self.a, self.b, self.c, self.d, self.e, self.f)

    def isclose(self, other: Matrix | object, *, tolerance: float = 1e-9) -> bool:
        """Return whether another transform is equal within a tolerance.

        Parameters
        ----------
        other : Matrix or Transform or str
            What to compare with; a `Transform` or transform text is converted to a matrix.
        tolerance : float, optional
            Largest allowed difference between corresponding entries. Defaults to 1e-9.

        Returns
        -------
        bool
            True if every entry is within `tolerance`.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> Matrix.rotate(90).isclose("rotate(90)")
        True
        """
        if not isinstance(other, Matrix):
            from .transform import as_transform

            other = as_transform(other).to_matrix()  # type: ignore[arg-type]
        return all(math.isclose(x, y, abs_tol=tolerance) for x, y in zip(self.to_tuple(), other.to_tuple(), strict=False))

    def decompose(self) -> Decomposition:
        """Decompose into translation, rotation, skew and scale.

        The parts satisfy ``M = translate rotate skewX scale``.

        Returns
        -------
        Decomposition
            Named parts ``(tx, ty, angle, skew_x, sx, sy)``; angles are in degrees.

        Examples
        --------
        >>> from vecscript.model.transform import Matrix
        >>> (Matrix.translate(10, 5) @ Matrix.scale(2)).decompose()
        Decomposition(tx=10.0, ty=5.0, angle=0.0, skew_x=0.0, sx=2.0, sy=2.0)
        """
        angle = math.atan2(self.b, self.a)
        cos, sin = math.cos(angle), math.sin(angle)
        sx = math.hypot(self.a, self.b)
        shear = cos * self.c + sin * self.d
        sy = -sin * self.c + cos * self.d
        skew = math.degrees(math.atan(shear / sy)) if sy else 0.0
        return Decomposition(self.e, self.f, math.degrees(angle), skew, sx, sy)

    def __vecscript__(self) -> Any:
        """A unit grid before and after this transform (``doc.add(matrix)``, notebook display)."""
        return matrix_picture(self)

    def __str__(self) -> str:
        return self.svg_value()


IDENTITY: Final = Matrix()


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
