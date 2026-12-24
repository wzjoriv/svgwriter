"""
Transform methods for transformable elements: translate, rotate, scale, skew, flips and operators.
"""

from __future__ import annotations

import math
from numbers import Real
from typing import TYPE_CHECKING, Any, Literal

from ...._internal._boxes import measured_box
from ...._internal._constants import MATRIX_3D
from ...._internal._page import split_length
from ...transform.matrix import Matrix, Point
from ...transform.matrix3d import Matrix3D
from ...transform.ops import TransformOp
from ...transform.transform import Transform, as_transform
from ...units.angles import Angle
from ...units.lengths import Length
from ._space import SpaceMethods

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....document import Document
    from ....types import Geometry, LengthLike, PaddingLike, Pivot, TransformLike
    from ...attributes.viewbox import ViewBox
    from ...pathdata.data import BBox
    from ...pathdata.frame import PathFrame
    from ..core import Element

__all__ = ["TransformMethods", "fitted_box"]

FitMode = Literal["contain", "cover", "fill"]


def fitted_box(box: Any, current: Any, mode: str, at: str, padding: PaddingLike = 0.0) -> Any:
    """Where a thing with box *current* lands when fitted into *box* (see ``Transformable.fit``).

    *box* is a :class:`BBox` or :class:`ViewBox`, a document (its page), an element (its ``bbox``) or
    ``(width, height)`` at *current*'s corner; *padding* is kept clear inside it.
    """
    from ..._box_points import BoxPoints
    from ...pathdata.data import BBox
    from ._placement import _area, _is_document

    if current is None or current.width <= 0 or current.height <= 0:
        raise TypeError("fit() needs an element with a size")
    if isinstance(box, (tuple, list)) and len(box) == 2:
        target = BBox(current.x, current.y, float(box[0]), float(box[1]))
    elif isinstance(box, BoxPoints):
        target = box
    elif _is_document(box):
        target = _area(box)
    elif (bbox := measured_box(getattr(box, "bbox", None))) is not None:
        target = bbox
    else:
        raise TypeError(f"fit() takes a BBox, a ViewBox, a document, an element or (width, height), not "
                        f"{type(box).__name__}")
    target = target.inset(padding)
    sx, sy = target.width / current.width, target.height / current.height
    if mode in ("contain", "cover"):
        sx = sy = min(sx, sy) if mode == "contain" else max(sx, sy)
    elif mode != "fill":
        raise ValueError(f"mode must be 'contain', 'cover' or 'fill', got {mode!r}")
    width, height = current.width * sx, current.height * sy
    goal, here = target.point(at), BBox(0.0, 0.0, width, height).point(at)
    return BBox(goal.x - here.x, goal.y - here.y, width, height)


_TRANSFORMS = (Transform, TransformOp, Matrix, Matrix3D)


def _as_matrix(value: TransformLike) -> Matrix:
    return value if isinstance(value, Matrix) else as_transform(value).to_matrix()


