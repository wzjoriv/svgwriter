"""
``Transformable``: the ``t`` transform, the anchor and the move/rotate/scale/skew methods.
"""

from __future__ import annotations

from numbers import Real
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar

from ...._internal._boxes import cached_box, cached_shape_box, measured_box, shape_bounded
from ...._internal._constants import MATRIX_3D
from ...._internal._generation import moved
from ...._internal._lazy import lazy_numpy
from ...pathdata.data import BBox
from ...transform.matrix import IDENTITY, Matrix, Point
from ...transform.transform import as_transform
from ..core import Element
from ._moves import TransformMethods, _as_matrix
from ._placement import Placement

if TYPE_CHECKING:
    import numpy as np

    from ....types import Child, Pivot, TransformLike
else:
    np = lazy_numpy(globals())

__all__ = ["Transformable", "children_bbox", "offset"]

E = TypeVar("E", bound="Transformable")


def offset(value: object) -> tuple[float, float] | None:
    """*value* as an ``(x, y)`` pair: a number broadcasts, a 2-sequence of numbers is taken as is.

    Parameters
    ----------
    value : object
        A number, a pair of numbers or a one-dimensional numpy array of either.

    Returns
    -------
    tuple of float or None
        The pair, or None if *value* is not a number or a pair of numbers.

    Examples
    --------
    >>> from svgwriter.model.elements._behavior._transformable import offset
    >>> offset(3), offset((1, 2)), offset("x")
    ((3.0, 3.0), (1.0, 2.0), None)
    """
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in "iuf" or value.shape not in ((), (2,)):
            return None
        value = value.item() if value.shape == () else tuple(value.tolist())
    if isinstance(value, Real) and not isinstance(value, bool):
        return (float(value), float(value))
    if isinstance(value, (tuple, list, Point)) and len(value) == 2 and all(isinstance(v, Real) for v in value):
        return (float(value[0]), float(value[1]))
    return None


def children_bbox(element: Element) -> BBox | None:
    """Union of the children's :attr:`Transformable.bbox` (a nested ``<svg>`` counts its viewport).

    Parameters
    ----------
    element : Element
        The parent whose children are measured.

    Returns
    -------
    BBox or None
        The combined box in the parent's coordinates, or None if no child has bounds.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements._behavior._transformable import children_bbox
    >>> children_bbox(svg.group(svg.rect(0, 0, 2, 2), svg.rect(5, 5, 1, 1)))
    BBox(x=0.0, y=0.0, width=6.0, height=6.0)
    """
    from ._viewport import positioned_bbox

    result: BBox | None = None
    for child in element.children if element._arranges_children else element:  # a layout group's own iteration skips its background
        if isinstance(child, str):
            continue
        if isinstance(child, Transformable):
            box = measured_box(child.bbox)
        elif child.tag == "svg":
            box = positioned_bbox(child)
        else:
            box = None
        if box is not None:
            result = box if result is None else result.union(box)
    return result


class Transformable(Placement, TransformMethods, Element):
    """An element placed by a transform.

    The element's own geometry attributes (``cx``, ``x``, ``d``, ...) are
    local coordinates and stay as written; every move goes through
    :attr:`t`. Rotation, scaling and skewing pivot on :attr:`anchor`.

    Parameters
    ----------
    t : Transform, Matrix or str, optional
        Initial transform (``transform=`` is accepted as an alias). Defaults to None.
    anchor : (float, float), optional
        Pivot in local coordinates. Defaults to the bounding-box center.

    See Also
    --------
    svgwriter.model.elements._behavior.Convertible : Conversions and clipping on top of this class.

    Notes
    -----
    ``t`` is one affine matrix. Every method multiplies into it (before it
    in the parent frame, after it with ``local=True``) instead of
    appending to a list; output is the shortest equivalent ``transform``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> c = svg.circle(50, 50, 10).translate(10, 0).rotate(90)
    >>> str(c.matrix)
    'rotate(90 55 55)'
    >>> c.position
    Point(x=60.0, y=50.0)
    """

    _transform_attribute: ClassVar[str] = "transform"
    __array_ufunc__ = None
    _anchor: tuple[float, float] | str | None = None

    def __init__(
        self,
        *args: Child,
        transform: TransformLike | None = None,
        anchor: Pivot | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        if transform is not None:
            self.matrix = transform
        if anchor is not None:
            self.anchor = anchor

    @property
    def matrix(self) -> Matrix:
        """The transform as an affine :class:`~svgwriter.Matrix`; assign to replace it.

        Written to SVG as the shortest equivalent ``transform`` text.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 1, 1).translate(2, 3).matrix.map(0, 0)
        Point(x=2.0, y=3.0)
        """
        raw = self.attributes.get(self._transform_attribute)
        if raw is None:
            return IDENTITY
        return raw if isinstance(raw, Matrix) else as_transform(raw).to_matrix()

    @matrix.setter
    def matrix(self, value: TransformLike | None) -> None:
        matrix = None if value is None else _as_matrix(value)
        self.__dict__.pop("_page_late", None)
        self.__dict__.pop(MATRIX_3D, None)
        moved(self.attributes, self._transform_attribute, None if matrix is None or matrix.is_identity else matrix)

    @property
    def transform(self) -> Matrix:
        """Same as :attr:`t`, under the SVG attribute's name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 1, 1).translate(2, 3)
        >>> r.transform == r.matrix
        True
        """
        return self.matrix

    @transform.setter
    def transform(self, value: TransformLike | None) -> None:
        self.matrix = value

    @property
    def local_bbox(self) -> BBox:
        """Bounding box in local coordinates (before :attr:`t`).

        Kept until anything changes, so repeated reads cost nothing.

        Returns
        -------
        BBox
            The box; :attr:`BBox.empty` at the local origin when the element has no extent.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(1, 2, 3, 4).local_bbox
        BBox(x=1.0, y=2.0, width=3.0, height=4.0)
        >>> svg.group().local_bbox.empty
        True
        """
        box = (cached_shape_box(self, "local", self._local_bbox) if shape_bounded(self)
               else cached_box(self, "local", self._local_bbox))
        return box if box is not None else BBox.empty_at()

    def _local_bbox(self) -> BBox | None:
        """Compute :attr:`local_bbox`; subclasses with an extent override this, returning None for no extent."""
        return None
