"""
Places on ``svg.geo.Map``: page positions of places and back, routes through waypoints, and markers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast, overload

import numpy as np

from ..._internal._roles import themed_role
from ._constants import LONLAT, MARKER_ROLE, ROLE_LAYERS, ROUTE_HALO_ROLE, ROUTE_ROLE
from ._crs import crs_text, transformer
from ._features import is_map_data, read_features

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.elements.structure import Group, Layer
    from ...model.transform import Point
    from ...types import ArrayLike, CRSLike, PointLike
    from ._projection import Projection

__all__ = ["PlacesMixin"]


class PlacesMixin:
    """Page positions, routes and markers of a map; mixed into :class:`~svgwriter.geo.Map`."""

    if TYPE_CHECKING:
        projection: Projection
        _roles: list[str]
        _routes: list[str]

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
        >>> import svgwriter as svg
        >>> m = svg.geo.Map(center=(8.69, 49.41), dist=500, width=200)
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
        >>> import svgwriter as svg
        >>> m = svg.geo.Map(center=(8.69, 49.41), dist=500, width=200)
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

    def route(self, points: object, *, crs: CRSLike | None = None, label: str | None = None, halo: bool = True) -> Group:
        """A route through waypoints, drawn over the map in the ``map.route`` role on a light halo.

        Parameters
        ----------
        points : array_like of shape (N, 2), or a line geometry
            The waypoints in order: longitude and latitude (or `crs` coordinates), or a shapely or GeoJSON
            LineString.
        crs : str, int or pyproj.CRS, optional
            The CRS of *points*. Defaults to None (lon / lat, or the geometry's own).
        label : str, optional
            The route's name, shown by :meth:`legend`. Defaults to None.
        halo : bool, optional
            Draw a wider ``map.route.halo`` line under it, so it stands out from the streets. Defaults to True.

        Returns
        -------
        Group
            The halo and the line, in the "Routes" layer.

        Examples
        --------
        >>> import svgwriter as svg
        >>> m = svg.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> walk = m.route([(8.686, 49.408), (8.69, 49.41), (8.694, 49.411)], label="Walk")
        >>> [part.classes for part in walk]
        [['role-map-route-halo'], ['role-map-route']]
        """
        from ...model.elements.shapes import Polyline
        from ...model.elements.structure import Group

        if is_map_data(points):
            features = read_features(points, keep=False)
            source_crs = crs_text(crs) or LONLAT
            array = np.concatenate([a for f in features for p in f.parts for a in p.arrays])
            page = self.to_page(array, crs=source_crs)
        else:
            page = self.to_page(np.asarray(points, dtype=float).reshape(-1, 2), crs=crs)
        coordinates = [tuple(point) for point in np.round(page, 2).tolist()]
        group = Group()
        if halo:
            group.add(themed_role(Polyline(coordinates, fill="none"), ROUTE_HALO_ROLE, ("fill",)))
        group.add(themed_role(Polyline(coordinates, fill="none"), ROUTE_ROLE, ("fill",)))
        if label is not None:
            group.label = label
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
        >>> import svgwriter as svg
        >>> m = svg.geo.Map(center=(8.69, 49.41), dist=500, width=200)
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
