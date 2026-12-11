# Charts

`svg.charts` draws bar, line, area, scatter, histogram, pie and donut charts as ordinary SVG: rectangles,
paths and real `<text>`, so labels stay selectable and every exporter sees shapes. Each chart is a
[component](components.md): set a parameter and it draws again, save it and the file opens as the chart.

```python
import svgwriter as svg

chart = svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9, "Q4": 15}, values=True, y_label="Orders")
doc = svg.Document(380, 240)
doc.add(chart).translate(10, 10)
doc.save("orders.svg")

chart.data = {"Q1": 14, "Q2": 11, "Q3": 16, "Q4": 19}   # drawn again with the new numbers
```

## The kinds

| Chart | Draws |
| --- | --- |
| `Bar(data, horizontal=False, stacked=False)` | bars on a zero baseline; several series side by side or stacked |
| `Line(data, x=None, markers=False)` | one line per series, over categories or numeric `x`; NaN breaks a line |
| `Area(data, stacked=False)` | lines with the space under them filled |
| `Scatter(x, y, size=None, color=None)` | dots, sized and coloured by values if you like |
| `Histogram(data, bins=10, density=False)` | counts in equal bins (or your own edges) |
| `Pie(data, hole=0)`, `Donut(data, caption=None)` | slices clockwise from the top, named around the outside |

Every chart takes `width=` and `height=` (360 by 220 by default) for the whole picture, labels included.
Charts with axes take `x_label=`, `y_label=`, `ticks=` (about how many value ticks), `log=True` and
`format=` (a format spec such as `",.0f"` or a template such as `"{:.0%}"`); `values=True` writes the value
on each bar, point or slice.

```python
import numpy as np
import svgwriter as svg

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
visits = {"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]}
rng = np.random.default_rng(0)

charts = [
    svg.charts.Bar(visits, labels=months, stacked=True),
    svg.charts.Line(visits, labels=months, markers=True),
    svg.charts.Area(visits, labels=months, stacked=True),
    svg.charts.Scatter(rng.normal(size=300), rng.normal(size=300), color=rng.random(300)),
    svg.charts.Histogram(rng.normal(170, 8, 2000), bins=20, x_label="cm"),
    svg.charts.Donut({"Done": 7, "Open": 3}, caption="70%"),
]
board = svg.Grid(*charts, columns=3, gap=16)
doc = svg.Document(1130, 490)
doc.add(board).translate(10, 10)
```

## Data

Charts read the shapes data usually comes in:

- a list or 1-D numpy array: one series over categories 1, 2, 3, or the `labels=` you give;
- a dict of numbers: categories to values (`{"Q1": 12, "Q2": 18}`);
- a dict of lists: series names to values (`{"north": [...], "south": [...]}`);
- a 2-D array or a list of lists: one series per row;
- a pandas Series (one series over its index) or DataFrame (one series per column over its index).

pandas is not needed by svgwriter; when you pass pandas objects the chart keeps them as plain lists, with the
index as `labels`, so saved files open without pandas.

```python
import importlib.util

import svgwriter as svg

if importlib.util.find_spec("pandas"):
    import pandas as pd

    sales = pd.DataFrame({"north": [4, 7, 5], "south": [6, 3, 8]}, index=["Q1", "Q2", "Q3"])
    chart = svg.charts.Bar(sales)
    print(chart.labels, chart.series_names())   # ['Q1', 'Q2', 'Q3'] ['north', 'south']
```

## Axes and ticks

Value axes put ticks on nice numbers: steps of 1, 2, 2.5 or 5 times a power of ten, about `ticks=` of them,
with the ends rounded out to a tick. Bar and area charts always include zero; big numbers are written short
(`25k`, `1.5M`). A log axis puts ticks on powers of ten. Category labels too wide to sit side by side
slant, and the plot makes room for them.

`svg.charts.Axis` draws an axis on its own, for diagrams of your own:

