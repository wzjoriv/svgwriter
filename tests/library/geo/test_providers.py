"""Map data providers: the registry, ``vs.geo.fetch``, the disk cache and the shipped Lawrence seed, offline."""

from __future__ import annotations

import socket

import numpy as np
import pytest

import vecscript as vs

pytest.importorskip("geopandas")
pytest.importorskip("networkx")

LAWRENCE = {"query": "Lawrence, Massachusetts", "dist": 400, "network": "walk"}
"""The request vecscript ships the data of."""


@pytest.fixture
def offline(monkeypatch):
    """No network: any socket connection fails the test."""

    def refuse(*args, **kwargs):
        raise AssertionError("the network was used")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


def test_the_shipped_seed_maps_lawrence_offline(offline) -> None:
    town = vs.geo.place(**LAWRENCE, width=400)
    assert list(town.layers) == ["Background", "Land use", "Water", "Roads", "Buildings", "Furniture"]
    assert town.attribution == "\u00a9 OpenStreetMap contributors"
    lon, lat = town.from_page((200, 200))
    assert lon == pytest.approx(-71.16, abs=0.01) and lat == pytest.approx(42.70, abs=0.01)


def test_fetch_gives_osmnx_shaped_data(offline) -> None:
    town = vs.geo.fetch(**LAWRENCE)
    graph = town.streets
    assert graph is not None and graph.graph["crs"] == "EPSG:4326" and graph.is_multigraph()
    assert len(graph) > 100 and all("x" in data and "y" in data for _, data in graph.nodes(data=True))
    edges = [data for _, _, data in graph.edges(data=True)]
    assert all("highway" in data and data["length"] > 0 for data in edges)
    assert any("geometry" in data for data in edges) and any("name" in data for data in edges)
    for name in ("water", "green", "buildings"):
        frame = getattr(town, name)
        assert frame is not None and len(frame) and str(frame.crs) == "EPSG:4326"
        assert frame.attrs["attribution"] == town.attribution
    assert town.water is not None and "Merrimack River" in set(town.water["name"].dropna())
    assert len(list(town)) == 4


def test_fetch_returns_new_objects_each_time(offline) -> None:
    first, second = vs.geo.fetch(**LAWRENCE), vs.geo.fetch(**LAWRENCE)
    assert first.buildings is not None
    assert first.streets is not second.streets and first.buildings is not second.buildings
    first.buildings.loc[first.buildings.index[0], "name"] = "Changed"
    fresh = vs.geo.fetch(**LAWRENCE).buildings
    assert fresh is not None and fresh["name"].iloc[0] != "Changed"


def test_the_shipped_data_is_small() -> None:
    from vecscript.library.geo._providers import SEED_DIR

    assert sum(path.stat().st_size for path in SEED_DIR.rglob("*.json")) < 1_000_000


def test_a_walk_along_lawrence_streets_follows_them(offline) -> None:
    town = vs.geo.fetch(**LAWRENCE)
    m = vs.geo.Map(*town, width=400)
    assert town.buildings is not None
    hall = town.buildings[town.buildings["name"] == "Lawrence City Hall"].geometry.iloc[0].centroid
    library = town.buildings[town.buildings["name"] == "Lawrence Public Library"].geometry.iloc[0].centroid
    walk = m.route([(hall.x, hall.y), (library.x, library.y)], along=True)
    line = np.asarray(walk[-1].points, dtype=float)
    assert len(line) > 2
    straight = np.hypot(*(line[-1] - line[0]))
    assert np.hypot(*np.diff(line, axis=0).T).sum() > straight


def test_a_provider_registers_and_credits_its_maps(offline, map_cache) -> None:
    from shapely.geometry import box

    gpd = pytest.importorskip("geopandas")

    class Survey(vs.geo.MapProvider):
        name = "test_survey"
        attribution = "\u00a9 City survey"
        downloads = 0

        def download(self, query, *, dist, layers, network):
            Survey.downloads += 1
            houses = gpd.GeoDataFrame({"building": ["yes"]}, geometry=[box(0, 0, 0.001, 0.001)], crs="EPSG:4326")
            return vs.geo.MapData((0, 0, 0.001, 0.001), buildings=houses)

    vs.registry.map_provider.register(Survey, name="test_survey")
    try:
        assert "test_survey" in vs.geo.providers
        m = vs.geo.place("Town Hall", dist=50, provider="test_survey")
        assert m.attribution == "\u00a9 City survey" and "Buildings" in m.layers
        vs.geo.place("Town Hall", dist=50, provider="test_survey")
        assert Survey.downloads == 1 and list((map_cache / "test_survey").glob("*.json"))
    finally:
        vs.registry.map_provider.unregister("test_survey")


def test_an_unknown_provider_is_named() -> None:
    with pytest.raises(LookupError, match="nowhere"):
        vs.geo.fetch("Lawrence, Massachusetts", dist=400, provider="nowhere")


def test_find_gives_a_point_on_the_named_feature(offline) -> None:
    from shapely.geometry import Point

    town = vs.geo.fetch(**LAWRENCE)
    assert town.buildings is not None and town.water is not None
    hall = town.buildings[town.buildings["name"] == "Lawrence City Hall"].geometry.iloc[0]
    assert hall.contains(Point(town.find("Lawrence City Hall")))
    assert town.find("lawrence city hall") == town.find("City Hall") == town.find("Lawrence City Hall")
    canal = town.water[town.water["name"] == "North Canal"].geometry.union_all()
    assert canal.distance(Point(town.find("North Canal"))) < 1e-9


def test_find_reads_street_names(offline) -> None:
    town = vs.geo.fetch(**LAWRENCE)
    assert town.streets is not None
    named = {str(data["name"]) for _, _, data in town.streets.edges(data=True)
             if isinstance(data.get("name"), str)}
    street = sorted(named)[0]
    lon, lat = town.find(street)
    west, south, east, north = town.bounds
    assert west - 0.01 < lon < east + 0.01 and south - 0.01 < lat < north + 0.01


def test_find_suggests_close_names_and_names_ambiguous_parts(offline) -> None:
    town = vs.geo.fetch(**LAWRENCE)
    with pytest.raises(vs.errors.UnknownNameError, match="did you mean 'Lawrence City Hall'"):
        town.find("Lawrense City Hall")
    with pytest.raises(vs.errors.UnknownNameError, match="several names"):
        town.find("Pacific Mills")
