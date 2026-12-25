"""
Coordinate reference systems of maps: the built-in local projection, lon / lat, and pyproj for every other CRS.
"""

from __future__ import annotations

import functools
import math
import re
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import EARTH_RADIUS, LOCAL_CRS, LONLAT, LONLAT_NAMES

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["crs_of", "crs_text", "is_lonlat", "is_metric", "is_projected", "local_crs", "transformer"]

Arrays = tuple[np.ndarray, np.ndarray]

_LOCAL_RE = re.compile(r"\+proj=aeqd\s+\+lat_0=(?P<lat>[-+\d.eE]+)\s+\+lon_0=(?P<lon>[-+\d.eE]+)\s+\+R=(?P<r>[\d.eE]+)")


def local_crs(lon: float, lat: float) -> str:
    """The PROJ text of the local projection centered on *lon*, *lat*: azimuthal equidistant on a sphere, in meters.

    Distances from the center are true and north is up through it, so a city or a region draws without visible
    distortion. vecscript computes it itself; pyproj and geopandas read the same text (``gdf.to_crs(m.crs)``).
    """
    return LOCAL_CRS.format(lat=_short(lat), lon=_short(lon), radius=_short(EARTH_RADIUS))


def crs_text(crs: object) -> str | None:
    """*crs* as text: a string as given, a pyproj CRS (or anything with ``to_string``) as its text, None for None."""
    if crs is None:
        return None
    if isinstance(crs, str):
        return crs.strip()
    to_string = getattr(crs, "to_string", None)
    if callable(to_string):
        return str(to_string())
    if isinstance(crs, int):
        return f"EPSG:{crs}"
    raise TypeError(f"a CRS is a string such as 'EPSG:32633', an EPSG code or a pyproj CRS, not {type(crs).__name__}")


def crs_of(item: object) -> str | None:
    """The CRS *item* declares: a geopandas object's ``crs``, a street graph's ``graph["crs"]``; else None."""
    graph = getattr(item, "graph", None)
    if isinstance(graph, dict) and "crs" in graph:
        return crs_text(graph["crs"])
    found = getattr(item, "crs", None)
    if found is None or callable(found):
        return None
    return crs_text(found)


def is_lonlat(crs: str | None) -> bool:
    """Whether *crs* is longitude and latitude in degrees (WGS 84)."""
    if crs is None:
        return False
    if crs.upper().replace(" ", "") in LONLAT_NAMES:
        return True
    if _local(crs) is not None:
        return False
    found = _pyproj_crs(crs, required=False)
    return bool(found is not None and found.is_geographic and found.to_epsg() == 4326)


def is_projected(crs: str | None) -> bool:
    """Whether *crs* is a projected CRS (coordinates on a plane, such as meters), not angles."""
    if crs is None or is_lonlat(crs):
        return False
    if _local(crs) is not None:
        return True
    found = _pyproj_crs(crs, required=True)
    return bool(found.is_projected)


def is_metric(crs: str | None) -> bool:
    """Whether *crs* is projected with coordinates in meters (the local projection, UTM zones and most others)."""
    if not is_projected(crs):
        return False
    assert crs is not None
    if _local(crs) is not None:
        return True
    axes = _pyproj_crs(crs, required=True).axis_info
    return bool(axes) and str(axes[0].unit_name).lower() in ("metre", "meter")


def transformer(source: str, target: str) -> Callable[[np.ndarray, np.ndarray], Arrays]:
    """A function taking x and y arrays in *source* to *target*.

    The local projection and lon / lat convert without pyproj; any other pair goes through pyproj.

    Raises
    ------
    ImportError
        If the pair needs pyproj and it is not installed.
    """
    return _transformer(_key(source), _key(target))


def _short(value: float) -> str:
    return f"{float(value):.10g}"


def _key(crs: str) -> str:
    """One spelling per CRS for the cache: lon / lat names fold to ``EPSG:4326``."""
    return LONLAT if crs.upper().replace(" ", "") in LONLAT_NAMES else crs


