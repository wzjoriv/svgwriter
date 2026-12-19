"""
Named constructors of a matrix: translation, scaling, rotation, flips and skews.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..._internal._typing import Self
    from ...types import PointLike

__all__ = ["MatrixConstructors"]


class MatrixConstructors:
    """Class-level constructors of :class:`~svgwriter.model.transform.Matrix`."""

    __slots__ = ()

    if TYPE_CHECKING:
        def __init__(self, a: float = 1.0, b: float = 0.0, c: float = 0.0, d: float = 1.0, e: float = 0.0,
                     f: float = 0.0) -> None: ...
        def __matmul__(self, other: Self) -> Self: ...

    @classmethod
    def translate(cls, dx: float, dy: float = 0.0) -> Self:
        """Return a translation.

        Parameters
        ----------
        dx : float
            Offset along x. A matrix knows no page, so a length such as ``svg.mm(5)``
            converts as in SVG (96 user units per inch); move elements with
            :meth:`Transformable.translate` for page units.
        dy : float, optional
            Offset along y. Defaults to 0.

        Returns
        -------
        Matrix
            The translation matrix.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> Matrix.translate(3, 4).map(1, 1)
        Point(x=4.0, y=5.0)
        """
        return cls(1.0, 0.0, 0.0, 1.0, float(dx), float(dy))

    @classmethod
    def scale(cls, sx: float, sy: float | None = None) -> Self:
        """Return a scaling about the origin.

        Parameters
        ----------
        sx : float
            Factor along x.
        sy : float, optional
            Factor along y. Defaults to `sx` (uniform scaling).

        Returns
        -------
        Matrix
            The scaling matrix.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> Matrix.scale(2, 3).map(1, 1)
        Point(x=2.0, y=3.0)
        """
        return cls(sx, 0.0, 0.0, sx if sy is None else sy, 0.0, 0.0)

    @classmethod
    def rotate(cls, degrees: float, *, about: PointLike | None = None) -> Self:
        """Return a rotation, optionally about a point.

        Parameters
        ----------
        degrees : float
            Angle in degrees; positive is clockwise in SVG's y-down coordinates.
        about : (float, float) or Point, optional
            Center of rotation. Defaults to the origin.

        Returns
        -------
        Matrix
            The rotation matrix.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> p = Matrix.rotate(90, about=(5, 5)).map(10, 5)
        >>> round(p.x, 6), round(p.y, 6)
        (5.0, 10.0)
        """
        rad = math.radians(degrees)
        cos, sin = math.cos(rad), math.sin(rad)
        rotation = cls(cos, sin, -sin, cos, 0.0, 0.0)
        if about is not None:
            cx, cy = (float(value) for value in about)  # type: ignore[union-attr]
            if cx or cy:
                return cls.translate(cx, cy) @ rotation @ cls.translate(-cx, -cy)
        return rotation

    @classmethod
    def flip_x(cls, x: float = 0.0) -> Self:
        """Return a mirror across a vertical line.

        Parameters
        ----------
        x : float, optional
            The x coordinate of the mirror line. Defaults to 0.

        Returns
        -------
        Matrix
            The reflection matrix.

        See Also
        --------
        flip_y : Mirror across a horizontal line.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> Matrix.flip_x(5).map(1, 1)
        Point(x=9.0, y=1.0)
        """
        return cls(-1.0, 0.0, 0.0, 1.0, 2.0 * x, 0.0)

    @classmethod
    def flip_y(cls, y: float = 0.0) -> Self:
        """Return a mirror across a horizontal line.

        Parameters
        ----------
        y : float, optional
            The y coordinate of the mirror line. Defaults to 0.

        Returns
        -------
        Matrix
            The reflection matrix.

        See Also
        --------
        flip_x : Mirror across a vertical line.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> Matrix.flip_y(5).map(1, 1)
        Point(x=1.0, y=9.0)
        """
        return cls(1.0, 0.0, 0.0, -1.0, 0.0, 2.0 * y)

    @classmethod
    def skew_x(cls, degrees: float) -> Self:
        """Return a horizontal skew.

        Parameters
        ----------
        degrees : float
            Skew angle in degrees along the x axis.

        Returns
        -------
        Matrix
            The skew matrix.

        See Also
        --------
        skew_y : Vertical skew.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> str(Matrix.skew_x(30))
        'skewX(30)'
        """
        return cls(1.0, 0.0, math.tan(math.radians(degrees)), 1.0, 0.0, 0.0)

    @classmethod
    def skew_y(cls, degrees: float) -> Self:
        """Return a vertical skew.

        Parameters
        ----------
        degrees : float
            Skew angle in degrees along the y axis.

        Returns
        -------
        Matrix
            The skew matrix.

        See Also
        --------
        skew_x : Horizontal skew.

        Examples
        --------
        >>> from svgwriter.model.transform import Matrix
        >>> Matrix.skew_y(45).isclose(Matrix(1, 1, 0, 1, 0, 0))
        True
        """
        return cls(1.0, math.tan(math.radians(degrees)), 0.0, 1.0, 0.0, 0.0)
