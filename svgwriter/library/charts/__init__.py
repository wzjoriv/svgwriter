"""
Charts drawn as editable SVG: bar, line, area, scatter, histogram, pie and donut, with axes, legends, color bars and titles;
layers of several kinds on shared axes (``Plot``), annotations and small multiples (``share``).

Every chart is a component (:func:`svgwriter.component`): setting a parameter (``chart.data = new``) draws it
again, and a saved file opens as the chart. Colors, text and grid lines come from theme roles
(``chart.series.1`` ... ``chart.series.8``, ``chart.axis``, ``chart.grid``, ``chart.tick``), so
``doc.theme = svg.themes.get("default").dark`` restyles a chart. Charts take a plain ``width`` and ``height`` and
compose with the layouts::

    svg.VStack(svg.charts.Title("Sales"), svg.HStack(chart, chart.legend()))

Examples
--------
>>> import svgwriter as svg
>>> chart = svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9})
>>> sorted(svg.components.list("charts"))[:3]
['charts.area', 'charts.axis', 'charts.band']
"""

from __future__ import annotations

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._component import describe_component as _describe_component
from ._charts import Area, Bar, Line
from ._layered import Plot, share
from ._notes import Annotation, Band, Note, Rule
from ._parts import Axis, ColorBar, Legend, Title
from ._pie import Donut, Pie
from ._plot import Chart, PlotLayer
from ._scatter import Histogram, Scatter

__all__ = ["Annotation", "Area", "Axis", "Band", "Bar", "Chart", "ColorBar", "Donut", "Histogram", "PlotLayer", "Legend", "Line",
           "Note", "Pie", "Plot", "Rule", "Scatter", "Title", "share"]

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
for _cls, _preview in (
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
        (Plot, lambda: Plot(Bar({"orders": [4, 7, 5, 8, 6, 9]}, labels=_MONTHS),
                            Line({"target": [5, 6, 6, 7, 7, 8]}, labels=_MONTHS, markers=True), width=220,
                            height=140)),
        (Rule, lambda: Plot(Line([3, 5, 4, 7, 6, 8], labels=_MONTHS), Rule(y=5, label="target"), width=220,
                            height=140)),
        (Band, lambda: Plot(Line([3, 5, 4, 7, 6, 8], labels=_MONTHS), Band(y=(4, 6), label="normal"), width=220,
                            height=140)),
        (Note, lambda: Plot(Line([3, 5, 4, 9, 6, 8], labels=_MONTHS), Note("peak", x="Apr", y=9), width=220,
                            height=140)),
        (Axis, {"domain": (0, 100), "size": 200}),
        (Legend, {"names": ["North", "South", "East"]}),
        (ColorBar, {"colormap": "viridis", "domain": (0, 100), "size": 180}),
        (Title, {"title": "Revenue", "subtitle": "2026, by quarter"})):
    _describe_component(_cls, category="charts", preview=_preview)
_COMPONENTS.seal()


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
