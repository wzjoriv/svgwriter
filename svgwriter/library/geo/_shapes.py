"""
Geometries out: a document's painted shapes as GeoJSON geometries and features, transforms applied.
"""

from __future__ import annotations

import json
import math
from typing import TYPE_CHECKING, Any

from ..._internal._constants import MAX_SEGMENTS
from ..._internal._flat._flatten import Point, flatten
from ._constants import (
    DATA_PREFIX,
    DEFAULT_TOLERANCE,
    ID_PROPERTY,
    LABEL_PROPERTY,
    MULTI_OF,
    POINT_MARK,
    POINT_VALUE,
)

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element
    from ...model.pathdata import PathData

__all__ = ["features", "geometry"]

Ring = list[Point]


def _area(ring: Ring) -> float:
    """Signed area (positive counter-clockwise with y up)."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:], strict=False)) / 2


def _inside(point: Point, ring: Ring) -> bool:
    x, y = point
    inside = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:], strict=False):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _steps(length: float, tolerance: float) -> int:
    return min(MAX_SEGMENTS, max(1, math.ceil(math.sqrt(max(length, 0.0) / tolerance)))) if tolerance > 0 else 1


def _subpaths(data: PathData, tolerance: float) -> list[tuple[Ring, bool]]:
    """Subpaths as points in double precision (curves and arcs subdivided to within *tolerance*), closed flags."""
    from ...model.pathdata import endpoint_to_center
    from ...model.pathdata.commands import ArcTo, ClosePath, CurveTo, LineTo, MoveTo, QuadTo
    from ...model.transform import Point as Position

    result: list[tuple[Ring, bool]] = []
    points: Ring = []
    current: Point = (0.0, 0.0)
    for command in data.normalize():
        if isinstance(command, MoveTo):
            if len(points) > 1:
                result.append((points, False))
            current = (command.x, command.y)
            points = [current]
            continue
        if isinstance(command, ClosePath):
            if points:
                if points[-1] != points[0]:
                    points.append(points[0])
                result.append((points, True))
                current = points[0]
                points = [current]
            continue
        if not isinstance(command, (LineTo, CurveTo, QuadTo, ArcTo)):
            continue
        if not points:
            points = [current]
        end = (command.x, command.y)
        if isinstance(command, LineTo):
            points.append(end)
        elif isinstance(command, (CurveTo, QuadTo)):
            controls = [current, (command.x1, command.y1)]
            if isinstance(command, CurveTo):
                controls.append((command.x2, command.y2))
            controls.append(end)
            bend = max(math.hypot(a[0] - 2 * b[0] + c[0], a[1] - 2 * b[1] + c[1])
                       for a, b, c in zip(controls, controls[1:], controls[2:], strict=False))
            steps = _steps(0.75 * bend, tolerance)
            degree = len(controls) - 1
            for i in range(1, steps + 1):
                t = i / steps
                weights = [math.comb(degree, k) * (1 - t) ** (degree - k) * t ** k for k in range(degree + 1)]
                points.append((sum(w * c[0] for w, c in zip(weights, controls, strict=False)),
                               sum(w * c[1] for w, c in zip(weights, controls, strict=False))))
        elif isinstance(command, ArcTo):
            arc = endpoint_to_center(Position(*current), Position(*end), command.rx, command.ry, command.rotation,
                                     command.large_arc, command.sweep)
            if arc is None:
                points.append(end)
            else:
                radius = max(arc.rx, arc.ry)
                steps = _steps(radius * arc.sweep ** 2 / 8, tolerance) if radius else 1
                points.extend((arc.point_at(i / steps).x, arc.point_at(i / steps).y) for i in range(1, steps))
                points.append(end)
        current = end
    if len(points) > 1:
        result.append((points, False))
    return result


def _polygons(rings: list[Ring]) -> list[list[Ring]]:
    """Rings nested into polygons the even-odd way: a ring inside an odd number of others is a hole."""
    rings = sorted((ring for ring in rings if abs(_area(ring)) > 0), key=lambda ring: -abs(_area(ring)))
    polygons: list[list[Ring]] = []
    owners: list[tuple[Ring, list[Ring]]] = []
    for ring in rings:
        containing = [(outer, polygon) for outer, polygon in owners if _inside(ring[0], outer)]
        depth = sum(1 for other in rings if other is not ring and abs(_area(other)) >= abs(_area(ring))
                    and _inside(ring[0], other))
        if depth % 2 and containing:
            hole = ring if _area(ring) < 0 else ring[::-1]
            containing[-1][1].append(hole)
        else:
            polygon = [ring if _area(ring) > 0 else ring[::-1]]
            polygons.append(polygon)
            owners.append((ring, polygon))
    return polygons


def _coordinates(points: Ring) -> list[list[float]]:
    return [[x, y] for x, y in points]


def _parts(document: Document, flip: bool, scale: float, tolerance: float) -> dict[int, list[dict[str, Any]]]:
    """GeoJSON parts of each top-level element, keyed by its index in the root, in root user units."""
    from ..._internal._render._rendering import view_matrix
    from ...ops.render import page_size

    with document._sized():  # a document sized to its content is flattened onto that size: undo the same view
        unview = view_matrix(document, *page_size(document)).inverse()
        items = flatten(document).items
    parts: dict[int, list[dict[str, Any]]] = {}

    def geo(point: Point) -> Point:
        x, y = point[0] / scale + 0.0, point[1] / scale + 0.0
        return x, -y + 0.0 if flip else y

    for item in items:
        top: Element | None = item.source
        while top is not None and top.parent is not None and top.parent.parent is not None:
            top = top.parent
        index = -1
        if top is not None and top.parent is not None:
            index = next(i for i, child in enumerate(top.parent.children) if child is top)
        bucket = parts.setdefault(index, [])
        lines = _subpaths(item.data.transformed(unview), tolerance)
        if item.source is not None and item.source.attributes.get(POINT_MARK) == POINT_VALUE:
            xs = [x for points, _ in lines for x, _ in points]
            ys = [y for points, _ in lines for _, y in points]
            if xs:
                bucket.append({"type": "Point",
                               "coordinates": list(geo(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)))})
            continue
        filled = item.fill is not None and item.fill_opacity > 0
        rings: list[Ring] = []
        for points, _closed in lines:
            mapped = [geo(point) for point in points]
            if filled and len(set(mapped)) >= 3:
                rings.append(mapped if mapped[0] == mapped[-1] else [*mapped, mapped[0]])
            elif len(mapped) >= 2 and item.stroke is not None:
                bucket.append({"type": "LineString", "coordinates": _coordinates(mapped)})
        for polygon in _polygons(rings):
            bucket.append({"type": "Polygon", "coordinates": [_coordinates(ring) for ring in polygon]})
    return parts


def _combined(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """One geometry of *parts*: itself, a Multi type when they share one, else a GeometryCollection."""
    if len(parts) == 1:
        return parts[0]
    kinds = {part["type"] for part in parts}
    if len(kinds) == 1 and (kind := kinds.pop()) in MULTI_OF:
        return {"type": MULTI_OF[kind], "coordinates": [part["coordinates"] for part in parts]}
    return {"type": "GeometryCollection", "geometries": parts}


def geometry(document: Document, *, flip: bool = True, scale: float = 1.0,
             tolerance: float = DEFAULT_TOLERANCE) -> dict[str, Any]:
    """Every painted shape of *document* as one GeoJSON geometry, transforms applied.

    Filled shapes become polygons (subpaths nested even-odd into exteriors and holes), unfilled and open
    stroked subpaths line strings and circles drawn for Points points again; curves are flattened to within
    *tolerance*. One kind of part gives a ``Multi`` geometry, several a GeometryCollection.

    Parameters
    ----------
    document : Document
        The drawing.
    flip : bool, optional
        Negate y, so up in the drawing is north. Defaults to True (the inverse of :func:`draw`'s default).
    scale : float, optional
        User units per coordinate unit; coordinates are divided by it. Defaults to 1.
    tolerance : float, optional
        Largest distance, in user units, a flattened curve strays from the curve. Defaults to 0.1.

    Returns
    -------
    dict
        A GeoJSON geometry (``{"type": ..., "coordinates": ...}``); exteriors run counter-clockwise and
        holes clockwise, as RFC 7946 asks.

    See Also
    --------
    draw : The other way.

    Notes
    -----
    ``doc.to("shapely")`` is ``shapely.geometry.shape`` of this. Text is flattened to outlines; images are
    skipped.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 4, 2)
    >>> svg.geo.geometry(doc, flip=False)["type"]
    'Polygon'
    """
    parts = [part for bucket in _parts(document, flip, scale, tolerance).values() for part in bucket]
    return _combined(parts) if parts else {"type": "GeometryCollection", "geometries": []}


def _properties(element: Element) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for key, value in element.attributes.items():
        if isinstance(key, str) and key.startswith(DATA_PREFIX) and key not in (POINT_MARK,
                                                                                DATA_PREFIX + ID_PROPERTY):
            try:
                properties[key[len(DATA_PREFIX):]] = json.loads(str(value))
            except ValueError:
                properties[key[len(DATA_PREFIX):]] = str(value)
    if element.label is not None:
        properties.setdefault(LABEL_PROPERTY, element.label)
    return properties


def features(document: Document, *, flip: bool = True, scale: float = 1.0,
             tolerance: float = DEFAULT_TOLERANCE) -> dict[str, Any]:
    """A GeoJSON FeatureCollection with one Feature per top-level element that has a shape.

    Each Feature takes the element's id, its ``data-*`` attributes as properties (JSON values parsed) and
    its label as the ``name`` property.

    Parameters
    ----------
    document : Document
        The drawing.
    flip, scale, tolerance
        As :func:`geometry`.

    Returns
    -------
    dict
        The FeatureCollection, ready for ``json.dumps``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 4, 4, id="field")
    >>> svg.geo.features(doc)["features"][0]["id"]
    'field'
    """
    parts = _parts(document, flip, scale, tolerance)
    collection = []
    from ...model.elements.core import Element

    for index, element in enumerate(document.root.children):
        found = parts.get(index)
        if not found or not isinstance(element, Element):
            continue
        feature: dict[str, Any] = {"type": "Feature", "geometry": _combined(found),
                                   "properties": _properties(element)}
        stored = element.attributes.get(DATA_PREFIX + ID_PROPERTY)
        if element.id is not None:
            feature["id"] = str(element.id)
        elif stored is not None:
            feature["id"] = json.loads(str(stored))
        collection.append(feature)
    return {"type": "FeatureCollection", "features": collection}
