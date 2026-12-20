"""The planet table: ``assets/data/planets.csv`` read into rows."""

import csv
from pathlib import Path
from typing import NamedTuple

import svgwriter as svg


class Planet(NamedTuple):
    """A planet: its name, mean distance from the Sun in AU, color and drawn radius (not to scale)."""

    name: str
    au: float
    color: str
    radius: float


def read_planets(path: Path | None = None) -> list[Planet]:
    """Every planet in *path* (default the project's ``assets/data/planets.csv``), nearest first."""
    path = path or svg.Project.current().asset("data", "planets.csv")
    with path.open(encoding="utf-8") as file:
        return [Planet(row["name"], float(row["au"]), row["color"], float(row["radius"]))
                for row in csv.DictReader(file)]
