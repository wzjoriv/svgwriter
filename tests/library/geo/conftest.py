"""Synthetic map data: an osmnx-style street graph and small GeoDataFrames around one point, never downloaded."""

from __future__ import annotations

import math

import pytest

LON, LAT = 8.69, 49.41
"""The middle of the synthetic town."""
METERS_PER_DEGREE = 6371008.8 * math.pi / 180


def lonlat(east: float, north: float) -> tuple[float, float]:
    """The point *east* and *north* meters from the town's middle (small offsets, spherical)."""
    return LON + east / (METERS_PER_DEGREE * math.cos(math.radians(LAT))), LAT + north / METERS_PER_DEGREE


@pytest.fixture
def streets():
    """Four streets meeting in the middle: a two-way primary road, a residential street, a footway, a service lane."""
    nx = pytest.importorskip("networkx")
    graph = nx.MultiDiGraph(crs="EPSG:4326", created_with="OSMnx 2.0.1")
    for node, (east, north) in {1: (-200, 0), 2: (0, 0), 3: (200, 0), 4: (0, 200), 5: (0, -200)}.items():
        lon, lat = lonlat(east, north)
        graph.add_node(node, x=lon, y=lat)
    for u, v in ((1, 2), (2, 1), (2, 3), (3, 2)):
        graph.add_edge(u, v, 0, highway="primary", name="High Street")
    graph.add_edge(2, 4, 0, highway="residential", width="9 m")
    graph.add_edge(2, 5, 0, highway=["footway", "path"])
    graph.add_edge(4, 3, 0, highway="service")
    return graph


@pytest.fixture
def buildings():
    """Two buildings, one named, as a GeoDataFrame in lon / lat with osmnx's index."""
    gpd = pytest.importorskip("geopandas")
    pd = pytest.importorskip("pandas")
    from shapely.geometry import box

    def footprint(east: float, north: float, size: float):
        (w, s), (e, n) = lonlat(east, north), lonlat(east + size, north + size)
        return box(w, s, e, n)

    index = pd.MultiIndex.from_tuples([("way", 1), ("way", 2)], names=["element", "id"])
    return gpd.GeoDataFrame({"building": ["yes", "church"], "name": [None, "St. Mary"], "height": [9.0, 30.0],
                             "geometry": [footprint(20, 20, 30), footprint(-80, 30, 40)]}, index=index,
                            crs="EPSG:4326")


@pytest.fixture
def nature():
    """A pond, a river and a park, in lon / lat."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import LineString, Polygon

    pond = Polygon([lonlat(60, -150), lonlat(150, -150), lonlat(150, -60), lonlat(60, -60)])
    river = LineString([lonlat(-250, 120), lonlat(0, 150), lonlat(250, 110)])
    park = Polygon([lonlat(40, -170), lonlat(170, -170), lonlat(170, -40), lonlat(40, -40)])
    return gpd.GeoDataFrame({"natural": ["water", None, None], "waterway": [None, "river", None],
                             "leisure": [None, None, "park"], "name": ["Mill Pond", "Mill Brook", "Town Park"],
                             "geometry": [pond, river, park]}, crs="EPSG:4326")


@pytest.fixture(autouse=True)
def map_cache(tmp_path, monkeypatch):
    """The map data cache in a temporary folder, so tests never touch the user's cache; the shipped seeds stay."""
    from vecscript.library.geo import _map_cache

    folder = tmp_path / "map-cache"
    monkeypatch.setattr(_map_cache, "cache_path", lambda provider, key: folder / provider / f"{key}.json")
    return folder
