"""
``Connector``: a path that joins two objects and follows them when they move.
"""

from __future__ import annotations

import math
import weakref
from typing import TYPE_CHECKING, Any, Literal

from ...._internal._aim import outline_hit
from ...._internal._boxes import measured_box
from ...._internal._constants import (
    CONNECTION_END,
    CONNECTION_END_POINT,
    CONNECTION_START,
    CONNECTION_START_POINT,
    CONNECTOR_ATTRIBUTES,
    CONNECTOR_CURVATURE,
    CONNECTOR_CURVED,
    CONNECTOR_KINDS,
    CONNECTOR_LABEL,
    CONNECTOR_TYPE,
    FOLLOW_PARSED,
)
from ...._internal._follow import box_exit, follow_one, track
from ...._internal._frames import space_matrix
from ...._internal._pathbuilder import PathBuilder
from ...._internal._tree import link_id, linked
from ...pathdata.data import BBox, point_name
from ..core import Element
from ._constants import CONNECTOR_LABEL_GAP, CONNECTOR_LOOP, CONNECTOR_REACH, CONNECTOR_SIDES
from ._path import Path

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ...._internal._typing import Self
    from ....types import PathDataLike
    from ...pathdata import PathData
    from ...transform.matrix import Matrix
    from ..text import Text

__all__ = ["Connector", "ConnectorKind"]

ConnectorKind = Literal["straight", "elbow", "curved"]

_ENDS = (CONNECTION_START, CONNECTION_END)
_POINTS = (CONNECTION_START_POINT, CONNECTION_END_POINT)


