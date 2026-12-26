"""``vs.geo.place``: a map of a place from a provider, with a stand-in osmnx (no network) and from the cache."""

from __future__ import annotations

import sys
import types

import pytest

import vecscript as vs

from .conftest import LAT, LON


@pytest.fixture
def fake_osmnx(monkeypatch, streets, buildings, nature):
    """A stand-in osmnx module serving the synthetic town, recording each request."""
    pd = pytest.importorskip("pandas")
    gpd = pytest.importorskip("geopandas")
    calls: list[tuple] = []
    module = types.ModuleType("osmnx")

    def geocode(query):
        calls.append(("geocode", query))
        return LAT, LON

    def graph_from_point(point, dist, network_type, retain_all, truncate_by_edge):
        calls.append(("graph", point, dist, network_type))
        return streets

    def features_from_point(point, tags, dist):
        calls.append(("features", tuple(sorted(tags)), dist))
        return gpd.GeoDataFrame(pd.concat([nature, buildings.reset_index(drop=True)], ignore_index=True),
                                crs="EPSG:4326")

    module.__dict__.update(geocode=geocode, graph_from_point=graph_from_point, features_from_point=features_from_point)
    monkeypatch.setitem(sys.modules, "osmnx", module)
    return calls


def test_place_fetches_the_streets_and_the_features_and_credits_osm(fake_osmnx) -> None:
    town = vs.geo.place("Heidelberg, Germany", dist=300, width=300)
    assert fake_osmnx[0] == ("geocode", "Heidelberg, Germany")
    assert ("graph", (LAT, LON), 300, "all") in fake_osmnx
    assert [call[0] for call in fake_osmnx].count("features") == 1
    assert list(town.layers) == ["Background", "Land use", "Water", "Roads", "Buildings", "Furniture"]
    assert town.to_page((LON, LAT)) == vs.Point(150, 150)
    assert town.attribution == "\u00a9 OpenStreetMap contributors"


def test_place_reads_the_cache_the_second_time(fake_osmnx, map_cache) -> None:
    first = vs.geo.place("Heidelberg, Germany", dist=300, width=300)
    calls = len(fake_osmnx)
    again = vs.geo.place("  heidelberg,   GERMANY ", dist=300, width=300)
    assert len(fake_osmnx) == calls and list(map_cache.rglob("*.json"))
    assert list(again.layers) == list(first.layers)
    vs.geo.place("Heidelberg, Germany", dist=300, cache=False)
    assert len(fake_osmnx) > calls


def test_place_takes_a_point_and_chosen_layers(fake_osmnx) -> None:
    town = vs.geo.place((LON, LAT), dist=200, layers=["streets"], network="walk")
    assert fake_osmnx == [("graph", (LAT, LON), 200, "walk")]
    assert list(town.layers) == ["Background", "Roads", "Furniture"]
    with pytest.raises(ValueError, match="dist"):
        vs.geo.place((LON, LAT))
    with pytest.raises(ValueError, match="unknown place layer"):
        vs.geo.place("x", dist=1, layers=["rivers"])  # type: ignore[list-item]


def test_place_says_how_to_install_osmnx(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "osmnx", None)
    with pytest.raises(ImportError, match=r"vecscript\[geo\]"):
        vs.geo.place("Heidelberg, Germany", dist=100)
