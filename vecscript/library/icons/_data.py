"""
The data icons: a database, tables, the kinds of chart and trends.
"""

from __future__ import annotations

import math

from ...model.elements import Element
from ._draw import dots, outline, shape, solid
from ._geometry import Arc, box, path_data
from ._registry import ICONS

__all__: list[str] = []

AXES = "M3.5 3.5V20.5H20.5"
"""A chart's two axes, meeting at the lower left."""


@ICONS.register(name="data.database")
def database(*, filled: bool = False) -> dict[str, Element]:
    """A stack of disks: a database."""
    rims = "M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"
    if filled:
        return {"stack": solid("M4 6a8 3 0 0 1 16 0V18c0 1.66-3.58 3-8 3s-8-1.34-8-3Z", "M4 6c0 1.66 3.58 3 8 3s8-1.34 8-3" + rims)}
    return {"top": outline("M20 6a8 3 0 1 1-16 0a8 3 0 1 1 16 0Z"),
            "sides": outline("M4 6V18c0 1.66 3.58 3 8 3s8-1.34 8-3V6" + rims)}


@ICONS.register(name="data.table")
def table(*, filled: bool = False) -> dict[str, Element]:
    """A table with a header row and two columns."""
    frame, rules = box(3, 4, 18, 16, 2.5), "M3 9.5H21M3 14.75H21M10 9.5V20"
    if filled:
        return {"table": solid(frame, rules)}
    return {"frame": outline(frame), "rules": outline(rules)}


@ICONS.register(name="data.bar_chart")
def bar_chart() -> dict[str, Element]:
    """Three bars of different heights on two axes."""
    return {"axes": outline(AXES), "bars": outline("M8.5 16.5V12M13 16.5V7.5M17.5 16.5V10.5")}


@ICONS.register(name="data.line_chart")
def line_chart() -> dict[str, Element]:
    """A line rising and falling on two axes."""
    return {"axes": outline(AXES), "line": outline("M7.5 15L11 10.5L14 13.5L19.5 7.5")}


@ICONS.register(name="data.area_chart")
def area_chart(*, filled: bool = False) -> dict[str, Element]:
    """The area under a line, on two axes."""
    return {"axes": outline(AXES), "area": shape("M7.5 16.5V12.5L11 9L14 12L19.5 6.5V16.5Z", filled)}


@ICONS.register(name="data.scatter_chart")
def scatter_chart() -> dict[str, Element]:
    """Scattered points on two axes."""
    return {"axes": outline(AXES), "points": dots([(8.5, 15), (11.5, 10.5), (15, 13.5), (18, 7.5)], 1.75)}


@ICONS.register(name="data.pie_chart")
def pie_chart(*, filled: bool = False) -> dict[str, Element]:
    """A pie with one slice pulled out."""
    return {"pie": shape("M11 5a8 8 0 1 0 8 8H11Z", filled), "slice": shape("M13.5 3a7.5 7.5 0 0 1 7.5 7.5H13.5Z", filled)}


@ICONS.register(name="data.trending_up")
def trending_up() -> dict[str, Element]:
    """A zigzag line rising to an arrow."""
    return {"line": outline("M3 17L9 11L13 15L20.5 7.5"), "head": outline("M15 7H21V13")}


@ICONS.register(name="data.trending_down")
def trending_down() -> dict[str, Element]:
    """A zigzag line falling to an arrow."""
    return {"line": outline("M3 7L9 13L13 9L20.5 16.5"), "head": outline("M15 17H21V11")}


@ICONS.register(name="data.gauge")
def gauge() -> dict[str, Element]:
    """A dial with its needle."""
    dial = Arc(12, 14.5, 9, math.radians(150), math.radians(390))
    return {"dial": outline(path_data([dial])), "needle": outline("M12 14.5L16 10.5")}
