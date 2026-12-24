"""
Aiming at what an element draws: its outline as polylines in another element's space, and where a ray meets it.

Callout tails and connector ends use these to stop on a shape's outline rather than on its box. Shapes give
their outline (clip, transform and every ancestor's transform applied), groups the outlines of what they draw,
and text, images and anything else their own box, turned with them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ._boxes import measured_box
from ._constants import AIM_GROUP_TAGS, AIM_OUTLINE_TAGS, AIM_RINGS, AIM_TOLERANCE, MATRIX_3D
from ._frames import space_matrix
from ._lazy import lazy_numpy
from ._tree import settle_parent

if TYPE_CHECKING:
    import numpy as np

    from ..model.elements.core import Element
    from ..model.transform.matrix import Matrix
else:
    np = lazy_numpy(globals())

__all__ = ["outline_hit", "outline_rings"]


def outline_rings(element: Element, space: Element | None) -> list[np.ndarray]:
    """What *element* draws, as polylines in the user space of *space* (None: the page).

    Parameters
    ----------
    element : Element
        The element to trace: a shape gives its outline, a group the outlines of its children, and anything
        else with a box (text, images) that box, turned as the element is.
    space : Element or None
        The element whose user space (inside its own transform) the points are in; None for the page.

    Returns
    -------
    list of numpy.ndarray
        One ``(n, 2)`` array per subpath, curves cut into short lines; a closed subpath ends on its first
        point. Empty when *element* draws nothing measurable.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._aim import outline_rings
    >>> doc = svg.Document(100, 100)
    >>> g = doc.add(svg.Group()).translate(10, 0)
    >>> ring, = outline_rings(g.rect(0, 0, 4, 2), doc.root)
    >>> ring.tolist()
    [[10.0, 0.0], [14.0, 0.0], [14.0, 2.0], [10.0, 2.0], [10.0, 0.0]]
    """
    outer = space_matrix(space).inverse() if space is not None else None
    rings: list[np.ndarray] = []
    _collect(element, outer, rings)
    return rings


def outline_hit(element: Element, space: Element | None, origin: tuple[float, float],
                toward: tuple[float, float]) -> tuple[float, float] | None:
    """Where the ray from *origin* through *toward* first meets what *element* draws, in *space*'s user space.

    Parameters
    ----------
    element : Element
        The element aimed at (see :func:`outline_rings` for what counts as its outline).
    space : Element or None
        The element whose user space *origin*, *toward* and the result are in; None for the page.
    origin : (float, float)
        Where the ray starts.
    toward : (float, float)
        A point the ray passes through, usually the middle of *element*'s box.

    Returns
    -------
    (float, float) or None
        The first point of the outline on the ray; the point of the outline nearest *origin* when the ray
        misses it (a ring aimed at through its hole); None when *element* draws nothing measurable.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._aim import outline_hit
    >>> doc = svg.Document(100, 100)
    >>> diamond = doc.polygon([(50, 10), (90, 50), (50, 90), (10, 50)])
    >>> [round(v, 6) for v in outline_hit(diamond, doc.root, (0, 0), (50, 50))]
    [30.0, 30.0]
    """
    rings = outline_rings(element, space)
    if not rings:
        return None
    starts = np.concatenate([ring[:-1] for ring in rings if len(ring) > 1] or [np.empty((0, 2))])
    ends = np.concatenate([ring[1:] for ring in rings if len(ring) > 1] or [np.empty((0, 2))])
    if not len(starts):
        point = rings[0][0]
        return float(point[0]), float(point[1])
    ox, oy = float(origin[0]), float(origin[1])
    dx, dy = float(toward[0]) - ox, float(toward[1]) - oy
    if dx or dy:
        ex, ey = ends[:, 0] - starts[:, 0], ends[:, 1] - starts[:, 1]
        wx, wy = starts[:, 0] - ox, starts[:, 1] - oy
        denominator = dx * ey - dy * ex
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (wx * ey - wy * ex) / denominator
            s = (wx * dy - wy * dx) / denominator
        crossing = (np.abs(denominator) > 1e-12) & (s >= -1e-9) & (s <= 1 + 1e-9) & (t >= 0)
        if crossing.any():
            first = float(t[crossing].min())
            return ox + dx * first, oy + dy * first
    return _nearest(starts, ends, ox, oy)


def _collect(element: Element, outer: Matrix | None, rings: list[np.ndarray]) -> None:
    """Add the polylines of what *element* draws, mapped by *outer* from the page, to *rings*."""
    if str(element.attributes.get("display", "")).strip() == "none":
        return
    settle_parent(element)
    tag = element.tag
    if tag in AIM_OUTLINE_TAGS and callable(getattr(element, "outline", None)):
        if "clip-path" in element.attributes or MATRIX_3D in element.__dict__:
            traced, matrix = _flat(element.outline()), _into(element.parent, outer)  # type: ignore[attr-defined]
        else:
            traced, matrix = _traced(element), _into(element, outer)
        rings.extend(traced if matrix is None else [np.asarray(matrix.map(ring), dtype=float) for ring in traced])
        return
    if tag in AIM_GROUP_TAGS:
        before = len(rings)
        for child in element.children:
            if not isinstance(child, str):
                _collect(child, outer, rings)
        if len(rings) > before:
            return
    box = measured_box(getattr(element, "local_bbox", None))
    if box is None:
        return
    matrix = _into(element, outer)
    corners = np.array([(box.x, box.y), (box.right, box.y), (box.right, box.bottom), (box.x, box.bottom),
                        (box.x, box.y)], dtype=float)
    rings.append(corners if matrix is None else np.asarray(matrix.map(corners), dtype=float))


def _traced(element: Element) -> list[np.ndarray]:
    """*element*'s own outline (before its transform) as polylines, kept while its geometry stays the same."""
    attributes = element.attributes
    key = (*(attributes.get(name) for name in sorted(element.geometry_attributes)),  # type: ignore[attr-defined]
           attributes.get("style"), attributes.get("class"))
    kept = element.__dict__.get(AIM_RINGS)
    if kept is None or kept[0] != key:
        kept = (key, _flat(element.local_outline()))  # type: ignore[attr-defined]
        object.__setattr__(element, AIM_RINGS, kept)
    return kept[1]  # type: ignore[no-any-return]


