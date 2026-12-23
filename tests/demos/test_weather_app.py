"""The weather app demo's map agrees with its data: the ground has each town's temperature, labels stay on screen."""

from __future__ import annotations

import csv
import importlib
import sys
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg

DEMO = Path(__file__).resolve().parents[2] / "demos" / "weather-app"
DATA = DEMO / "assets" / "data"
SLUGS = [row["slug"] for row in csv.DictReader((DATA / "places.csv").open(encoding="utf-8"))]


def rows(path: str) -> list[dict[str, str]]:
    with (DATA / f"{path}.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


@pytest.fixture
def parts(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(DEMO))
    monkeypatch.delitem(sys.modules, "components", raising=False)
    yield importlib.import_module("components")
    for name in [name for name in sys.modules if name == "components" or name.startswith("components.")]:
        monkeypatch.delitem(sys.modules, name, raising=False)


@pytest.mark.parametrize("slug", SLUGS)
def test_the_ground_has_each_towns_temperature_at_the_town(parts, slug: str) -> None:
    temperatures = importlib.import_module("components.terrain").temperatures

    info = next(row for row in rows("places") if row["slug"] == slug)
    towns = rows(f"{slug}/towns")
    for town in towns:
        field = temperatures(np.array(float(town["x"])), np.array(float(town["z"])), towns, place=slug,
                             shore=float(info["shore"]), lapse=float(info["lapse"]))
        assert float(field) == pytest.approx(float(town["temperature"]), abs=0.5), town["town"]


@pytest.mark.parametrize("slug", SLUGS)
def test_radar_labels_stay_inside_the_screen(parts, slug: str) -> None:
    info = next(row for row in rows("places") if row["slug"] == slug)
    content, _ = parts.radar(info, rows(f"{slug}/towns"), rows(f"{slug}/roads"), rows(f"{slug}/cells"))
    width, _ = parts.SCREEN
    tags = [child for child in content.children if isinstance(child, svg.Overlay)]
    assert len(tags) >= len(rows(f"{slug}/towns"))
    for tag in tags:
        box = tag.bbox
        assert box is not None and box.x >= 10 and box.x + box.width <= width - 10