```python
import svgwriter as svg

axis = svg.charts.Axis((0, 87), size=240, label="Count")
print([label.text_content for label in axis.find_all("text")][:3])   # ['0', '20', '40']
log = svg.charts.Axis((1, 5000), log=True, side="left", size=160)
```

## Legends, titles and layouts

A chart has a plain size, so it lines up in stacks and grids. `chart.legend()` returns a legend with the
chart's series names in the same colours, and `svg.charts.Title` a title with an optional subtitle:

```python
import svgwriter as svg

line = svg.charts.Line({"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]},
                       labels=["Jan", "Feb", "Mar", "Apr", "May", "Jun"])
board = svg.VStack(svg.charts.Title("Visits", subtitle="Web and app, 2026"),
                   svg.HStack(line, line.legend(), gap=12, align="center"), gap=10)
doc = svg.Document(500, 300)
doc.add(board).translate(16, 16)
```

`legend(direction="horizontal")` puts the entries in a row; a pie's legend names its slices.

## Editing a chart

A chart stays live while you change it two ways. Its **parameters** (`chart.data`, `chart.y_label`,
`chart.colors`...) draw it again. Its **parts**, `chart.parts.x_axis`, `chart.parts.y_axis` and
`chart.parts.series` (a pie has only `series`), take any element edit, and the edit is re-applied after every
redraw and saved with the file:

```python
chart = svg.charts.Bar([4, 7, 5], labels=["a", "b", "c"])
chart.parts.y_axis.opacity = 0.4        # a quieter axis
chart.parts.series.translate(0, -2)
chart.data = [6, 3, 8]                  # redrawn; both edits stay
chart.parts.reset()                     # back as drawn
```

Other changes (`del chart[0]`, adding a child, editing a child by position) are undone by the next redraw
and save the chart as plain SVG. To edit freely, take a plain copy, which no longer redraws:

```python
flat = chart.plain()
del flat[0]                             # gone for good: flat is ordinary elements
```

## Colours, themes and highlight

Marks and text take theme roles, so the document's theme decides how they look and changing it restyles
the chart:

| Role | Used for |
| --- | --- |
| `chart.series.1` ... `chart.series.8` | bar, area, dot and slice fills (palette entries `series_1` ... `series_8`) |
| `chart.line.1` ... `chart.line.8` | line strokes |
| `chart.axis`, `chart.grid` | baselines and grid lines |
| `chart.tick`, `chart.label`, `chart.value`, `chart.inside`, `chart.legend` | tick labels, axis titles, values, values inside slices (`on_primary`), legend names |
| `chart.title`, `chart.subtitle` | `Title` lines |
| `chart.highlight`, `chart.dim`, `chart.line.highlight`, `chart.line.dim` | `highlight=` |

The series colours follow the palette: `primary`, `secondary`, `accent`, `error`, `success`, `warning`,
then lighter `primary` and `secondary`. `highlight=` shows one bar, slice or series (by index or name) in
the accent colour and greys the rest; `colors=` sets your own series colours instead of the theme's.

```python
import svgwriter as svg

doc = svg.Document(380, 240)
doc.rect(0, 0, 380, 240).as_role("background")
doc.add(svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9}, highlight="Q2", values=True)).translate(10, 10)
doc.theme = svg.themes.get("dark")      # the same chart, dark
```

## Many points

Scatter dots are one [batch](batches.md) of numpy columns, and so are bars and line markers from 64 per
series, so ten thousand points build in about 25 ms and write in about a third of a second:

```python
import numpy as np
import svgwriter as svg

rng = np.random.default_rng(0)
x, y = rng.normal(size=(2, 10_000))
chart = svg.charts.Scatter(x, y, color=np.hypot(x, y), colormap="plasma")
```

## Exporting

Charts are plain shapes and text, so they export like any drawing: `doc.save("chart.png")`,
`"chart.pdf"`, `"chart.pptx"` and every other [format](export.md), with the theme's colours applied.