def _length_pair(value: object) -> bool:
    """Whether *value* is an ``(x, y)`` pair holding a :class:`Length` (numbers allowed for the other)."""
    return (isinstance(value, (tuple, list)) and len(value) == 2 and any(isinstance(v, Length) for v in value)
            and all(isinstance(v, (Length, Real)) for v in value))


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class TransformMethods(SpaceMethods, _Host):
    """Translate, rotate, scale, skew, the 3D transforms and operators; mixed into :class:`~svgwriter.model.elements.Transformable`."""

    __slots__ = ()

    if TYPE_CHECKING:
        @property
        def matrix(self) -> Matrix: ...
        @matrix.setter
        def matrix(self, value: TransformLike | None) -> None: ...
        @property
        def anchor(self) -> Point: ...
        @property
        def position(self) -> Point: ...
        def _local_point(self, name: str) -> Point: ...

    def _pivot(self, about: Pivot | None, local: bool) -> Point:
        return self._pivot_split(about, local)[0]

    def _pivot_split(self, about: Pivot | None, local: bool) -> tuple[Point, tuple[float, float]]:
        """The pivot, and the CSS-pixel part of it still waiting for a page (see ``split_length``)."""
        if isinstance(about, str):
            point = self._local_point(about)
            return (point, (0.0, 0.0)) if local else (self.matrix.map(*point), self._page_shift())
        if about is not None:
            (x, late_x), (y, late_y) = split_length(about[0], self), split_length(about[1], self)
            return Point(x, y), (late_x, late_y)
        return (self.anchor, (0.0, 0.0)) if local else (self.position, self._page_shift())

    def _page_shift(self) -> tuple[float, float]:
        """The CSS-pixel part of the translation still waiting for a page (see ``split_length``)."""
        return self.__dict__.get("_page_late", (0.0, 0.0))  # type: ignore[no-any-return]

    def _compose(self, op: Matrix, local: bool, about: Pivot | None = None, pivot: bool = True,
                 late: tuple[float, float] = (0.0, 0.0)) -> Self:
        """Compose *op*; *late* is the CSS-pixel part of its translation, rescaled on joining a page."""
        lx, ly = late
        if pivot:
            p, (px, py) = self._pivot_split(about, local)
            lx, ly = lx + px - (op.a * px + op.c * py), ly + py - (op.b * px + op.d * py)
            op = Matrix.translate(p.x, p.y) @ op @ Matrix.translate(-p.x, -p.y)
        before = self.matrix
        sx, sy = self._page_shift()
        space = self.__dict__.get(MATRIX_3D)
        self.matrix = before @ op if local else op @ before
        if space is not None:
            self._store_3d(space @ op if local else Matrix3D.from_matrix(op) @ space)
        if local:
            lx, ly = before.a * lx + before.c * ly, before.b * lx + before.d * ly
        else:
            sx, sy = op.a * sx + op.c * sy, op.b * sx + op.d * sy
        sx, sy = sx + lx, sy + ly
        if sx or sy:
            self.__dict__["_page_late"] = (sx, sy)
        return self

    def _shift_split(self, x: tuple[float, float], y: tuple[float, float]) -> Self:
        """Translate by split lengths ``(now, deferred)`` (see ``split_length``)."""
        return self._compose(Matrix.translate(x[0], y[0]), False, pivot=False, late=(x[1], y[1]))

    def translate(self, dx: LengthLike, dy: LengthLike = 0.0, *, local: bool = False) -> Self:
        """Move by ``(dx, dy)`` and return ``self``.

        The offset is added to the transform, in the parent frame unless *local*.

        Parameters
        ----------
        dx, dy : float or Length
            Offset in user units, or lengths such as ``svg.mm(5)``: on a page sized in
            physical units they count in that page's unit (5 mm moves 5 mm), as everywhere
            else in Python. *dy* defaults to 0.
        local : bool, optional
            Measure along the element's own (rotated, scaled) axes instead
            of the parent's. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        See Also
        --------
        place : Move the anchor to an absolute position.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 2, 2).rotate(90).translate(10, 0).position
        Point(x=11.0, y=1.0)
        """
        (x, late_x), (y, late_y) = split_length(dx, self), split_length(dy, self)
        return self._compose(Matrix.translate(x, y), local, pivot=False, late=(late_x, late_y))

    def rotate(self, degrees: float | Angle, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Rotate by *degrees* (clockwise on screen) and return ``self``.

        The element turns about its :attr:`anchor` unless *about* says otherwise: SVG's
        ``rotate(a cx cy)`` is ``rotate(a, about=(cx, cy))``, and ``rotate(a)`` in SVG, which turns
        about the origin, is ``rotate(a, about=(0, 0))``.

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees); positive turns from +x towards +y.
        about : str or (float, float), optional
            Pivot (coordinates may be lengths, as for :meth:`translate`): a point name (see :attr:`anchor`), read on the element's
            own box, or a point in parent coordinates (local ones with
            *local*). Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        TypeError
            If *degrees* is a length or another non-angle quantity.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).rotate(90).bbox
        BBox(x=0.0, y=0.0, width=10.0, height=10.0)
        >>> svg.rect(0, 0, 10, 10).rotate(90, about="top_left").bbox
        BBox(x=-10.0, y=0.0, width=10.0, height=10.0)
        >>> svg.rect(0, 0, 10, 10).rotate(90, about=(20, 0)).bbox
        BBox(x=10.0, y=-20.0, width=10.0, height=10.0)
        """
        angle = float(degrees) if isinstance(degrees, Real) else Angle.from_string(degrees).degrees
        return self._compose(Matrix.rotate(angle), local, about)

    def scale(
        self, sx: float, sy: float | None = None, *, about: Pivot | None = None, local: bool = False
    ) -> Self:
        """Scale by *sx* and *sy* (default *sx*) about the anchor and return ``self``.

        Parameters
        ----------
        sx, sy : float
            Factors along x and y; negative values mirror. *sy* defaults to *sx*.
        about : str or (float, float), optional
            Fixed point, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Scale along the element's own axes instead of the parent's. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(50, 50, 10).scale(2).bbox
        BBox(x=30.0, y=30.0, width=40.0, height=40.0)
        """
        return self._compose(Matrix.scale(sx, sy), local, about)

    def skew(
        self, x_degrees: float = 0.0, y_degrees: float = 0.0, *, about: Pivot | None = None,
        local: bool = False,
    ) -> Self:
        """Skew along x then y by angles in degrees about the anchor and return ``self``.

        Parameters
        ----------
        x_degrees, y_degrees : float, optional
            Skew angles along x and y. Defaults to 0.
        about : str or (float, float), optional
            Fixed point, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).skew(45).bbox
        BBox(x=-5.0, y=0.0, width=20.0, height=10.0)
        """
        return self._compose(Matrix.skew_y(y_degrees) @ Matrix.skew_x(x_degrees), local, about)

    def flip_x(self, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Mirror left-right (across the vertical line through the anchor) and return ``self``.

        Parameters
        ----------
        about : str or (float, float), optional
            Point on the mirror line, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        See Also
        --------
        flip_y : Mirror top-bottom.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).flip_x(about=(0, 0)).bbox
        BBox(x=-10.0, y=0.0, width=10.0, height=10.0)
        """
        return self.scale(-1, 1, about=about, local=local)

    def flip_y(self, *, about: Pivot | None = None, local: bool = False) -> Self:
        """Mirror top-bottom (across the horizontal line through the anchor) and return ``self``.

        Parameters
        ----------
        about : str or (float, float), optional
            Point on the mirror line, as for :meth:`rotate`. Defaults to the :attr:`anchor`.
        local : bool, optional
            Compose in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        See Also
        --------
        flip_x : Mirror left-right.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).flip_y(about=(0, 0)).bbox
        BBox(x=0.0, y=-10.0, width=10.0, height=10.0)
        """
        return self.scale(1, -1, about=about, local=local)

    def apply(self, transform: TransformLike, *, local: bool = False) -> Self:
        """Compose an arbitrary transform (no pivot), in the parent frame unless *local*.

        Parameters
        ----------
        transform : Transform, Matrix, Matrix3D or str
            The transform to compose; a :class:`~svgwriter.Matrix3D` composes in 3D (CSS ``matrix3d``).
        local : bool, optional
            Apply in the element's own frame. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 1, 1).apply("translate(4 5)").position
        Point(x=4.5, y=5.5)
        """
        if isinstance(transform, Matrix3D):
            return self._compose_3d(transform, local, None, pivot=False)
        return self._compose(_as_matrix(transform), local, pivot=False)

    def fit(self, box: BBox | ViewBox | Element | Document | tuple[float, float], *, mode: FitMode = "contain",
            at: str = "center", padding: PaddingLike = 0.0) -> Self:
        """Scale the element into *box* (keeping its aspect by default) and place it there.

        Parameters
        ----------
        box : BBox, ViewBox, Element, Document or (width, height)
            The box to fill, in parent coordinates: a box, an element's :attr:`bbox` or a document's page
            (its :attr:`~svgwriter.Document.view_box`). A ``(width, height)`` pair scales in place, keeping
            the top-left corner.
        mode : {"contain", "cover", "fill"}, optional
            ``"contain"`` fits the whole element inside (aspect kept), ``"cover"`` fills the box
            and may overflow it (aspect kept; clip it with :meth:`clip` if needed), ``"fill"``
            stretches each axis to the box. Defaults to ``"contain"``.
        at : str, optional
            The point of *box* the element lines up with when the aspects differ (``"center"``,
            ``"top_left"``, ``"bottom"``, ...; see :meth:`BBox.point`). Defaults to ``"center"``.
        padding : float, str, Length or sequence of them, optional
            Space kept clear inside *box*, as :meth:`BBox.inset` takes it: one distance, ``(vertical,
            horizontal)`` or ``(top, right, bottom, left)``. Defaults to 0.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        TypeError
            If the element has no size to scale.
        ValueError
            If `mode` is not a known choice, or `padding` has other than one, two or four distances.

        See Also
        --------
        place : Move without scaling.
        scale : Scale by a factor.

        Notes
        -----
        The geometry box (:attr:`bbox`) is fitted; strokes and effects may paint a little outside.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 40, 20).fit(svg.BBox(0, 0, 100, 100)).bbox
        BBox(x=0.0, y=25.0, width=100.0, height=50.0)
        >>> svg.rect(0, 0, 40, 20).fit((10, 10), mode="cover").bbox
        BBox(x=-5.0, y=0.0, width=20.0, height=10.0)
        >>> doc = svg.Document(200, 100)
        >>> doc.rect(0, 0, 40, 20).fit(doc, padding=10).bbox
        BBox(x=20.0, y=10.0, width=160.0, height=80.0)
        """
        current = self.bbox  # type: ignore[attr-defined]
        if current.empty:
            from ._viewport import unsized_error

            raise unsized_error(self, " to fit")  # type: ignore[arg-type]
        new = fitted_box(box, current, mode, at, padding)
        sx, sy = new.width / current.width, new.height / current.height
        move = Matrix(sx, 0.0, 0.0, sy, new.x - current.x * sx, new.y - current.y * sy)
        return self._compose(move, False, pivot=False)

    def place_along(self, path: Geometry, position: LengthLike = 0.0, *,
                    by: Literal["fraction", "length"] = "fraction", at: str | None = None,
                    offset: LengthLike = 0.0, orient: bool = True) -> Self:
        """Move the element onto a path, turned to face along it, and return ``self``.

        The anchor (or the point *at*) lands on the path, and with *orient* the element turns so its
        own +x axis follows the direction of travel and its -y axis (the top of text) points to the
        left of it. The turn replaces any rotation the element had, so placing again at another
        position moves and turns it there instead of adding up.

        Parameters
        ----------
        path : shape, text, PathData or str
            The path to follow, in this element's parent coordinates; an element's outline is read
            where it is drawn, even under another parent.
        position : float, str or Length, optional
            Where along the path: a fraction of its length, or a distance from its start with
            ``by="length"``. Defaults to 0, the start.
        by : {"fraction", "length"}, optional
            How *position* is measured. Defaults to "fraction".
        at : str, optional
            A named point of the element's own box (``"bottom_center"``, ``"baseline_left"``, ...;
            see :attr:`anchor`), read before turning. Defaults to None, the anchor.
        offset : float, str or Length, optional
            Distance off the path to the left of its direction of travel (negative: to the right),
            the same side as :meth:`~svgwriter.model.elements.PathOperand.offset`. Defaults to 0.
        orient : bool, optional
            Turn the element to face along the path; False only moves it. Defaults to True.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        ValueError
            If the path has zero length, *by* is unknown or *at* is not a known point name.

        See Also
        --------
        place : Move to a coordinate.
        frame_at : The point and direction this method uses.
        svgwriter.ops.distribute : Spread several shapes along a path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> road = svg.line(0, 0, 0, 100)
        >>> car = svg.rect(-4, -2, 8, 4).place_along(road, 0.25)
        >>> car.position, round(car.bbox.width, 3)
        (Point(x=0.0, y=25.0), 4.0)
        >>> sign = svg.rect(0, 0, 10, 4).place_along(svg.line(0, 0, 100, 0), 30, by="length", at="bottom_center", offset=3)
        >>> [round(value, 3) for value in sign.bbox]
        [25.0, -7.0, 10.0, 4.0]
        """
        from ...._internal._page import to_page
        from ..shapes import Path

        if by not in ("fraction", "length"):
            raise ValueError(f"by must be 'fraction' or 'length', got {by!r}")
        distance = to_page(position, self)  # type: ignore[arg-type]
        outline = path if hasattr(path, "frame_at_length") else Path(path)  # type: ignore[arg-type]
        frame = outline.frame_at_length(distance * outline.length if by == "fraction" else distance)  # type: ignore[union-attr]
        return self._put_on(frame, getattr(path, "parent", None), at, to_page(offset, self), orient)  # type: ignore[arg-type]

    def _put_on(self, frame: PathFrame, space: Element | None, at: str | None, shift: float, orient: bool) -> Self:
        """Place the element on *frame* (read in *space*'s user space), as :meth:`place_along` describes."""
        from ...._internal._frames import convert, spaced

        point = Point(frame.point.x + shift * frame.normal.x, frame.point.y + shift * frame.normal.y)
        ahead = Point(point.x + frame.tangent.x, point.y + frame.tangent.y)
        if space is not None:
            point, ahead = convert(spaced(point, space), self.parent), convert(spaced(ahead, space), self.parent)
        if orient:
            heading = math.degrees(math.atan2(ahead[1] - point[1], ahead[0] - point[0]))
            facing = math.degrees(math.atan2(self.matrix.b, self.matrix.a))
            self.rotate(heading - facing, about=at)
        here = self.matrix.map(*(self.anchor if at is None else self._local_point(at)))
        return self._compose(Matrix.translate(point[0] - here.x, point[1] - here.y), False, pivot=False)

    def reset(self) -> Self:
        """Drop the transform and return ``self``.

        Returns
        -------
        Transformable
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 1, 1).translate(3, 3).reset().matrix.is_identity
        True
        """
        self.matrix = None
        return self

    def _transformed_by(self, operator: str, operand: object, in_place: bool) -> Self:
        """Apply an arithmetic operator; ``NotImplemented`` when *operand* does not fit."""
        from ._transformable import offset

        target = self if in_place else self.clone()
        if operator == "@":
            if isinstance(operand, (Real, Angle)):
                return target.rotate(float(operand))
            if isinstance(operand, (*_TRANSFORMS, str)):
                return target.apply(operand, local=True)  # type: ignore[arg-type]
            return NotImplemented
        pair = offset(operand)
        if pair is None and operator in "+-" and _length_pair(operand):
            x, y = operand  # type: ignore[misc]
            return target.translate(x, y) if operator == "+" else target.translate(-x, -y)
        if pair is None:
            if operator == "*" and isinstance(operand, (*_TRANSFORMS, str)):
                raise TypeError("use M @ element (parent frame) or element @ M (local frame) to apply a transform")
            return NotImplemented
        x, y = pair
        if operator == "+":
            return target.translate(x, y)
        if operator == "-":
            return target.translate(-x, -y)
        if operator == "*":
            return target.scale(x, y)
        if x == 0 or y == 0:
            raise ZeroDivisionError("cannot scale an element by 1/0")
        return target.scale(1 / x, 1 / y)

    def __add__(self, other: Any) -> Any:
        """``el + (dx, dy)``: a translated copy; ``el + other_element`` groups them."""
        result = self._transformed_by("+", other, in_place=False)
        return super().__add__(other) if result is NotImplemented else result

    def __radd__(self, other: Any) -> Any:
        result = self._transformed_by("+", other, in_place=False)
        return super().__radd__(other) if result is NotImplemented else result

    def __iadd__(self, other: Any) -> Any:
        """``el += (dx, dy)`` moves in place; containers still append with ``+= element``."""
        result = self._transformed_by("+", other, in_place=True)
        if result is not NotImplemented:
            return result
        parent = super()
        return parent.__iadd__(other) if hasattr(parent, "__iadd__") else NotImplemented  # type: ignore[misc]

    def __sub__(self, other: Any) -> Any:
        """``el - (dx, dy)``: a copy translated by the negated offset."""
        return self._transformed_by("-", other, in_place=False)

    def __isub__(self, other: Any) -> Any:
        return self._transformed_by("-", other, in_place=True)

    def __mul__(self, factor: float | tuple[float, float]) -> Self:
        """``el * k`` or ``el * (sx, sy)``: a copy scaled about the anchor."""
        return self._transformed_by("*", factor, in_place=False)

    def __rmul__(self, factor: float) -> Self:
        return self._transformed_by("*", factor, in_place=False)

    def __imul__(self, factor: float | tuple[float, float]) -> Self:
        return self._transformed_by("*", factor, in_place=True)

    def __truediv__(self, divisor: float | tuple[float, float]) -> Self:
        """``el / k``: a copy scaled by ``1/k`` about the anchor."""
        return self._transformed_by("/", divisor, in_place=False)

    def __itruediv__(self, divisor: float | tuple[float, float]) -> Self:
        return self._transformed_by("/", divisor, in_place=True)

    def __matmul__(self, operand: TransformLike | float | Angle) -> Self:
        """``el @ degrees`` rotates a copy about the anchor; ``el @ M`` applies *M* in the local frame."""
        return self._transformed_by("@", operand, in_place=False)

    def __imatmul__(self, operand: TransformLike | float | Angle) -> Self:
        return self._transformed_by("@", operand, in_place=True)

    def __rmatmul__(self, transform: TransformLike) -> Self:
        """``M @ el``: a copy with *M* applied in the parent frame."""
        if not isinstance(transform, (*_TRANSFORMS, str)):
            return NotImplemented
        return self.clone().apply(transform)
