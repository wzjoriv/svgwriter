"""
3D transform methods for flat elements: rotate_x/y/z/3d, translate_z/3d, scale_z/3d, perspective, backfaces.
"""

from __future__ import annotations

from numbers import Real
from typing import TYPE_CHECKING

from ...._internal._constants import BACKFACE, MATRIX_3D
from ...._internal._space3d import matrix_3d_of
from ...transform.matrix import Matrix, Point
from ...transform.matrix3d import Matrix3D
from ...units.angles import Angle

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....types import Pivot
    from ..core import Element as _Host
else:
    _Host = object

__all__ = ["SpaceMethods"]


def _degrees(value: float | Angle) -> float:
    return float(value) if isinstance(value, Real) else Angle.from_string(value).degrees


class SpaceMethods(_Host):
    """3D transforms of flat elements; mixed into :class:`~svgwriter.model.elements.Transformable`.

    The element stays flat on the page plane (``z = 0``) and is moved in 3D space, then
    projected back onto the page, as CSS 3D transforms do. Without :meth:`perspective` the
    projection is orthographic and the result is an ordinary 2D affine transform, written
    as ``transform`` with nothing lost. With perspective the map is projective, which SVG
    cannot express: shapes, paths and text are written with their points projected (curves
    split until they are within 0.02 user units),
    images are resampled, and groups pass the projection on to their children. The 3D
    transform itself is kept on the element (:attr:`matrix_3d`), so later edits and
    animations start from it.
    """

    __slots__ = ()

    if TYPE_CHECKING:
        @property
        def matrix(self) -> Matrix: ...
        @property
        def anchor(self) -> Point: ...
        def _pivot(self, about: Pivot | None, local: bool) -> Point: ...

    @property
    def matrix_3d(self) -> Matrix3D:
        """The transform as a 4x4 :class:`~svgwriter.Matrix3D`; assign one (or a 2D :class:`Matrix`) to replace it.

        Elements moved only in 2D return their :attr:`matrix` lifted to 3D. Assigning None drops the transform.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 10, 10).rotate_y(60, about=(0, 0))
        >>> card.matrix_3d.map(10, 0)
        Point(x=5.0, y=0.0)
        >>> str(card.matrix)
        'scale(0.5 1)'
        """
        stored = matrix_3d_of(self)
        return stored if stored is not None else Matrix3D.from_matrix(self.matrix)

    @matrix_3d.setter
    def matrix_3d(self, value: Matrix3D | Matrix | None) -> None:
        if value is None or isinstance(value, Matrix):
            self.matrix = value  # type: ignore[misc]
            return
        if not isinstance(value, Matrix3D):
            raise TypeError(f"matrix_3d takes a Matrix3D or a Matrix, not {type(value).__name__}")
        self._store_3d(value)

    @property
    def backface_visible(self) -> bool:
        """Whether the element shows when its back faces the viewer (CSS ``backface-visibility``); default True.

        False hides the element whenever its accumulated 3D transform turns its back to the viewer,
        as for the back of a flipping card.

        Examples
        --------
        >>> import svgwriter as svg
        >>> front = svg.rect(0, 0, 10, 10)
        >>> front.backface_visible = False
        >>> front.backface_visible
        False
        """
        return bool(self.__dict__.get(BACKFACE, True))

    @backface_visible.setter
    def backface_visible(self, value: bool) -> None:
        if value:
            self.__dict__.pop(BACKFACE, None)
        else:
            self.__dict__[BACKFACE] = False

    def _store_3d(self, matrix: Matrix3D) -> None:
        """Keep *matrix* and write its flattened (or, with perspective, linearised) map as the 2D transform."""
        late = self.__dict__.get("_page_late")
        if matrix.is_affine:
            flat = matrix.to_matrix()
        else:
            self.__dict__.pop(MATRIX_3D, None)
            self.attributes.pop(self._transform_attribute, None)  # type: ignore[attr-defined]
            anchor = self.anchor
            flat = matrix.affine_at(anchor.x, anchor.y)
        self.matrix = flat  # type: ignore[misc]
        if late is not None:
            self.__dict__["_page_late"] = late
        self.__dict__[MATRIX_3D] = matrix

    def _compose_3d(self, op: Matrix3D, local: bool, about: Pivot | None, pivot: bool = True) -> Self:
        if pivot:
            p = self._pivot(about, local)
            op = Matrix3D.translate(p.x, p.y) @ op @ Matrix3D.translate(-p.x, -p.y)
        before = self.matrix_3d
        self._store_3d(before @ op if local else op @ before)
        return self

    def rotate_x(self, degrees: float | Angle, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Turn about the horizontal line through the pivot (CSS ``rotateX``) and return ``self``.

        Positive angles tip the top away from the viewer. Without :meth:`perspective` the element
        looks squashed vertically by ``cos(degrees)``.

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        See Also
        --------
        rotate_y, rotate_3d, perspective

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate_x(60).bbox
        BBox(x=0.0, y=2.5, width=10.0, height=5.0)
        """
        return self._compose_3d(Matrix3D.rotate_x(_degrees(degrees)), local, about)

    def rotate_y(self, degrees: float | Angle, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Turn about the vertical line through the pivot (CSS ``rotateY``) and return ``self``.

        Positive angles swing the right side away from the viewer.

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        See Also
        --------
        rotate_x, rotate_3d, perspective

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate_y(60).bbox
        BBox(x=2.5, y=0.0, width=5.0, height=10.0)
        """
        return self._compose_3d(Matrix3D.rotate_y(_degrees(degrees)), local, about)

    def rotate_z(self, degrees: float | Angle, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Turn in the page plane (CSS ``rotateZ``), the same as :meth:`rotate`, and return ``self``.

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate_z(90).matrix == svg.rect(0, 0, 10, 10).rotate(90).matrix
        True
        """
        if matrix_3d_of(self) is None:
            return self.rotate(degrees, about=about, local=local)  # type: ignore[attr-defined, no-any-return]
        return self._compose_3d(Matrix3D.rotate_z(_degrees(degrees)), local, about)

    def rotate_3d(self, x: float, y: float, z: float, degrees: float | Angle, *, about: Pivot | None = None,
                  local: bool = False) -> Self:
        """Turn about the axis ``(x, y, z)`` through the pivot (CSS ``rotate3d``) and return ``self``.

        Parameters
        ----------
        x, y, z : float
            Axis direction (y points down the page, z towards the viewer); its length does not matter.
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        ValueError
            If the axis is ``(0, 0, 0)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate_3d(1, 1, 0, 180).matrix_3d.map(10, 0)
        Point(x=0.0, y=10.0)
        """
        return self._compose_3d(Matrix3D.rotate_3d(x, y, z, _degrees(degrees)), local, about)

    def translate_z(self, dz: float, *, local: bool = False) -> Self:
        """Move towards (positive) or away from the viewer and return ``self``.

        Only visible with :meth:`perspective` (nearer looks larger) or after a later 3D rotation.

        Parameters
        ----------
        dz : float
            Distance in user units.
        local : bool, optional
            Move along the element's own z axis. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).translate_z(50).perspective(100, about=(0, 0)).bbox
        BBox(x=0.0, y=0.0, width=20.0, height=20.0)
        """
        return self._compose_3d(Matrix3D.translate(0.0, 0.0, dz), local, None, pivot=False)

    def translate_3d(self, dx: float, dy: float, dz: float, *, local: bool = False) -> Self:
        """Move by ``(dx, dy, dz)`` (CSS ``translate3d``) and return ``self``.

        Parameters
        ----------
        dx, dy, dz : float
            Offset in user units; z points towards the viewer.
        local : bool, optional
            Move along the element's own axes. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 2, 2).translate_3d(5, 5, 9).bbox
        BBox(x=5.0, y=5.0, width=2.0, height=2.0)
        """
        return self._compose_3d(Matrix3D.translate(dx, dy, dz), local, None, pivot=False)

    def scale_z(self, sz: float, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Scale depth by *sz* (CSS ``scaleZ``) and return ``self``; it shows once the element has depth.

        Parameters
        ----------
        sz : float
            Factor along z.
        about : str or (float, float), optional
            Fixed point, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Scale along the element's own z axis. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate_y(90).scale_z(2).rotate_y(-90).bbox.width
        20.0
        """
        return self._compose_3d(Matrix3D.scale(1.0, 1.0, sz), local, about)

    def scale_3d(self, sx: float, sy: float, sz: float, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Scale by ``(sx, sy, sz)`` (CSS ``scale3d``) and return ``self``.

        Parameters
        ----------
        sx, sy, sz : float
            Factors along each axis.
        about : str or (float, float), optional
            Fixed point, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Scale along the element's own axes. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).scale_3d(2, 1, 5, about=(0, 0)).bbox
        BBox(x=0.0, y=0.0, width=20.0, height=10.0)
        """
        return self._compose_3d(Matrix3D.scale(sx, sy, sz), local, about)

    def perspective(self, distance: float, *, about: Pivot | None = None, local: bool = False) -> Self:
        """View the element in perspective from *distance* units in front of the page and return ``self``.

        The same as CSS ``perspective(distance)`` applied after the transforms so far; *about* is
        the perspective origin (the point the eye looks straight at). Parts turned towards the
        viewer grow, parts turned away shrink. Apply it after the 3D rotations it should show.

        Parameters
        ----------
        distance : float
            Eye distance in user units; must be positive. Smaller is stronger.
        about : str or (float, float), optional
            Perspective origin, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        ValueError
            If *distance* is not positive.

        See Also
        --------
        rotate_x, rotate_y, rotate_3d

        Notes
        -----
        SVG has no projective transform, so on output the element's points are projected:
        shapes, paths and text become a ``<path>`` (curves split until they are within
        0.02 user units user units), images
        are resampled, and groups project their children. Stroke widths are scaled by the
        average stretch at the anchor rather than varying along the outline. The 3D intent stays
        on the element (:attr:`matrix_3d`).

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 100, 100).rotate_y(40).perspective(300)
        >>> box = card.bbox
        >>> round(box.width, 1), round(box.height, 1)
        (77.5, 112.0)
        """
        return self._compose_3d(Matrix3D.perspective(distance), local, about)
