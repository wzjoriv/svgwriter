"""The morning's plan: a grid of times and activities, read from ``assets/data/schedule.csv``."""

import csv

import svgwriter as svg


def schedule(width: float, *, family: svg.Typeface, gap: float) -> svg.Grid:
    """One row per step, *width* mm wide: the time in bold, then what happens."""
    with svg.Project.current().asset("data/schedule.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    cells = []
    for row in rows:
        cells += [svg.text(row["time"], font_family=family, font_weight="bold").as_role("text"),
                  svg.text(row["activity"], font_family=family).as_role("text")]
    return svg.Grid(*cells, columns=["auto", "1fr"], gap=(8, gap), width=width, align="start")
