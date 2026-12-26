"""
Places on ``vs.geo.Map``: page positions of places and back, routes through waypoints or along streets, and
markers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast, overload

import numpy as np

from ..._internal._roles import themed_role
from ._constants import LONLAT, MARKER_ROLE, ROLE_LAYERS, ROUTE_HALO_ROLE, ROUTE_ROLE
from ._crs import crs_of, crs_text, transformer
from ._features import is_map_data, read_features

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.elements.structure import Group, Layer
    from ...model.transform import Point
    from ...types import ArrayLike, CRSLike, PointLike
    from ._projection import Projection

__all__ = ["PlacesMixin"]


class PlacesMixin:
    """Page positions, routes and markers of a map; mixed into :class:`~vecscript.geo.Map`."""

    if TYPE_CHECKING:
        projection: Projection
        _roles: list[str]
        _routes: list[str]
        _graphs: list[tuple[Any, str]]

        def _layer(self, name: str, rank_role: str | None = None) -> Layer: ...

    @overload
    def to_page(self, points: tuple[float, float], *, crs: CRSLike | None = None) -> Point: ...
    @overload
    def to_page(self, points: ArrayLike, *, crs: CRSLike | None = None) -> np.ndarray: ...
    def to_page(self, points: ArrayLike, *, crs: CRSLike | None = None) -> Point | np.ndarray:
        """Where places are on the map, in the map's user units (its own coordinates, y down).

        Parameters
        ----------
        points : (float, float) or array_like of shape (N, 2)
            Longitude and latitude, or coordinates in `crs`.
        crs : str, int or pyproj.CRS, optional
            The CRS of *points*. Defaults to None (lon / lat).

        Returns
        -------
        Point or ndarray
            A point for one pair, else an ``(N, 2)`` array.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> m.to_page((8.69, 49.41))
        Point(x=100.0, y=100.0)
        """
        from ...model.transform import Point

        array = np.asarray(points, dtype=float)
        single = array.ndim == 1
        array = array.reshape(-1, 2)
        projection = self.projection
        x, y = transformer(crs_text(crs) or LONLAT, projection.crs)(array[:, 0], array[:, 1])
        u, v = projection.to_page(x, y)
        page = np.round(np.column_stack([u, v]), 9) + 0.0
        return Point(float(page[0, 0]), float(page[0, 1])) if single else page

    def from_page(self, points: ArrayLike, *, crs: CRSLike | None = None) -> np.ndarray:
        """The places at points of the map, in longitude and latitude or another CRS.

        Parameters
        ----------
        points : (float, float) or array_like of shape (N, 2)
            Points in the map's user units.
        crs : str, int or pyproj.CRS, optional
            The CRS of the result. Defaults to None (lon / lat).

        Returns
        -------
        ndarray
            ``(2,)`` for one point, else ``(N, 2)``.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> m.from_page((100, 100)).round(6).tolist()
        [8.69, 49.41]
        """
        array = np.asarray(points, dtype=float)
        single = array.ndim == 1
        array = array.reshape(-1, 2)
        projection = self.projection
        x, y = transformer(projection.crs, crs_text(crs) or LONLAT)(*projection.from_page(array[:, 0], array[:, 1]))
        found = np.column_stack([x, y])
        return found[0] if single else found

    def route(self, points: object, *, along: object = None, crs: CRSLike | None = None, label: str | None = None,
              halo: bool = True) -> Group:
        """A route through waypoints, drawn over the map in the ``map.route`` role on a light halo.

        Straight lines join the waypoints, unless `along` gives a street graph: then each waypoint meets the
        nearest point of the nearest street, and consecutive ones join by the shortest path through the graph,
        by the edges' ``length`` in meters and in the directions the graph allows, drawn along each edge's
        ``geometry`` where it has one, so the route follows the streets. A waypoint off the street joins it by
        a short straight piece, so the route reaches every waypoint.

        Parameters
        ----------
        points : array_like of shape (N, 2), or a line geometry
            The waypoints in order, at least two different ones: longitude and latitude (or `crs`
            coordinates), or a shapely or GeoJSON LineString, or a GeoDataFrame or GeoSeries of one line (in
            its own CRS). Repeated consecutive waypoints count once.
        along : networkx graph or bool, optional
            A street graph to follow (nodes with ``x`` and ``y``, ``graph["crs"]``, as osmnx makes), or True
            for the street graphs the map has drawn. Defaults to None: straight lines between the waypoints.
        crs : str, int or pyproj.CRS, optional
            The CRS of *points*. Defaults to None (lon / lat, or the geometry's own).
        label : str, optional
            The route's name, shown by :meth:`legend` (once, however many routes share it). Defaults to None.
        halo : bool, optional
            Draw a wider ``map.route.halo`` line under it, so it stands out from the streets. Defaults to True.

        Returns
        -------
        Group
            The halo and the line, in the "Routes" layer.

        Raises
        ------
        ValueError
            If there are fewer than two different waypoints, a line geometry has several separate parts,
            `along` is True on a map that drew no street graph, or no path through the graph joins two
            consecutive waypoints (the error names them).
        TypeError
            If `along` is neither a street graph nor a bool.

        See Also
        --------
        marker : A dot with a name at one place.
        to_page : Where a place is on the map.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> walk = m.route([(8.686, 49.408), (8.69, 49.41), (8.694, 49.411)], label="Walk")
        >>> [part.classes for part in walk]
        [['role-map-route-halo'], ['role-map-route']]

        Along the streets of downtown Lawrence, Massachusetts (shipped with vecscript, so offline), from City
        Hall to the Public Library:

        >>> town = vs.geo.fetch("Lawrence, Massachusetts", dist=400, network="walk")
        >>> m = vs.geo.Map(*town, bounds=town.bounds, width=400)
        >>> ends = [town.find("City Hall"), town.find("Public Library")]
        >>> line = m.route(ends, along=True)[-1].points
        >>> start = m.to_page(ends[0])
        >>> len(line) > 2, tuple(line[0]) == (round(start.x, 2), round(start.y, 2))
        (True, True)
        """
        from ...model.elements.shapes import Polyline
        from ...model.elements.structure import Group

        page, names = self._waypoints(points, crs)
        if along is not None and along is not False:
            page = self._along(along, page, names)
        coordinates = [tuple(point) for point in _distinct(np.round(page, 2)).tolist()]
        group = Group()
        if halo:
            group.add(themed_role(Polyline(coordinates, fill="none"), ROUTE_HALO_ROLE, ("fill",)))
        group.add(themed_role(Polyline(coordinates, fill="none"), ROUTE_ROLE, ("fill",)))
        if label is not None:
            group.label = label
            if label not in self._routes:
                self._routes.append(label)
        self._layer(ROLE_LAYERS[ROUTE_ROLE]).add(group)
        return group

    def marker(self, point: PointLike, label: str | None = None, *, crs: CRSLike | None = None, radius: float | None = None) -> Group:
        """A place marked by a dot, with its name to the right, over the map.

        Parameters
        ----------
        point : (float, float)
            Longitude and latitude, or coordinates in `crs`.
        label : str, optional
            The name written beside the dot (``map.label`` role). Defaults to None.
        crs : str, int or pyproj.CRS, optional
            The CRS of *point*. Defaults to None (lon / lat).
        radius : float, optional
            The dot's radius. Defaults to None, the theme's ``map.marker`` (4.5).

        Returns
        -------
        Group
            The dot and its name, in the "Markers" layer; ``group[0]`` is the dot, to place more things by.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> start = m.marker((8.69, 49.41), "Start")
        >>> start[0].center, start[1].text_content
        (Point(x=100.0, y=100.0), 'Start')
        """
        from ...model.elements.shapes import Circle
        from ...model.elements.structure import Group
        from ...model.elements.text import Text
        from ...model.theme.theme import theme_for

        x, y = map(float, point)
        where = self.to_page((x, y), crs=crs)
        size = float(radius if radius is not None else theme_for(cast("Element", self)).dimension("map.marker"))
        dot = themed_role(Circle(where.x, where.y, size), MARKER_ROLE)
        group = Group(dot)
        if label is not None:
            name = themed_role(Text(label, x=0, y=0), "map.label")
            group.add(name)
            name.center_left = dot.center_right + (size * 0.8, 0)
            group.label = label
        self._layer(ROLE_LAYERS[MARKER_ROLE]).add(group)
        if MARKER_ROLE not in self._roles:
            self._roles.append(MARKER_ROLE)
        return group

    def _waypoints(self, points: object, crs: CRSLike | None) -> tuple[np.ndarray, list[str]]:
        """The distinct waypoints of *points* on the page, with how errors name each."""
        if is_map_data(points):
            parts = [array for feature in read_features(points, keep=False) for part in feature.parts
                     for array in part.arrays]
            if len(parts) != 1:
                raise ValueError(f"a route is one line; this geometry has {len(parts)} separate parts")
            source = parts[0]
            source_crs = crs_text(crs) or crs_of(points) or LONLAT
        else:
            source = np.asarray(points, dtype=float).reshape(-1, 2)
            source_crs = crs_text(crs) or LONLAT
        keep = _distinct_mask(source)
        source = source[keep]
        if len(source) < 2:
            raise ValueError("a route needs at least two different waypoints")
        names = [f"waypoint {index} ({x:g}, {y:g})" for index, (x, y) in enumerate(source.tolist())]
        return self.to_page(source, crs=source_crs), names

    def _along(self, along: object, page: np.ndarray, names: list[str]) -> np.ndarray:
        """The page points of the shortest walk by *page* through the street graph *along* names."""
        from ._osm import is_street_graph
        from ._routing import street_path

        if along is True:
            graph, graph_crs = self._street_graph()
        elif is_street_graph(along):
            graph, graph_crs = along, crs_of(along) or LONLAT
        else:
            raise TypeError(f"along= takes a street graph or True, not {type(along).__name__}")
        projection = self.projection
        to_map = transformer(graph_crs, projection.crs)

        def page_of(coordinates: np.ndarray) -> np.ndarray:
            return np.column_stack(projection.to_page(*to_map(coordinates[:, 0], coordinates[:, 1])))

        return street_path(graph, page, page_of, projection.meters_per_unit, names).points

    def _street_graph(self) -> tuple[Any, str]:
        """The street graph the map drew (all of them joined, when several share a CRS), with its CRS."""
        graphs = self._graphs
        if not graphs:
            raise ValueError("along=True follows the map's street graph, but the map has drawn none; "
                             "pass the graph itself")
        crss = {graph_crs for _, graph_crs in graphs}
        if len(crss) > 1:
            raise ValueError("the map drew street graphs in several CRSs; pass the one to follow as along=")
        if len(graphs) == 1:
            return graphs[0]
        import networkx as nx

        return nx.compose_all([graph for graph, _ in graphs]), crss.pop()


def _distinct_mask(points: np.ndarray) -> np.ndarray:
    """Which points differ from the one before them (the first always does)."""
    keep = np.ones(len(points), dtype=bool)
    keep[1:] = np.any(points[1:] != points[:-1], axis=1)
    return keep


def _distinct(points: np.ndarray) -> np.ndarray:
    return points[_distinct_mask(points)]
