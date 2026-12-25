"""
A map's projection: its CRS, the region it shows and how that region fits the page, true to aspect.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ._constants import EARTH_RADIUS, LONLAT
from ._crs import is_metric, transformer

__all__ = ["Projection", "fit_projection", "square_region"]

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Projection:
    """How a map puts places on its page: its CRS, the extent it shows in that CRS and the page size.

    The extent fills the page exactly, with one scale for both axes: a page of another aspect shows more of the
    land, never a stretched one. ``map.projection`` holds one; ``map.to_page`` and ``map.from_page`` use it.

    Parameters
    ----------
    crs : str
        The map's CRS as text (``"EPSG:32633"``, or the PROJ text of svgwriter's local projection).
    extent : (float, float, float, float)
        ``(minx, miny, maxx, maxy)`` shown, in `crs` units.
    width, height : float
        The page size in user units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> site = svg.geo.Map(center=(8.69, 49.41), dist=500, width=200)
    >>> projection = site.projection
    >>> projection.scale, round(projection.meters_per_unit, 6)
    (0.2, 5.0)
    """

    crs: str
    extent: Box
    width: float
    height: float

    @property
    def scale(self) -> float:
        """User units per CRS unit (per meter in a metric CRS).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.geo.Projection("EPSG:32633", (0, 0, 1000, 500), 200, 100).scale
        0.2
        """
        return self.width / (self.extent[2] - self.extent[0])

    @property
    def center(self) -> tuple[float, float]:
        """Longitude and latitude of the middle of the page.

        Examples
        --------
        >>> import svgwriter as svg
        >>> site = svg.geo.Map(center=(8.69, 49.41), dist=500)
        >>> [round(v, 6) for v in site.projection.center]
        [8.69, 49.41]
        """
        x, y = self.from_page(np.array([self.width / 2]), np.array([self.height / 2]))
        lon, lat = transformer(self.crs, LONLAT)(x, y)
        return float(lon[0]), float(lat[0])

    @property
    def meters_per_unit(self) -> float:
        """Ground meters per user unit, measured east-west through the middle of the page (great-circle distance).

        Examples
        --------
        >>> import svgwriter as svg
        >>> site = svg.geo.Map(center=(8.69, 49.41), dist=1000, width=400)
        >>> round(site.projection.meters_per_unit, 6)
        5.0
        """
        step = self.width / 20
        u = np.array([self.width / 2 - step, self.width / 2 + step])
        v = np.full(2, self.height / 2)
        lon, lat = transformer(self.crs, LONLAT)(*self.from_page(u, v))
        return _distance(lon[0], lat[0], lon[1], lat[1]) / (2 * step)

    @property
    def north_angle(self) -> float:
        """Degrees clockwise from page up to north, in the middle of the page (0 when north is straight up).

        Examples
        --------
        >>> import svgwriter as svg
        >>> site = svg.geo.Map(center=(8.69, 49.41), dist=500)
        >>> site.projection.north_angle
        0.0
        """
        lon, lat = self.center
        x, y = transformer(LONLAT, self.crs)(np.array([lon, lon]), np.array([lat, min(lat + 0.01, 89.99)]))
        u, v = self.to_page(x, y)
        return round(math.degrees(math.atan2(u[1] - u[0], v[0] - v[1])), 9) + 0.0

    def to_page(self, x: object, y: object) -> tuple[np.ndarray, np.ndarray]:
        """Coordinates in the map's CRS to user units on the page (y down, the top-left corner at 0, 0).

        Parameters
        ----------
        x, y : array_like
            Coordinates in `crs`, any matching shapes.

        Returns
        -------
        tuple of ndarray
            The page x and y.

        Examples
        --------
        >>> import svgwriter as svg
        >>> projection = svg.geo.Projection("EPSG:32633", (0, 0, 1000, 500), 200, 100)
        >>> [float(v) for v in projection.to_page(500, 500)]
        [100.0, 0.0]
        """
        k = self.scale
        return (np.asarray(x, float) - self.extent[0]) * k, (self.extent[3] - np.asarray(y, float)) * k

    def from_page(self, u: object, v: object) -> tuple[np.ndarray, np.ndarray]:
        """User units on the page back to coordinates in the map's CRS.

        Parameters
        ----------
        u, v : array_like
            Page x and y, any matching shapes.

        Returns
        -------
        tuple of ndarray
            The x and y in `crs`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> projection = svg.geo.Projection("EPSG:32633", (0, 0, 1000, 500), 200, 100)
        >>> [float(v) for v in projection.from_page(100, 0)]
        [500.0, 500.0]
        """
        k = self.scale
        return self.extent[0] + np.asarray(u, float) / k, self.extent[3] - np.asarray(v, float) / k


def fit_projection(crs: str, region: Box, width: float | None, height: float | None, padding: float,
                   default_width: float) -> Projection:
    """The projection showing *region* (in *crs*) on a page *width* by *height*, *padding* page units inside its edges.

    A missing width or height follows the region's aspect; with neither, the width is *default_width*.

    Raises
    ------
    ValueError
        If the region is empty or the page too small for the padding.
    """
    minx, miny, maxx, maxy = map(float, region)
    span_x, span_y = maxx - minx, maxy - miny
    if not (span_x > 0 or span_y > 0) or not all(map(math.isfinite, (minx, miny, maxx, maxy))):
        raise ValueError(f"a map needs a region with an area, not {region!r}")
    if span_x <= 0 or span_y <= 0:
        grow = max(span_x, span_y) / 2
        minx, maxx = (minx - grow, maxx + grow) if span_x <= 0 else (minx, maxx)
        miny, maxy = (miny - grow, maxy + grow) if span_y <= 0 else (miny, maxy)
        span_x, span_y = maxx - minx, maxy - miny
    if width is None and height is None:
        width = default_width
    if width is None:
        assert height is not None
        width = (height - 2 * padding) * span_x / span_y + 2 * padding
    if height is None:
        height = (width - 2 * padding) * span_y / span_x + 2 * padding
    inner_w, inner_h = width - 2 * padding, height - 2 * padding
    if inner_w <= 0 or inner_h <= 0:
        raise ValueError(f"a {width:g} by {height:g} map has no room inside padding={padding:g}")
    k = min(inner_w / span_x, inner_h / span_y)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    half_w, half_h = width / k / 2, height / k / 2
    return Projection(crs, (cx - half_w, cy - half_h, cx + half_w, cy + half_h), float(width), float(height))


def square_region(crs: str, lon: float, lat: float, dist: float) -> Box:
    """The square reaching *dist* meters from (*lon*, *lat*) on each side, in *crs*.

    In a CRS whose unit is not the meter, the square is measured with the meters per unit at the center.
    """
    x, y = transformer(LONLAT, crs)(np.array([lon]), np.array([lat]))
    if is_metric(crs):
        return float(x[0] - dist), float(y[0] - dist), float(x[0] + dist), float(y[0] + dist)
    east, north = _offset(lon, lat, dist)
    ex, ey = transformer(LONLAT, crs)(np.array([east[0], north[0]]), np.array([east[1], north[1]]))
    reach_x = math.hypot(ex[0] - x[0], ey[0] - y[0])
    reach_y = math.hypot(ex[1] - x[0], ey[1] - y[0])
    return float(x[0] - reach_x), float(y[0] - reach_y), float(x[0] + reach_x), float(y[0] + reach_y)


def _offset(lon: float, lat: float, dist: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The points *dist* meters east and north of (*lon*, *lat*), on the sphere."""
    angle = math.degrees(dist / EARTH_RADIUS)
    return (lon + angle / max(math.cos(math.radians(lat)), 1e-9), lat), (lon, min(lat + angle, 90.0))


def _distance(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in meters (haversine on the sphere of radius :data:`EARTH_RADIUS`)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS * math.asin(min(1.0, math.sqrt(h)))
