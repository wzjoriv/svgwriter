"""
4x4 matrices for 3D transforms of flat elements (CSS ``matrix3d`` semantics).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast, overload

from ..._internal._drawable import Drawable, matrix_picture
from ..._internal._lazy import lazy_numpy
from ._constants import EPSILON
from .matrix import Matrix, Point

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import DTypeLike

    from ...types import PointsLike
else:
    np = lazy_numpy(globals())

__all__ = ["Matrix3D"]

_IDENTITY16 = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class Matrix3D:
    """A 4x4 transform of 3D space that acts on column vectors ``(x, y, z, 1)``.

    The same matrix as CSS ``matrix3d``: x to the right, y down the page (as in SVG), z towards
    the viewer, so the frame is right-handed in the page's own (y-down) orientation. A flat element sits
    on the plane ``z = 0``; after the transform each point is projected back onto the page by
    dividing by ``w`` and dropping ``z``. Without :meth:`perspective` that projection is
    orthographic and the whole map is an ordinary affine :class:`Matrix` (:meth:`to_matrix`); with it
    the map is projective (:attr:`homography`). Matrices compose with ``@`` like :class:`Matrix`:
    ``m1 @ m2`` applies ``m2`` first. Instances are immutable.

    Parameters
    ----------
    values : sequence of 16 float, optional
        The entries row by row. Defaults to the identity.

    See Also
    --------
    Matrix : The 2D affine matrix that elements use when they have no 3D transform.

    Notes
    -----
    ``perspective(d)`` puts the eye ``d`` user units in front of the plane (``m[3][2] = -1/d``),
    as in CSS: points moved towards the viewer (positive z) grow, points moved away shrink.

    Examples
    --------
    >>> from svgwriter.model.transform import Matrix3D
    >>> Matrix3D.rotate_y(60).map(10, 0)
    Point(x=5.0, y=0.0)
    >>> (Matrix3D.perspective(100) @ Matrix3D.translate(0, 0, 50)).map(10, 10)
    Point(x=20.0, y=20.0)
    """

    values: tuple[float, ...] = _IDENTITY16

    def __post_init__(self) -> None:
        values = tuple(float(v) for v in self.values)
        if len(values) != 16:
            raise ValueError(f"a Matrix3D has 16 entries, got {len(values)}")
        object.__setattr__(self, "values", values)

    # constructors -------------------------------------------------------------------------------

    @classmethod
    def from_array(cls, array: object) -> Matrix3D:
        """A matrix from a ``(4, 4)`` array (rows first).

        Parameters
        ----------
        array : array_like
            Sixteen numbers shaped ``(4, 4)``.

        Returns
        -------
        Matrix3D
            The matrix.

        Raises
        ------
        ValueError
            If the array is not ``(4, 4)``.

        Examples
        --------
        >>> import numpy as np
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.from_array(np.eye(4)).is_identity
        True
        """
        grid = np.asarray(array, dtype=float)
        if grid.shape != (4, 4):
            raise ValueError(f"a Matrix3D needs a (4, 4) array, got {grid.shape}")
        return cls(tuple(grid.ravel().tolist()))

    @classmethod
    def from_matrix(cls, matrix: Matrix) -> Matrix3D:
        """The 2D affine *matrix* as a 3D transform that leaves z alone.

        Parameters
        ----------
        matrix : Matrix
            The 2D transform.

        Returns
        -------
        Matrix3D
            The same map on the plane, with ``z`` kept.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix, Matrix3D
        >>> Matrix3D.from_matrix(Matrix.translate(3, 4)).to_matrix() == Matrix.translate(3, 4)
        True
        """
        m = matrix
        return cls((m.a, m.c, 0.0, m.e, m.b, m.d, 0.0, m.f, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0))

    @classmethod
    def translate(cls, x: float, y: float = 0.0, z: float = 0.0) -> Matrix3D:
        """A move by ``(x, y, z)``.

        Parameters
        ----------
        x, y, z : float
            Offset; *y* and *z* default to 0.

        Returns
        -------
        Matrix3D
            The translation.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.translate(1, 2, 3).map(0, 0)
        Point(x=1.0, y=2.0)
        """
        return cls((1.0, 0.0, 0.0, x, 0.0, 1.0, 0.0, y, 0.0, 0.0, 1.0, z, 0.0, 0.0, 0.0, 1.0))

    @classmethod
    def scale(cls, sx: float, sy: float | None = None, sz: float = 1.0) -> Matrix3D:
        """A scale by *sx*, *sy* (default *sx*) and *sz*.

        Parameters
        ----------
        sx, sy, sz : float
            Factors along each axis; *sy* defaults to *sx*, *sz* to 1.

        Returns
        -------
        Matrix3D
            The scale.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.scale(2).map(1, 1)
        Point(x=2.0, y=2.0)
        """
        sy = sx if sy is None else sy
        return cls((sx, 0.0, 0.0, 0.0, 0.0, sy, 0.0, 0.0, 0.0, 0.0, sz, 0.0, 0.0, 0.0, 0.0, 1.0))

    @classmethod
    def rotate_3d(cls, x: float, y: float, z: float, degrees: float) -> Matrix3D:
        """A turn by *degrees* about the axis ``(x, y, z)`` through the origin (CSS ``rotate3d``).

        Parameters
        ----------
        x, y, z : float
            Axis direction; its length does not matter.
        degrees : float
            Angle; positive turns clockwise when looking along the axis from the origin.

        Returns
        -------
        Matrix3D
            The rotation.

        Raises
        ------
        ValueError
            If the axis is ``(0, 0, 0)``.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_3d(0, 0, 1, 90).map(1, 0)
        Point(x=0.0, y=1.0)
        """
        length = math.sqrt(x * x + y * y + z * z)
        if length < EPSILON:
            raise ValueError("rotate_3d needs a non-zero axis")
        x, y, z = x / length, y / length, z / length
        angle = math.radians(degrees)
        c, s = _cos(angle), _sin(angle)
        t = 1.0 - c
        return cls((
            t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0,
            t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0,
            t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0,
            0.0, 0.0, 0.0, 1.0,
        ))

    @classmethod
    def rotate_x(cls, degrees: float) -> Matrix3D:
        """A turn about the x axis (CSS ``rotateX``): positive tips the top away from the viewer.

        Parameters
        ----------
        degrees : float
            Angle.

        Returns
        -------
        Matrix3D
            The rotation.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_x(60).map(0, 10)
        Point(x=0.0, y=5.0)
        """
        return cls.rotate_3d(1.0, 0.0, 0.0, degrees)

    @classmethod
    def rotate_y(cls, degrees: float) -> Matrix3D:
        """A turn about the y axis (CSS ``rotateY``): positive swings the right side away from the viewer.

        Parameters
        ----------
        degrees : float
            Angle.

        Returns
        -------
        Matrix3D
            The rotation.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_y(60).map(10, 0)
        Point(x=5.0, y=0.0)
        """
        return cls.rotate_3d(0.0, 1.0, 0.0, degrees)

    @classmethod
    def rotate_z(cls, degrees: float) -> Matrix3D:
        """A turn in the page plane (about z, CSS ``rotateZ``), the same as :meth:`Matrix.rotate`.

        Parameters
        ----------
        degrees : float
            Angle; positive turns from +x towards +y.

        Returns
        -------
        Matrix3D
            The rotation.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_z(90).map(1, 0)
        Point(x=0.0, y=1.0)
        """
        return cls.rotate_3d(0.0, 0.0, 1.0, degrees)

    @classmethod
    def perspective(cls, distance: float) -> Matrix3D:
        """A perspective projection with the eye *distance* units in front of the page (CSS ``perspective``).

        Parameters
        ----------
        distance : float
            Eye distance in user units; must be positive.

        Returns
        -------
        Matrix3D
            The projection.

        Raises
        ------
        ValueError
            If *distance* is not positive.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.perspective(500).is_affine
        True
        >>> (Matrix3D.perspective(500) @ Matrix3D.rotate_y(30)).is_affine
        False
        """
        if not distance > 0:
            raise ValueError(f"perspective distance must be positive, got {distance}")
        return cls((1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, -1.0 / distance, 1.0))

    # algebra --------------------------------------------------------------------------------------

    def __array__(self, dtype: DTypeLike | None = None, copy: object = None) -> np.ndarray:
        return np.array(self.values, dtype=dtype or float).reshape(4, 4)

    def __matmul__(self, other: Matrix3D | Matrix) -> Matrix3D:
        if isinstance(other, Matrix):
            other = Matrix3D.from_matrix(other)
        if not isinstance(other, Matrix3D):
            return NotImplemented
        return Matrix3D.from_array(np.asarray(self) @ np.asarray(other))

    def __rmatmul__(self, other: Matrix) -> Matrix3D:
        if not isinstance(other, Matrix):
            return NotImplemented
        return Matrix3D.from_matrix(other) @ self

    def __svgwriter__(self) -> Any:
        """A unit grid before and after this transform (``doc.add(matrix)``, notebook display)."""
        return matrix_picture(self)

    _repr_svg_ = Drawable._repr_svg_

    def __str__(self) -> str:
        """CSS ``matrix3d(...)`` text (entries column by column, as CSS lists them)."""
        columns = np.asarray(self).T.ravel()
        return "matrix3d(" + ",".join(f"{v:.10g}" for v in columns) + ")"

    def inverse(self) -> Matrix3D:
        """The inverse transform.

        Returns
        -------
        Matrix3D
            The inverse.

        Raises
        ------
        ValueError
            If the matrix is singular.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> m = Matrix3D.rotate_x(30) @ Matrix3D.translate(1, 2, 3)
        >>> (m @ m.inverse()).is_identity
        True
        """
        grid = np.asarray(self)
        if abs(np.linalg.det(grid)) < EPSILON:
            raise ValueError("this Matrix3D has no inverse")
        return Matrix3D.from_array(np.linalg.inv(grid))

    @property
    def is_identity(self) -> bool:
        """Whether the matrix is the identity (within rounding).

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D().is_identity
        True
        """
        return all(abs(a - b) < 1e-9 for a, b in zip(self.values, _IDENTITY16, strict=True))

    @property
    def homography(self) -> np.ndarray:
        """The ``(3, 3)`` projective map this matrix makes of the page plane (rows of ``x, y, w``).

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.translate(5, 0, 9).homography.tolist()
        [[1.0, 0.0, 5.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
        """
        return np.asarray(self)[np.ix_((0, 1, 3), (0, 1, 3))]

    @property
    def is_affine(self) -> bool:
        """Whether the flattened map is affine (no perspective reaches the page), so :meth:`to_matrix` is exact.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_x(40).is_affine
        True
        """
        v = self.values
        return abs(v[12]) < EPSILON and abs(v[13]) < EPSILON and abs(v[15]) > EPSILON

    def to_matrix(self) -> Matrix:
        """The flattened map as a 2D :class:`Matrix` (orthographic projection, so exact).

        Returns
        -------
        Matrix
            The affine map of the page plane.

        Raises
        ------
        ValueError
            If the matrix has perspective (see :attr:`is_affine` and :meth:`affine_at`).

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_y(60).to_matrix().a
        0.5
        """
        if not self.is_affine:
            raise ValueError("a perspective Matrix3D has no exact 2D matrix; use affine_at(x, y)")
        h = self.homography / self.values[15]
        return Matrix(*(float(v) for v in (h[0, 0], h[1, 0], h[0, 1], h[1, 1], h[0, 2], h[1, 2])))

    def affine_at(self, x: float, y: float) -> Matrix:
        """The affine map that matches the flattened map closest to ``(x, y)`` (exact there, to first order).

        Parameters
        ----------
        x, y : float
            The point, before the transform.

        Returns
        -------
        Matrix
            The local linearization.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_y(60).affine_at(3, 4) == Matrix3D.rotate_y(60).to_matrix()
        True
        """
        h = self.homography
        w = h[2, 0] * x + h[2, 1] * y + h[2, 2]
        if abs(w) < EPSILON:
            raise ValueError(f"the point ({x}, {y}) projects to infinity")
        px = (h[0, 0] * x + h[0, 1] * y + h[0, 2]) / w
        py = (h[1, 0] * x + h[1, 1] * y + h[1, 2]) / w
        a = (h[0, 0] - px * h[2, 0]) / w
        c = (h[0, 1] - px * h[2, 1]) / w
        b = (h[1, 0] - py * h[2, 0]) / w
        d = (h[1, 1] - py * h[2, 1]) / w
        return Matrix(*(float(v) for v in (a, b, c, d, px - a * x - c * y, py - b * x - d * y)))

    @overload
    def map(self, x: float, y: float) -> Point: ...
    @overload
    def map(self, x: PointsLike) -> np.ndarray: ...
    def map(self, x: float | PointsLike, y: float | None = None) -> Point | np.ndarray:
        """Where page point(s) land after the transform and projection.

        Parameters
        ----------
        x : float or array_like
            The x coordinate, or an ``(N, 2)`` array of points.
        y : float, optional
            The y coordinate when *x* is a number.

        Returns
        -------
        Point or numpy.ndarray
            The projected point, or an ``(N, 2)`` array.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix3D
        >>> Matrix3D.rotate_x(60).map([[0, 10], [10, 0]]).tolist()
        [[0.0, 5.0], [10.0, 0.0]]
        """
        if y is not None:
            px, py = project(self.homography, np.array([[float(cast("float", x)), float(y)]]))[0]
            return Point(_clean(float(px)), _clean(float(py)))
        return project(self.homography, np.asarray(x, dtype=float).reshape(-1, 2))


def project(h: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Points ``(N, 2)`` through the homography *h*; points at or behind the eye are held just in front of it.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.transform.matrix3d import project
    >>> project(np.eye(3), np.array([[1.0, 2.0]])).tolist()
    [[1.0, 2.0]]
    """
    from ..._internal._constants import EYE_MARGIN

    ones = np.ones((len(points), 1))
    out = np.hstack([points, ones]) @ h.T
    w = np.maximum(out[:, 2], EYE_MARGIN) if h[2, 0] or h[2, 1] else out[:, 2]
    return out[:, :2] / w[:, None]


def _cos(angle: float) -> float:
    return round(math.cos(angle), 15) + 0.0


def _sin(angle: float) -> float:
    return round(math.sin(angle), 15) + 0.0


def _clean(value: float) -> float:
    rounded = round(value, 12)
    return 0.0 if rounded == 0 else rounded
