"""
Features found by name: the named buildings, areas, waterways and streets of map data, and a point on each.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

from ..._internal._errors import UnknownNameError
from ..._internal._messages import suggest
from ._constants import LABEL_PROPERTY

__all__ = ["find_named", "frame_names", "named_point", "street_names"]


def find_named(name: str, named: Iterable[tuple[str, Any]], what: str) -> list[Any]:
    """The things of *named* (name, thing pairs) called *name*.

    The name matches exactly, else ignoring case, else as a part of one name (``"City Hall"`` finds
    ``"Lawrence City Hall"``) when it is a part of no other.

    Parameters
    ----------
    name : str
        The name to look for.
    named : iterable of (str, object)
        The things by their names; a name may come more than once (a street's many edges).
    what : str
        What holds them, for errors (``"the map data"``).

    Returns
    -------
    list
        Every thing of the matching name, at least one.

    Raises
    ------
    UnknownNameError
        If nothing has the name, with the closest names; or the name is a part of several names, naming them.
    """
    pairs = list(named)
    names = list(dict.fromkeys(found for found, _ in pairs))
    folded = name.casefold()
    for test in (lambda other: other == name, lambda other: other.casefold() == folded):
        exact = [found for found in names if test(found)]
        if exact:
            return [thing for found, thing in pairs if found == exact[0]]
    within = [found for found in names if folded in found.casefold()]
    if len(within) == 1:
        return [thing for found, thing in pairs if found == within[0]]
    if within:
        raise UnknownNameError(f"{name!r} is a part of several names in {what}: {', '.join(map(repr, within))}; "
                               f"give the whole name")
    raise UnknownNameError(f"nothing in {what} is called {name!r}{suggest(name, names)}")


def named_point(geometries: list[Any]) -> tuple[float, float]:
    """A point on the feature drawn by *geometries*: inside an area, halfway along the longest line, else a point."""
    from shapely.ops import unary_union

    shape = unary_union(geometries)
    if shape.geom_type in ("Polygon", "MultiPolygon"):
        point = shape.representative_point()
    elif shape.geom_type in ("LineString", "MultiLineString"):
        longest = max(getattr(shape, "geoms", [shape]), key=lambda line: line.length)
        point = longest.interpolate(0.5, normalized=True)
    else:
        point = shape.representative_point()
    return float(point.x), float(point.y)


def frame_names(frame: Any) -> Iterator[tuple[str, Any]]:
    """The named rows of a GeoDataFrame: (name, geometry) pairs."""
    if frame is None or LABEL_PROPERTY not in frame.columns:
        return
    for found, geometry in zip(frame[LABEL_PROPERTY], frame.geometry, strict=True):
        if isinstance(found, str) and geometry is not None and not geometry.is_empty:
            yield found, geometry


def street_names(graph: Any) -> Iterator[tuple[str, Any]]:
    """The named edges of a street graph: (name, line) pairs, one per name an edge has."""
    if graph is None:
        return
    from shapely.geometry import LineString

    nodes = graph.nodes
    for u, v, data in graph.edges(data=True):
        names = data.get(LABEL_PROPERTY)
        if names is None:
            continue
        line = data.get("geometry") or LineString([(nodes[u]["x"], nodes[u]["y"]), (nodes[v]["x"], nodes[v]["y"])])
        for found in names if isinstance(names, list) else [names]:
            yield str(found), line
