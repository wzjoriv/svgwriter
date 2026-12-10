"""
Charts drawn as editable SVG: bar, line, area, scatter, histogram, pie and donut, with axes, legends and titles.

Every chart is a component (:class:`svgwriter.Component`): setting a parameter (``chart.data = new``) draws it
again, and a saved file opens as the chart. Colours, text and grid lines come from theme roles
(``chart.series.1`` ... ``chart.series.8``, ``chart.axis``, ``chart.grid``, ``chart.tick``), so
``doc.theme = svg.themes.get("dark")`` restyles a chart. Charts take a plain ``width`` and ``height`` and
compose with the layouts::

    svg.VStack(svg.charts.Title("Sales"), svg.HStack(chart, chart.legend()))

Examples
--------
>>> import svgwriter as svg
>>> chart = svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9})
>>> sorted(svg.components.list("charts"))[:3]
['charts.area', 'charts.axis', 'charts.bar']
"""

from __future__ import annotations

from ..._internal._component import COMPONENTS, describe_component
from ._charts import Area, Bar, Donut, Histogram, Line, Pie, Scatter
from ._parts import Axis, Legend, Title
from ._plot import Chart

__all__ = ["Area", "Axis", "Bar", "Chart", "Donut", "Histogram", "Legend", "Line", "Pie", "Scatter", "Title"]

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
for _cls, _example in (
        (Bar, {"data": {"North": [4, 7, 5], "South": [6, 3, 8]}, "labels": ["Q1", "Q2", "Q3"], "width": 220,
               "height": 140}),
        (Line, {"data": {"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]}, "labels": _MONTHS, "width": 220,
                "height": 140, "markers": True}),
        (Area, {"data": {"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]}, "labels": _MONTHS, "width": 220,
                "height": 140, "stacked": True}),
        (Scatter, {"x": [1, 2, 3, 4, 5, 6, 7], "y": [2, 4, 3, 6, 5, 8, 7], "size": [1, 4, 2, 6, 3, 8, 5],
                   "width": 220, "height": 140}),
        (Histogram, {"data": [1, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 6, 6, 7], "bins": 7, "width": 220,
                     "height": 140}),
        (Pie, {"data": {"Rent": 12, "Food": 5, "Travel": 3}, "width": 220, "height": 140}),
        (Donut, {"data": {"Done": 7, "Open": 3}, "width": 220, "height": 140, "caption": "70%"}),
        (Axis, {"domain": (0, 100), "size": 200}),
        (Legend, {"names": ["North", "South", "East"]}),
        (Title, {"title": "Revenue", "subtitle": "2026, by quarter"})):
    describe_component(_cls, category="charts", example=_example)
COMPONENTS.seal()


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
