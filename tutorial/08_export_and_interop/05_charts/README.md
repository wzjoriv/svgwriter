# Charts and graphs

You will build: a small dashboard of native charts with a title and a legend, restyled with a dark theme
(edited through the charts' parameters and named parts), a network graph, and a matplotlib figure dropped
into a drawing.

Run it from this folder with ``python charts.py``, or open ``charts.ipynb``. The networkx and matplotlib
cells are skipped when those packages are not installed.

```python
import importlib.util

import numpy as np

import svgwriter as svg
```

`svg.charts` draws charts as plain shapes and real text. A bar chart takes a dict of categories to values;
`values=True` writes each bar's value and `highlight=` picks one bar out in the theme's accent colour.

```python
sales = {"Q1": 12, "Q2": 18, "Q3": 9, "Q4": 15}
bars = svg.charts.Bar(sales, values=True, highlight="Q2", y_label="Orders", width=320, height=200)
bars
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="313"></p>

A chart is a component: setting a parameter draws it again. Here new numbers arrive.

```python
bars.data = {"Q1": 14, "Q2": 11, "Q3": 16, "Q4": 19}
bars.highlight = "Q4"
bars
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="313"></p>

Its pieces are named parts: `x_axis`, `y_axis` and `series`. Edit one like any element and the edit stays
through every redraw, and in the saved file. Here the value axis fades back and new numbers arrive again.

```python
bars.parts.y_axis.opacity = 0.45
bars.data = {"Q1": 10, "Q2": 15, "Q3": 13, "Q4": 21}
print(list(bars.parts), bars.parts.y_axis.opacity)
bars
```

```text
['x_axis', 'y_axis', 'series'] 0.45
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="313"></p>

Anything else, like deleting a child, would be undone by the next redraw. For free edits take a plain
copy: ordinary shapes that no longer redraw.

```python
flat = bars.plain()
del flat[0]              # the axis labels along the bottom, gone for good
flat
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="313"></p>

A dict of lists is several series. A line chart over months, with a legend that uses the same colours,
and a title, put together with the layouts.

```python
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
visits = {"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]}
line = svg.charts.Line(visits, labels=months, markers=True, width=320, height=200)
rng = np.random.default_rng(0)
spread = svg.charts.Scatter(rng.normal(50, 15, 400), rng.normal(20, 6, 400), color=rng.random(400),
                            x_label="Height", y_label="Weight", width=320, height=200)
board = svg.VStack(
    svg.charts.Title("Shop dashboard", subtitle="Orders, visits and customers, 2026"),
    svg.HStack(bars, svg.HStack(line, line.legend(), gap=8, align="center"), spread, gap=24),
    gap=12,
)
doc = svg.Document()
doc.add(svg.Box(board, padding=(16, 20), fill="background"))
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>

Colours come from the document's theme, so one line switches the whole board to dark.

```python
doc.theme = svg.themes.get("dark")
doc
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="480"></p>

Charts with axes are also layers: `svg.charts.Plot` draws several on one pair of axes. Here daily orders
as dots, their average over the last seven days as a line, and a `Rule` marking the target. The layers stay
themselves: when a correction adds four orders a day, give the line its new numbers and the whole plot,
axes included, follows.

```python
days = np.arange(1, 29)
orders = 40 + days * 1.5 + rng.normal(0, 6, days.size)
weekly = np.convolve(orders, np.ones(7) / 7, mode="valid")
trend = svg.charts.Line({"7-day average": weekly}, x=days[6:], x_label="Day", y_label="Orders")
plot = svg.charts.Plot(svg.charts.Scatter(days, orders, name="daily"), trend,
                       svg.charts.Rule(y=70, label="target"), width=420, height=240)
trend.data = {"7-day average": weekly + 4}
svg.HStack(plot, plot.legend(), gap=8, align="center")
```

<p align="center"><img src="outputs/15-1.svg" alt="Output of cell 15" width="480"></p>

A networkx graph is drawn as circles, lines and labels; a node's `fill` attribute colours it.

```python
graph_doc = svg.Document(260, 190)
if importlib.util.find_spec("networkx") is not None:
    import networkx as nx

    graph = nx.Graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e")])
    graph.nodes["c"]["fill"] = "#f59e0b"
    drawn = graph_doc.add(graph)
    drawn.scale(min(220 / drawn.bbox.width, 150 / drawn.bbox.height)).place(130, 95)
graph_doc
```

<p align="center"><img src="outputs/17-1.svg" alt="Output of cell 17" width="260"></p>

A matplotlib figure still goes straight into `add`, and becomes shapes and text like the rest of the
drawing: handy for a plot type `svg.charts` does not draw.

```python
figure_doc = svg.Document(300, 220)
if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3, 2.2), layout="constrained")
    ax.contourf(*np.meshgrid(np.linspace(-2, 2, 40), np.linspace(-2, 2, 40)),
                np.exp(-np.add.outer(np.linspace(-2, 2, 40) ** 2, np.linspace(-2, 2, 40) ** 2)))
    figure_doc.add(fig)
    plt.close(fig)
figure_doc
```

<p align="center"><img src="outputs/19-1.svg" alt="Output of cell 19" width="300"></p>

Save them. Next: [8.6 Maps](../06_maps/) draws places from map data.

```python
doc.save("05_dashboard.svg")
graph_doc.save("05_graph.svg")
figure_doc.save("05_matplotlib.svg")
```

```text
WindowsPath('05_matplotlib.svg')
```