def _into(element: Element | None, outer: Matrix | None) -> Matrix | None:
    """The matrix from *element*'s user space to the space *outer* maps the page into; None when it is the identity."""
    inner = space_matrix(element) if element is not None else None
    if inner is None:
        return outer
    matrix = inner if outer is None else outer @ inner
    return None if matrix.is_identity else matrix


def _flat(data: Any) -> list[np.ndarray]:
    """*data* as polylines: straight data read directly, curves and arcs cut into lines within the tolerance."""
    commands = data.normalize()
    if all(command.code in "MLZ" for command in commands):
        rings: list[np.ndarray] = []
        points: list[tuple[float, float]] = []
        start = (0.0, 0.0)
        for command in commands:
            if command.code == "M":
                if len(points) > 1:
                    rings.append(np.array(points, dtype=float))
                start = (float(command.x), float(command.y))
                points = [start]
            elif command.code == "L":
                points.append((float(command.x), float(command.y)))
            else:
                if points and points[-1] != start:
                    points.append(start)
                if len(points) > 1:
                    rings.append(np.array(points, dtype=float))
                points = [start]
        if len(points) > 1:
            rings.append(np.array(points, dtype=float))
        return rings
    from ._flat._flatten import polylines

    return [np.array(points, dtype=float) for points, _ in polylines(data, AIM_TOLERANCE) if len(points) > 1]


def _nearest(starts: np.ndarray, ends: np.ndarray, x: float, y: float) -> tuple[float, float]:
    """The point of the segments from *starts* to *ends* nearest ``(x, y)``."""
    edge = ends - starts
    lengths = np.einsum("ij,ij->i", edge, edge)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(lengths > 0, ((x - starts[:, 0]) * edge[:, 0] + (y - starts[:, 1]) * edge[:, 1]) / lengths, 0.0)
    closest = starts + edge * np.clip(t, 0.0, 1.0)[:, None]
    best = int(np.argmin(np.hypot(closest[:, 0] - x, closest[:, 1] - y)))
    return float(closest[best, 0]), float(closest[best, 1])