class Connector(Path):
    """A line that joins two objects and follows them when they move.

    Usually made with ``doc.line(a, b)`` or ``doc.path(a, b, kind=...)``. The line runs from `source` to
    `target`, leaving each at a named point (`start`, `end`) or, by default, where the way toward the other
    end meets its outline: the edge of a circle, a diamond, a rounded or turned rectangle, the shapes in a
    group, the turned box of a text. When either object moves, the line is drawn again the next time the
    document is saved, rendered or the connector measured. SVG files keep the link and the named points, so
    a reopened, copied or cloned connector follows its ends too; Inkscape reads the link and PowerPoint files
    get a native connector glued to both shapes.

    Parameters
    ----------
    source, target : Element, optional
        The objects to join; each receives an id if it has none. Defaults to None (a loose end).
    start, end : str, optional
        Where the line leaves `source` and meets `target`: a point name of the box (``"right"``,
        ``"top"``, ``"bottom_left"``, ``"center"``, ...). Defaults to None, the outline point facing the
        other end.
    kind : {"straight", "elbow", "curved"}, optional
        A direct line, horizontal and vertical runs with right-angle turns, or a smooth curve leaving each end
        straight out. Defaults to ``"straight"``.
    label : str or Text, optional
        Text set beside the middle of the line, added next to it (:attr:`label`). Defaults to None.
    **kwargs
        Any attribute a :class:`Path` takes (``stroke``, ``marker_end``, ...); ``fill`` defaults to ``"none"``, as
        a connector is a line.

    Raises
    ------
    ValueError
        If `kind` or a point name is unknown.

    See Also
    --------
    Path : The plain path.

    Notes
    -----
    Following is lazy: moving an end marks nothing. Saving, rendering or measuring the connector compares
    change markers of the ends with the ones it was drawn for and draws again only when they differ, so a
    document where nothing moved saves as fast as without connectors. Reading :attr:`d` draws again too.
    A connector read from a file keeps the line the file has until an end moves.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> a, b = doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20)
    >>> wire = doc.line(a, b, stroke="black")
    >>> str(wire.d), wire.source is a, wire.target is b
    ('M20 20 L80 20', True, True)
    >>> _ = b.translate(0, 10)
    >>> str(wire.d)
    'M20 21.25 L80 28.75'
    """

    def __init__(self, source: Element | None = None, target: Element | None = None, *, start: str | None = None,
                 end: str | None = None, kind: ConnectorKind = "straight", label: str | Text | None = None,
                 **kwargs: Any) -> None:
        kwargs.setdefault("fill", "none")
        super().__init__(**kwargs)
        self._refs: list[Any] = [None, None]
        self._set_point(0, start)
        self._set_point(1, end)
        vars(self)[CONNECTOR_LABEL] = None
        self._set_kind(kind)
        self._attach(0, source, target)
        self._attach(1, target, source)
        if label is not None:
            self.label = label
        self.redraw()
        track(self)

    @classmethod
    def from_attributes(cls, attributes: Mapping[str, str]) -> Self:
        """A connector from raw SVG attributes, as a file has it: it follows its ends from now on.

        The line stays as the attributes draw it until an end moves; the ends are found by the ids
        ``inkscape:connection-start`` and ``inkscape:connection-end`` name, in the tree the connector joins.

        Parameters
        ----------
        attributes : mapping of str to str
            Attributes by SVG name, stored as given.

        Returns
        -------
        Connector
            A new connector, following its ends.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> a, b = doc.rect(0, 10, 20, 20, id="a"), doc.rect(80, 10, 20, 20, id="b")
        >>> wire = doc.add(svg.Connector.from_attributes({"d": "M20 20 L80 20", "inkscape:connector-type":
        ...                                               "polyline", "inkscape:connection-start": "#a",
        ...                                               "inkscape:connection-end": "#b"}))
        >>> wire.source is a, str(wire.d)
        (True, 'M20 20 L80 20')
        >>> _ = b.translate(0, 10)
        >>> str(wire.d)
        'M20 21.25 L80 28.75'
        """
        made = super().from_attributes(attributes)
        made._refs = [None, None]
        vars(made)[CONNECTOR_LABEL] = None
        track(made)
        vars(made)[FOLLOW_PARSED] = True
        return made

    def _follow_copied(self, placed: Mapping[int, Element]) -> None:
        """Point a clone's ends at the copies of ends cloned with it; the others stay the same elements."""
        refs = []
        for ref in self.__dict__.get("_refs", (None, None)):
            held = ref() if ref is not None else None
            moved = placed.get(id(held)) if held is not None else None
            refs.append(ref if moved is None else weakref.ref(moved))
        self._refs = refs

    def _set_point(self, index: int, value: str | None) -> None:
        """Attach end *index* at the box point *value* names, or at the outline (None)."""
        if value is None:
            self.attributes.pop(_POINTS[index], None)
            return
        name = point_name(str(value)).replace("-", "_")
        if name not in BBox.point_names():
            raise ValueError(f"unknown connector end {value!r}; choose one of {', '.join(BBox.point_names())}")
        self.attributes[_POINTS[index]] = name

    def _port(self, index: int) -> str | None:
        value = self.attributes.get(_POINTS[index])
        return None if value is None else str(value)

    def _attach(self, index: int, target: Element | None, other: Element | None = None) -> None:
        """Point end *index* at *target*; an id it lacks is numbered in the document of the connector or *other*."""
        self._refs[index] = None if target is None else weakref.ref(target)
        name = _ENDS[index]
        if target is None:
            self.attributes.pop(name, None)
            return
        self.attributes[name] = f"#{link_id(target, self, other)}"

    def _end(self, index: int) -> Element | None:
        """End *index*: the element it was given while that still has the linked id, else found by id."""
        ref = self.__dict__.get("_refs", (None, None))[index]
        return linked(self, ref() if ref is not None else None, self.attributes.get(_ENDS[index]))

    @property
    def source(self) -> Element | None:
        """The object at the start; None when loose. Assigning redraws the line.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(50, 10)
        >>> a, b = doc.circle(5, 5, 5), doc.circle(45, 5, 5)
        >>> wire = doc.line(a, b)
        >>> wire.source = b
        >>> wire.source is b
        True
        """
        return self._end(0)

    @source.setter
    def source(self, value: Element | None) -> None:
        self._attach(0, value, self.target)
        self.redraw()

    @property
    def target(self) -> Element | None:
        """The object at the end; None when loose. Assigning redraws the line.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(50, 10)
        >>> a, b = doc.circle(5, 5, 5), doc.circle(45, 5, 5)
        >>> doc.line(a, b).target is b
        True
        """
        return self._end(1)

    @target.setter
    def target(self, value: Element | None) -> None:
        self._attach(1, value, self.source)
        self.redraw()

    @property
    def start(self) -> str | None:
        """The point of `source`'s box the line leaves from; None for the outline point facing `target`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> wire = doc.line(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20))
        >>> wire.start = "bottom"
        >>> str(wire.d)
        'M10 20 L80 11.25'
        """
        return self._port(0)

    @start.setter
    def start(self, value: str | None) -> None:
        self._set_point(0, value)
        self.redraw()

    @property
    def end(self) -> str | None:
        """The point of `target`'s box the line meets; None for the outline point facing `source`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> wire = doc.line(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20), end="top_left")
        >>> wire.end, str(wire.d)
        ('top_left', 'M20 8.5714 L80 0')
        """
        return self._port(1)

    @end.setter
    def end(self, value: str | None) -> None:
        self._set_point(1, value)
        self.redraw()

    @property
    def kind(self) -> ConnectorKind:
        """``"straight"``, ``"elbow"`` or ``"curved"``; assigning redraws the line.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> a, b = doc.rect(0, 0, 20, 20), doc.rect(80, 80, 20, 20)
        >>> wire = doc.path(a, b, kind="elbow")
        >>> wire.kind, str(wire.d)
        ('elbow', 'M20 10 H50 V90 H80')
        """
        routing = self.attributes.get(CONNECTOR_TYPE)
        if routing == CONNECTOR_KINDS["straight"] and float(self.attributes.get(CONNECTOR_CURVATURE) or 0):
            return "curved"
        return next((kind for kind, name in CONNECTOR_KINDS.items() if name == routing), "straight")  # type: ignore[return-value]

    @kind.setter
    def kind(self, value: ConnectorKind) -> None:
        self._set_kind(value)
        self.redraw()

    def _set_kind(self, value: str) -> None:
        name = str(value).replace("-", "_")
        if name not in CONNECTOR_KINDS:
            raise ValueError(f"unknown connector kind {value!r}; choose one of {', '.join(CONNECTOR_KINDS)}")
        self.attributes[CONNECTOR_TYPE] = CONNECTOR_KINDS[name]
        self.attributes[CONNECTOR_CURVATURE] = CONNECTOR_CURVED if name == "curved" else 0

    @property
    def label(self) -> Text | None:
        """The text set beside the middle of the line, or None; assign a string or a :class:`Text`.

        The label is its own element, added after the connector in the same parent, and moves with the
        line. Assigning None removes it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> wire = doc.line(doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20), label="yes")
        >>> wire.label.text_content, wire.label.parent is doc.root
        ('yes', True)
        >>> round(wire.label.bbox.center.x)
        50
        """
        return self.__dict__.get(CONNECTOR_LABEL)

    @label.setter
    def label(self, value: str | Text | None) -> None:
        from ..text import Text

        old = self.__dict__.get(CONNECTOR_LABEL)
        if old is not None and old.parent is not None:
            old.parent.remove(old)
        vars(self)[CONNECTOR_LABEL] = Text(value) if isinstance(value, str) else value
        self._place_label()

    @property
    def d(self) -> PathData:
        """The path data, drawn again first when an end moved since it was last drawn.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> a, b = doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20)
        >>> wire = doc.line(a, b)
        >>> _ = a.translate(10, 0)
        >>> str(wire.d)
        'M30 20 L80 20'
        """
        follow_one(self)
        return Path.d.fget(self)  # type: ignore[attr-defined, no-any-return]

    @d.setter
    def d(self, value: PathDataLike) -> None:
        Path.d.fset(self, value)  # type: ignore[attr-defined]

    def _frame(self, element: Element) -> Matrix | None:
        """The matrix from *element*'s parent space into the line's own; None when they are the same."""
        if element.parent is self.parent and self.matrix.is_identity:
            return None
        inner = space_matrix(element.parent) if element.parent is not None else None
        outer = space_matrix(self).inverse()
        return outer if inner is None else outer @ inner

    def _box(self, element: Element | None) -> tuple[BBox, Matrix | None] | None:
        box = measured_box(getattr(element, "bbox", None))
        if element is None or box is None:
            return None
        frame = self._frame(element)
        if frame is not None:
            box = BBox.from_points(frame.map(*point) for point in
                                   ((box.x, box.y), (box.right, box.y), (box.x, box.bottom), (box.right, box.bottom)))
        return box, frame

    def _follow_sources(self) -> tuple[Element | None, ...]:
        return tuple(self._end(index) for index in (0, 1) if _ENDS[index] in self.attributes)

    def _follow_redo(self) -> None:
        self.redraw()

    def redraw(self) -> None:
        """Draw the line again between the ends' current boxes; nothing happens while an end is unknown.

        Saving, rendering, measuring and reading :attr:`d` already redraw a connector whose ends moved;
        this draws it now regardless.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> a, b = doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20)
        >>> wire = doc.line(a, b)
        >>> _ = b.translate(0, 10)
        >>> wire.redraw()
        >>> str(wire.d)
        'M20 21.25 L80 28.75'
        """
        if "_refs" not in self.__dict__:
            return
        ends = (self._end(0), self._end(1))
        found = (self._box(ends[0]), self._box(ends[1]))
        if found[0] is None or found[1] is None or ends[0] is None or ends[1] is None:
            return
        route = {"straight": self._straight, "elbow": self._elbow, "curved": self._curved}[self.kind]
        self.d = route(ends, found)  # type: ignore[arg-type]
        self._place_label()

    def _point(self, index: int, end: Element, frame: Matrix | None) -> tuple[float, float]:
        point = end._named_point(self._port(index))  # type: ignore[attr-defined, arg-type]
        return (point.x, point.y) if frame is None else tuple(frame.map(point.x, point.y))  # type: ignore[return-value]

    def _boundary(self, end: Element, box: BBox, toward: tuple[float, float]) -> tuple[float, float]:
        """Where the way from *toward* to the middle of *end*'s box first meets what *end* draws."""
        cx, cy = box.center
        if toward[0] == cx and toward[1] == cy:
            return cx, cy
        hit = outline_hit(end, self, toward, (cx, cy))
        return box_exit(tuple(box), toward[0] - cx, toward[1] - cy) if hit is None else hit

    def _straight(self, ends: tuple[Element, Element], found: tuple[tuple[BBox, Any], tuple[BBox, Any]]) -> Any:
        (box1, frame1), (box2, frame2) = found
        p2 = self._point(1, ends[1], frame2) if self._port(1) else None
        p1 = (self._point(0, ends[0], frame1) if self._port(0)
              else self._boundary(ends[0], box1, p2 or (box2.center.x, box2.center.y)))
        if p2 is None:
            p2 = self._boundary(ends[1], box2, p1 if self._port(0) else (box1.center.x, box1.center.y))
        return PathBuilder().move_to(*p1).line_to(*p2).build()

    def _sides(self, found: tuple[tuple[BBox, Any], tuple[BBox, Any]]) -> list[tuple[float, float]]:
        """The way the line leaves each end, outward: from a side port, or along the axis the ends lie on."""
        box1, box2 = found[0][0], found[1][0]
        dx, dy = box2.center.x - box1.center.x, box2.center.y - box1.center.y
        sides: list[tuple[float, float] | None] = [CONNECTOR_SIDES.get(self._port(index) or "") for index in (0, 1)]
        apart = {0: box1.right < box2.x or box2.right < box1.x, 1: box1.bottom < box2.y or box2.bottom < box1.y}
        for index in (0, 1):
            if sides[index] is not None:
                continue
            other = sides[1 - index]
            if other is None:
                axis = 0 if abs(dx) >= abs(dy) else 1
            else:
                axis = 0 if other[0] else 1
                if not apart[axis]:
                    axis = 1 - axis
            sign = (1.0 if (dx, dy)[axis] >= 0 else -1.0) * (1.0 if index == 0 else -1.0)
            sides[index] = (sign, 0.0) if axis == 0 else (0.0, sign)
        return sides  # type: ignore[return-value]

    def _anchored(self, ends: tuple[Element, Element], found: tuple[tuple[BBox, Any], tuple[BBox, Any]],
                  sides: list[tuple[float, float]]) -> list[tuple[float, float]]:
        points = []
        for index, side in enumerate(sides):
            box, frame = found[index]
            if self._port(index):
                points.append(self._point(index, ends[index], frame))
            else:
                center = box.center
                reach = box.width + box.height + 1.0
                points.append(self._boundary(ends[index], box, (center.x + side[0] * reach, center.y + side[1] * reach)))
        return points

    def _elbow(self, ends: tuple[Element, Element], found: tuple[tuple[BBox, Any], tuple[BBox, Any]]) -> Any:
        sides = self._sides(found)
        (x1, y1), (x2, y2) = self._anchored(ends, found, sides)
        builder = PathBuilder().move_to(x1, y1)
        across1, across2 = sides[0][0] != 0, sides[1][0] != 0
        if across1 and across2:
            facing = sides[0][0] != sides[1][0]
            turn = (x1 + x2) / 2 if facing else (max(x1, x2) if sides[0][0] > 0 else min(x1, x2)) + sides[0][0] * CONNECTOR_LOOP
            return builder.horizontal_to(turn).vertical_to(y2).horizontal_to(x2).build()
        if not across1 and not across2:
            facing = sides[0][1] != sides[1][1]
            turn = (y1 + y2) / 2 if facing else (max(y1, y2) if sides[0][1] > 0 else min(y1, y2)) + sides[0][1] * CONNECTOR_LOOP
            return builder.vertical_to(turn).horizontal_to(x2).vertical_to(y2).build()
        if across1:
            return builder.horizontal_to(x2).vertical_to(y2).build()
        return builder.vertical_to(y2).horizontal_to(x2).build()

    def _curved(self, ends: tuple[Element, Element], found: tuple[tuple[BBox, Any], tuple[BBox, Any]]) -> Any:
        sides = self._sides(found)
        (x1, y1), (x2, y2) = self._anchored(ends, found, sides)
        reach = math.hypot(x2 - x1, y2 - y1) * CONNECTOR_REACH
        first = (x1 + sides[0][0] * reach, y1 + sides[0][1] * reach)
        second = (x2 + sides[1][0] * reach, y2 + sides[1][1] * reach)
        return PathBuilder().move_to(x1, y1).curve_to(*first, *second, x2, y2).build()

    def _place_label(self) -> None:
        label = self.__dict__.get(CONNECTOR_LABEL)
        parent = self.parent
        if label is None or parent is None or not self.attributes.get("d"):
            return
        if label.parent is None:
            index = next(i for i, child in enumerate(parent.children) if child is self)
            parent.insert(index + 1, label)
        middle, tangent = self.at(0.5), self.tangent_at(0.5)
        if label.parent is not parent:
            return
        if abs(tangent[0]) >= abs(tangent[1]):
            label.place(middle[0], middle[1] - CONNECTOR_LABEL_GAP, at="bottom_center")
        else:
            label.place(middle[0] + CONNECTOR_LABEL_GAP, middle[1], at="center_left")

    def detach(self) -> Path:
        """A plain :class:`Path` with this outline and attributes, without the link.

        Returns
        -------
        Path
            A new, unattached path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(50, 10)
        >>> wire = doc.line(doc.circle(5, 5, 5), doc.circle(45, 5, 5), stroke="red")
        >>> plain = wire.detach()
        >>> type(plain).__name__, "inkscape:connector-type" in plain.attributes, plain.get("stroke")
        ('Path', False, 'red')
        """
        attributes = {name: value for name, value in self.attributes.items() if name not in CONNECTOR_ATTRIBUTES}
        attributes.pop("id", None)
        return Path.from_attributes(attributes)  # type: ignore[arg-type]