def _local(crs: str) -> tuple[float, float, float] | None:
    """The center (lon, lat) and sphere radius of a local projection, or None for any other CRS."""
    found = _LOCAL_RE.search(crs)
    return None if found is None else (float(found["lon"]), float(found["lat"]), float(found["r"]))


@functools.lru_cache(maxsize=64)
def _transformer(source: str, target: str) -> Callable[[np.ndarray, np.ndarray], Arrays]:
    if source == target:
        return lambda x, y: (np.asarray(x, float), np.asarray(y, float))
    local_source, local_target = _local(source), _local(target)
    lonlat_source, lonlat_target = source == LONLAT, target == LONLAT
    if local_target is not None and (lonlat_source or local_source is not None):
        unproject = _inverse(*local_source) if local_source is not None else None
        forward = _forward(*local_target)
        return forward if unproject is None else lambda x, y: forward(*unproject(x, y))
    if local_source is not None and lonlat_target:
        return _inverse(*local_source)
    from pyproj import Transformer

    _pyproj_crs(source, required=True)
    pyproj = Transformer.from_crs(source, target, always_xy=True)

    def convert(x: np.ndarray, y: np.ndarray) -> Arrays:
        tx, ty = pyproj.transform(np.asarray(x, float), np.asarray(y, float))
        return np.asarray(tx, float), np.asarray(ty, float)

    return convert


def _forward(lon0: float, lat0: float, radius: float) -> Callable[[np.ndarray, np.ndarray], Arrays]:
    """Lon / lat in degrees to the spherical azimuthal equidistant projection centered on *lon0*, *lat0*."""
    phi0, lam0 = math.radians(lat0), math.radians(lon0)
    sin0, cos0 = math.sin(phi0), math.cos(phi0)

    def forward(lon: np.ndarray, lat: np.ndarray) -> Arrays:
        phi, dlam = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float)) - lam0
        cos_c = np.clip(sin0 * np.sin(phi) + cos0 * np.cos(phi) * np.cos(dlam), -1.0, 1.0)
        c = np.arccos(cos_c)
        sin_c = np.sin(c)
        k = np.divide(c, sin_c, out=np.ones_like(c), where=sin_c > 1e-12)
        x = radius * k * np.cos(phi) * np.sin(dlam)
        y = radius * k * (cos0 * np.sin(phi) - sin0 * np.cos(phi) * np.cos(dlam))
        return x, y

    return forward


def _inverse(lon0: float, lat0: float, radius: float) -> Callable[[np.ndarray, np.ndarray], Arrays]:
    """The local projection centered on *lon0*, *lat0* back to lon / lat in degrees."""
    phi0 = math.radians(lat0)
    sin0, cos0 = math.sin(phi0), math.cos(phi0)

    def inverse(x: np.ndarray, y: np.ndarray) -> Arrays:
        x, y = np.asarray(x, float), np.asarray(y, float)
        rho = np.hypot(x, y)
        c = rho / radius
        sin_c, cos_c = np.sin(c), np.cos(c)
        ratio = np.divide(y * sin_c, rho, out=np.zeros_like(rho), where=rho > 0)
        lat = np.arcsin(np.clip(cos_c * sin0 + ratio * cos0, -1.0, 1.0))
        lon = lon0 + np.degrees(np.arctan2(x * sin_c, rho * cos0 * cos_c - y * sin0 * sin_c))
        return (lon + 180.0) % 360.0 - 180.0, np.degrees(lat)

    return inverse


@functools.lru_cache(maxsize=64)
def _pyproj_crs(crs: str, required: bool) -> Any:
    """The pyproj CRS of *crs*; None when pyproj is missing and not *required*."""
    try:
        from pyproj import CRS
    except ImportError as error:
        if not required:
            return None
        from ..._internal._platform import missing

        raise missing("pyproj", f"a map in {crs}") from error
    return CRS.from_user_input(crs)
