"""
``Connector``: a path that joins two objects.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from ...._internal._constants import (
    CONNECTION_END,
    CONNECTION_START,
    CONNECTOR_ATTRIBUTES,
    CONNECTOR_CURVATURE,
    CONNECTOR_KINDS,
    CONNECTOR_TYPE,
)
from ...._internal._pathbuilder import PathBuilder
from ...._internal._tree import resolve
from ..core import Element
from ._path import Path

if TYPE_CHECKING:
    from ...pathdata.data import BBox

__all__ = ["Connector", "ConnectorKind"]

ConnectorKind = Literal["straight", "elbow"]


def _edge(box: BBox, dx: float, dy: float) -> tuple[float, float]:
    """Where the ray from the centre of *box* along (dx, dy) leaves it."""
    cx, cy = box.center
    reach = [half / abs(step) for half, step in ((box.width / 2, dx), (box.height / 2, dy)) if step]
    t = min(reach) if reach else 0.0
    return cx + dx * t, cy + dy * t


class Connector(Path):
    """A line that joins two objects and stays attached to them in editors.

    The path is drawn from the edge of `start`'s box to the edge of `end`'s box,
    either straight or as an elbow of horizontal and vertical runs. SVG files keep
    the link (Inkscape reroutes the line when either object moves) and PowerPoint
    files get a native connector glued to both shapes.

    Parameters
    ----------
    start, end : Element, optional
        The objects to join; each receives an id if it has none. Defaults to None (a loose end).
    kind : {"straight", "elbow"}, optional
        A direct line, or horizontal and vertical runs with right-angle turns. Defaults to ``"straight"``.
    **kwargs
        Any attribute a :class:`Path` takes (``stroke``, ``marker_end``, ...).

    Raises
    ------
    ValueError
        If `kind` is unknown.

    See Also
    --------
    Path : The plain path.

    Notes
    -----
    The outline is computed when the connector is built, when an end or the kind
    changes and on :meth:`redraw`; moving an object afterwards does not move the
    line until :meth:`redraw` is called.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> a, b = doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20)
    >>> wire = doc.connector(a, b, stroke="black")
    >>> str(wire.d), wire.start is a, wire.end is b
    ('M20 20 L80 20', True, True)
    """

    def __init__(self, start: Element | None = None, end: Element | None = None, *,
                 kind: ConnectorKind = "straight", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.attributes[CONNECTOR_CURVATURE] = 0
        self.kind = kind
        self._attach(CONNECTION_START, start, end)
        self._attach(CONNECTION_END, end, start)
        self.redraw(start, end)

    def _attach(self, name: str, target: Element | None, other: Element | None = None) -> None:
        """Point end *name* at *target*; an id it lacks is numbered in the document of the connector or *other*."""
        if target is None:
            self.attributes.pop(name, None)
            return
        if target.id is None and target.root.tag != "svg":
            home = next((node.root for node in (self, other) if node is not None and node.root.tag == "svg"), None)
            if home is not None:
                target.id = home._auto_id_for(target.tag or "el")
                object.__setattr__(target, "_id_owner", home)
                object.__setattr__(target, "_auto_id", True)
        self.attributes[name] = f"#{target.ensure_id()}"

    @property
    def start(self) -> Element | None:
        """The object at the start, found by id in the connector's tree; None when loose or not found.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(50, 10)
        >>> a, b = doc.circle(5, 5, 5), doc.circle(45, 5, 5)
        >>> wire = doc.connector(a, b)
        >>> wire.start = b
        >>> wire.start is b
        True
        """
        return resolve(self, self.attributes.get(CONNECTION_START))

    @start.setter
    def start(self, value: Element | None) -> None:
        self._attach(CONNECTION_START, value, self.end)
        self.redraw(value, self.end)

    @property
    def end(self) -> Element | None:
        """The object at the end, found by id in the connector's tree; None when loose or not found.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(50, 10)
        >>> a, b = doc.circle(5, 5, 5), doc.circle(45, 5, 5)
        >>> doc.connector(a, b).end is b
        True
        """
        return resolve(self, self.attributes.get(CONNECTION_END))

    @end.setter
    def end(self, value: Element | None) -> None:
        self._attach(CONNECTION_END, value, self.start)
        self.redraw(self.start, value)

    @property
    def kind(self) -> ConnectorKind:
        """``"straight"`` or ``"elbow"``; assigning redraws the line.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> a, b = doc.rect(0, 0, 20, 20), doc.rect(80, 80, 20, 20)
        >>> wire = doc.connector(a, b, kind="elbow")
        >>> wire.kind, str(wire.d)
        ('elbow', 'M20 10 H50 V90 H80')
        """
        routing = self.attributes.get(CONNECTOR_TYPE)
        return next((kind for kind, name in CONNECTOR_KINDS.items() if name == routing), "straight")  # type: ignore[return-value]

    @kind.setter
    def kind(self, value: ConnectorKind) -> None:
        name = str(value).replace("-", "_")
        if name not in CONNECTOR_KINDS:
            raise ValueError(f"unknown connector kind {value!r}; choose one of {', '.join(CONNECTOR_KINDS)}")
        self.attributes[CONNECTOR_TYPE] = CONNECTOR_KINDS[name]
        if CONNECTION_START in self.attributes or CONNECTION_END in self.attributes:
            self.redraw()

    def redraw(self, start: Element | None = None, end: Element | None = None) -> None:
        """Redraw the line between the ends' current boxes; nothing happens while an end is unknown.

        Parameters
        ----------
        start, end : Element, optional
            The ends, when the connector is not yet in their tree. Defaults to None,
            which looks them up by id.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 40)
        >>> a, b = doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20)
        >>> wire = doc.connector(a, b)
        >>> _ = b.translate(0, 10)
        >>> wire.redraw()
        >>> str(wire.d)
        'M20 21.25 L80 28.75'
        """
        first, last = start if start is not None else self.start, end if end is not None else self.end
        boxes = [getattr(target, "bbox", None) for target in (first, last)]
        if boxes[0] is None or boxes[1] is None:
            return
        (x1, y1), (x2, y2) = boxes[0].center, boxes[1].center
        dx, dy = x2 - x1, y2 - y1
        if self.kind == "straight":
            (ax, ay), (bx, by) = _edge(boxes[0], dx, dy), _edge(boxes[1], -dx, -dy)
            self.d = PathBuilder().move_to(ax, ay).line_to(bx, by).build()
            return
        builder = PathBuilder()
        if abs(dx) >= abs(dy):
            (ax, _), (bx, _) = _edge(boxes[0], dx, 0.0), _edge(boxes[1], -dx, 0.0)
            middle = (ax + bx) / 2
            builder.move_to(ax, y1).horizontal_to(middle).vertical_to(y2).horizontal_to(bx)
        else:
            (_, ay), (_, by) = _edge(boxes[0], 0.0, dy), _edge(boxes[1], 0.0, -dy)
            middle = (ay + by) / 2
            builder.move_to(x1, ay).vertical_to(middle).horizontal_to(x2).vertical_to(by)
        self.d = builder.build()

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
        >>> wire = doc.connector(doc.circle(5, 5, 5), doc.circle(45, 5, 5), stroke="red")
        >>> plain = wire.detach()
        >>> type(plain).__name__, "inkscape:connector-type" in plain.attributes, plain.get("stroke")
        ('Path', False, 'red')
        """
        attributes = {name: value for name, value in self.attributes.items() if name not in CONNECTOR_ATTRIBUTES}
        attributes.pop("id", None)
        return Path.from_attributes(attributes)  # type: ignore[arg-type]
