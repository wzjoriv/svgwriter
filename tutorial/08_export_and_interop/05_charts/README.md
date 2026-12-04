# Charts and graphs

You will build: a board mixing a matplotlib chart, a network graph and a numpy picture, and then a matplotlib
plot with an svgwriter badge drawn right onto its axes.

Run it from this folder with ``python charts.py``, or open ``charts.ipynb``. The matplotlib and networkx
cells are skipped when those packages are not installed.

```python
import importlib.util

import numpy as np

import svgwriter as svg
```

A board of three cells side by side. Each item is placed by its top-left corner.

```python
CELL_W, CELL_H = 260, 170
doc = svg.Document(3 * CELL_W, CELL_H)
doc.rect(0, 0, 3 * CELL_W, CELL_H, fill="#f8fafc")
HAS_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None


def cell(column: int) -> tuple[float, float]:
    """Top-left corner of a board cell, with a margin."""
    return column * CELL_W + 12, 12


doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="480"></p>

A matplotlib figure goes straight into `add`, and becomes shapes and text like the rest of the drawing.

```python
if HAS_MATPLOTLIB:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(2.5, 1.9))
    x = np.linspace(0, 2 * np.pi, 60)
    ax.plot(x, np.sin(x), color="#7c3aed")
    ax.fill_between(x, np.sin(x), alpha=0.2, color="#7c3aed")
    ax.set_title("matplotlib")
    doc.add(fig).place(*cell(0), at="top_left")
    plt.close(fig)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

A networkx graph is drawn as circles, lines and labels; a node's `fill` attribute colours it.
python-igraph and rustworkx graphs work the same way.

```python
if importlib.util.find_spec("networkx") is not None:
    import networkx as nx

    graph = nx.Graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e")])
    graph.nodes["c"]["fill"] = "#f59e0b"
    doc.add(graph).scale(0.45).place(*cell(1), at="top_left")
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

A plain numpy array becomes a picture: here a smooth ramp from dark to light.

```python
ramp = np.tile(np.linspace(0, 1, 64), (24, 1))
doc.add(ramp).scale(3.5).place(*cell(2), at="top_left")
doc
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="480"></p>

The other way round: `doc.draw_on(ax)` draws an svgwriter drawing onto matplotlib axes as real matplotlib
shapes and text. `extent=(left, right, bottom, top)` places it in the plot's own units, so here a badge
marks the peak of a curve.

```python
badge = svg.Document(120, 50)
badge.rect(0, 0, 120, 50, rx=10, fill="#0f766e", opacity=0.9)
badge.text("peak", x=60, y=33, font_size=22, fill="white", text_anchor="middle",
           font_family="Arial, Helvetica, sans-serif")

if HAS_MATPLOTLIB:
    fig, ax = plt.subplots(figsize=(5, 3))
    x = np.linspace(0, 10, 200)
    ax.plot(x, np.exp(-((x - 4) ** 2) / 2), color="#0f766e")
    badge.draw_on(ax, extent=(4.6, 6.6, 0.8, 1.05))
    ax.set_ylim(0, 1.1)
    plotted = svg.Document.from_object(fig)
    plt.close(fig)
else:
    plotted = badge
plotted
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>

Save both. Next: [8.6 Maps](../06_maps/) draws places from map data.

```python
doc.save("05_charts.svg")
plotted.save("05_badge_on_plot.svg")
```
