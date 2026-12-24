# Charts

`svg.charts` draws bar, line, area, scatter, histogram, pie and donut charts as ordinary SVG: rectangles,
paths and real `<text>`, so labels stay selectable and every exporter sees shapes. A `Plot` puts several
of them on shared axes, with a second value axis, reference lines and notes. Each chart is a
[component](components.md): set a parameter and it draws again, save it and the file opens as the chart.

```python
import svgwriter as svg

chart = svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9, "Q4": 15}, values=True, y_label="Orders")
doc = svg.Document(380, 240)
doc.add(chart).translate(10, 10)
doc.save("orders.svg")

chart.data = {"Q1": 14, "Q2": 11, "Q3": 16, "Q4": 19}   # drawn again with the new numbers
doc
```

## The kinds

| Chart | Draws |
| --- | --- |
| `Bar(data, direction="vertical", stacked=False)` | bars on a zero baseline; several series side by side or stacked |
| `Line(data, x=None, markers=False, curve="linear")` | one line per series, over categories or numeric `x`; NaN breaks a line; `curve="smooth"` curves it through the points |
| `Area(data, stacked=False, curve="linear")` | lines with the space under them filled |
| `Scatter(x, y, size=None, color=None)` | dots, sized and colored by values if you like; `name=` names the series for a legend |
| `Histogram(data, bins=10, density=False)` | counts in equal bins (or your own edges); `density=True` scales the bars to a density |
| `Pie(data, hole=0)`, `Donut(data, caption=None)` | slices clockwise from `start=` degrees (the top), named around the outside unless `names=False`; a donut's hole is the theme's `chart.donut.hole` (0.6) unless `hole=` sets it |
| `Plot(*layers, right=None)` | several of the charts above, plus `Rule`, `Band` and `Note`, on shared axes |

Every chart takes `width=` and `height=` (360 by 220 by default) for the whole picture, labels included.
Charts with axes take `x_label=`, `y_label=`, `ticks=` (about how many value ticks), `value_scale="log"` and
`format=` (a format spec such as `",.0f"` or a template such as `"{:.0%}"`); `values=True` writes the value
on each bar, point or slice. A scatter's axes are both value axes, so it takes `x_scale=`, `y_scale=`,
`x_format=` and `y_format=` instead. `direction="horizontal"` lays a bar chart on its side, which suits long
category names:

```python
import svgwriter as svg

langs = svg.charts.Bar({"Python": 51, "JavaScript": 62, "TypeScript": 38, "Rust": 13}, direction="horizontal",
                       values=True, height=160)
langs
```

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
doc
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
    chart.show()
```

## Axes and ticks

Value axes put ticks on nice numbers: steps of 1, 2, 2.5 or 5 times a power of ten, about `ticks=` of them,
with the ends rounded out to a tick. Bar and area charts always include zero; big numbers are written short
(`25k`, `1.5M`). A log axis puts ticks on powers of ten. Category labels too wide to sit side by side
slant, and the plot makes room for them; labels too close to read, level or slanted, are thinned to every
n-th category. `label_every=` sets the step yourself (`label_every=3` labels every third hour), on `Bar`,
`Line`, `Area`, a category `Scatter`, a `Plot` and `svg.charts.Axis`.

`svg.charts.Axis` draws an axis on its own, for diagrams of your own. It takes a `(low, high)` domain or a
list of category labels, a `size`, a `side` (`"bottom"`, `"left"`, `"top"` or `"right"`), `grid=` (the length
of grid lines across the plot), `baseline=False` to leave out the axis line and `nice=False` to keep the ends
exactly at the domain:

```python
import svgwriter as svg

axis = svg.charts.Axis((0, 87), size=240, label="Count")
print([label.text_content for label in axis.find_all("text")][:3])   # ['0', '20', '40']
log = svg.charts.Axis((1, 5000), scale="log", side="left", size=160)
svg.show(axis, log)
```

## Several kinds on one plot

`svg.charts.Plot` draws layers on one pair of axes: bars with a line over them, dots with a fitted line,
areas behind a line. Pass the charts you already know; the plot takes the union of their values on each
axis, draws the axes once and every layer on them in order (first at the bottom). Later layers take the
next theme colors, and `plot.legend()` shows each series with its own swatch:

```python
import numpy as np
import svgwriter as svg

rng = np.random.default_rng(0)
x = np.linspace(0, 10, 40)
y = 2 * x + 1 + rng.normal(0, 2, 40)

plot = svg.charts.Plot(
    svg.charts.Scatter(x, y, name="trials"),
    svg.charts.Line({"fit": 2 * x + 1}, x=x),
    x_label="Dose", y_label="Response",
)
doc = svg.Document(400, 270)
doc.add(svg.VStack(plot, plot.legend(direction="horizontal"), gap=6)).translate(10, 10)
doc
```

A layer's own size is not used. Its axis titles and formats are, unless the plot sets `x_label=`,
`y_label=`, `x_format=` or `y_format=`; `x_range=` and `y_range=` fix a value axis to `(low, high)`, and
`x_scale="log"` / `y_scale="log"` make it logarithmic. Category layers merge their labels in first-seen order, so bars
and a line over the same months share the bands; numeric and category layers can't share an axis. Setting
`plot.layers`, or any other parameter, draws the plot again. Its parts are `x_axis`, `y_axis`, `series`
(holding the layers) and, with a right axis, `right_axis`.

The layers are the plot's own children: inside a plot a layer holds only its marks on the shared axes,
and `layer.plot` is the plot. Changing a layer (`line.data = new`) draws the whole plot again, axes
included, and a saved file keeps each layer once. A layer belongs to one plot; a layer the plot no longer
lists draws on its own again, and `plot.clone()` copies the layers with it.

## A second value axis

`right=` puts layers (the layer itself, or its position) on a value axis at the right, for two measures
of different size over the same categories or times:

```python
import svgwriter as svg

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
orders = svg.charts.Bar({"orders": [420, 510, 480, 620, 590, 700]}, labels=months)
rate = svg.charts.Line({"conversion": [0.021, 0.024, 0.022, 0.03, 0.028, 0.033]}, labels=months,
                       markers=True)
plot = svg.charts.Plot(orders, rate, right=rate, y_label="Orders", right_label="Conversion",
                       right_format="{:.1%}")
plot
```

`right_range=` fixes its range as `y_range=` does on the left.

## Annotations

Three layers point things out: `Rule` is a dashed reference line at an `x=` or `y=` value, `Band` a shaded
`(low, high)` range, and `Note` text with an arrow to a data point. On a category axis they take a label
(`x="Mar"`). Their values join the axis ranges, so a target line above the data stays in view:

```python
import svgwriter as svg

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
plot = svg.charts.Plot(
    svg.charts.Band(y=(40, 60), label="normal"),
    svg.charts.Line({"visits": [38, 52, 47, 81, 58, 55]}, labels=months, markers=True),
    svg.charts.Rule(y=75, label="target"),
    svg.charts.Note("campaign", x="Apr", y=81, offset=(-50, -10)),
)
plot
```

`offset=` places a note's text relative to its point, in drawing units (above it by default);
`arrow=False` leaves the arrow out. Annotations draw only inside a plot and add no legend entries; their
lines, fills and text use the `chart.rule`, `chart.band`, `chart.arrow` and `chart.note` roles.

## Time axes

Give `Line` or `Scatter` datetimes as `x` (Python `date` or `datetime`, numpy `datetime64`, a pandas
`DatetimeIndex`) and the axis becomes a time axis, with ticks on whole seconds, minutes, hours, days,
months or years and labels to match (`x_format="%d %b"` sets your own `strftime` pattern). Ticks fall on
the calendar of the data's own wall clock: hourly data from 08:00 to 17:00 ticks at 08:00, 10:00 ... 16:00,
days at midnight, weeks on Mondays, months on the 1st. Times with a time zone keep their local time (08:00
in Paris stays 08:00). Times are kept as numpy `datetime64` arrays, so files save them; annotations take
datetimes too:

```python
import datetime as dt

import numpy as np
import svgwriter as svg

days = [dt.date(2026, 1, 5) + dt.timedelta(weeks=week) for week in range(20)]
price = 20 + np.cumsum(np.random.default_rng(1).normal(0.3, 1, 20))
plot = svg.charts.Plot(svg.charts.Line({"price": price}, x=days),
                       svg.charts.Rule(x=dt.date(2026, 3, 2), label="launch"), y_label="USD")
plot
```

Log axes work in every chart with axes (`value_scale=`, `x_scale=`, `y_scale=`) and in a plot.

## Small multiples

`svg.charts.share(*charts)` returns plots of copies of the charts on one value range (rounded out to
ticks), so panels side by side compare at a glance; lay them out with any [layout](layout.md). A shared
category axis shows every panel's labels in first-seen order, so a category sits in the same place on each
panel. `x=False` or `y=False` keeps that axis per panel:

```python
import numpy as np
import svgwriter as svg

rng = np.random.default_rng(3)
panels = svg.charts.share(*(
    svg.charts.Plot(svg.charts.Scatter(*rng.normal(center, spread, (2, 30))), svg.charts.Rule(y=5),
                    width=180, height=150, x_label=name)
    for name, center, spread in (("North", 5, 1), ("South", 8, 3), ("East", 3, 0.5))
))
doc = svg.Document(600, 180)
doc.add(svg.Grid(*panels, columns=3, gap=10)).translate(10, 10)
doc
```

## Legends, titles and layouts

A chart has a plain size, so it lines up in stacks and grids. `chart.legend()` returns a legend with the
chart's series names in the same colors, and `svg.charts.Title` a title with an optional subtitle:

```python
import svgwriter as svg

line = svg.charts.Line({"web": [3, 5, 4, 7, 6, 8], "app": [2, 3, 5, 4, 6, 7]},
                       labels=["Jan", "Feb", "Mar", "Apr", "May", "Jun"])
board = svg.VStack(svg.charts.Title("Visits", subtitle="Web and app, 2026"),
                   svg.HStack(line, line.legend(), gap=12, align="center"), gap=10)
doc = svg.Document(500, 300)
doc.add(board).translate(16, 16)
doc
```

`legend(direction="horizontal")` puts the entries in a row; a pie's legend names its slices. A line chart's
legend shows lines and a scatter's dots; `svg.charts.Legend(names, swatch="square")` builds one by hand, with
`"square"`, `"line"` or `"dot"` swatches (one for all, or one per entry). `Title(..., width=, text_align=)`
lines the title up across a width: `"start"`, `"middle"` or `"end"`.

### Color bars

`svg.charts.ColorBar` is the key of a [colormap](colors.md#colormaps): a bar of its colors with tick
labels at the values they stand for, for a heat map, a scatter colored by values or a map. It takes a colormap, a
registered colormap's name (`"viridis"`) or a list of colors, and `domain=` for the values at its ends (the colormap's
own stops by default); `direction="vertical"` stands it up with the labels to its right, `size=` is its
length, `thickness=` its width (10) and `ticks=` about how many labels it shows. A scatter colored by
values gives its own bar with `chart.colorbar()`:

```python
import numpy as np
import svgwriter as svg

heat = svg.colors.Colormap(["#3b4cc0", "#f6e27a", "#d9483b"], stops=[-10, 10, 30])
rng = np.random.default_rng(3)
x, y = rng.normal(size=(2, 400))
scatter = svg.charts.Scatter(x, y, color=10 + 8 * x, colormap=heat)
board = svg.VStack(svg.HStack(scatter, scatter.colorbar(direction="vertical", size=160, format="{:.0f}°"),
                              gap=12, align="center"),
                   svg.charts.ColorBar(heat, size=260, label="Temperature (°C)"), gap=16)
doc = svg.Document(480, 340)
doc.add(board).translate(16, 16)
doc
```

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
chart
```

Other changes (`del chart[0]`, adding a child, editing a child by position) are undone by the next redraw
and save the chart as plain SVG. To edit freely, take a plain copy, which no longer redraws:

```python
flat = chart.plain()
del flat[0]                             # gone for good: flat is ordinary elements
flat
```

## Colors, themes and highlight

Marks and text take theme roles, so the document's theme decides how they look and changing it restyles
the chart:

| Role | Used for |
| --- | --- |
| `chart.series.1` ... `chart.series.8` | bar, area, dot and slice fills (palette entries `series_1` ... `series_8`) |
| `chart.line.1` ... `chart.line.8` | line strokes |
| `chart.axis`, `chart.grid` | baselines and grid lines |
| `chart.tick`, `chart.label`, `chart.value`, `chart.inside`, `chart.legend` | tick labels, axis titles, values, values inside slices (`on_primary`), legend names |
| `chart.title`, `chart.subtitle` | `Title` lines |
| `chart.rule`, `chart.band`, `chart.arrow`, `chart.note` | reference lines, shaded ranges, note arrows and text |
| `chart.highlight`, `chart.dim`, `chart.line.highlight`, `chart.line.dim` | `highlight=` |

The series colors follow the palette: `primary`, `secondary`, `accent`, `error`, `success`, `warning`,
then lighter `primary` and `secondary`. `highlight=` shows one bar, slice or series (by index or name) in
the accent color and grays the rest; `colors=` sets your own series colors instead of the theme's.

```python
import svgwriter as svg

doc = svg.Document(380, 240)
doc.rect(0, 0, 380, 240).as_role("background")
doc.add(svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9}, highlight="Q2", values=True)).translate(10, 10)
doc.theme = svg.themes.get("default").dark      # the same chart, dark
doc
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
chart
```

## Exporting

Charts are plain shapes and text, so they export like any drawing: `doc.save("chart.png")`,
`"chart.pdf"`, `"chart.pptx"` and every other [format](export.md), with the theme's colors applied.

## When a chart complains

Charts check their data and options when they are made:

| Message | Fix |
| --- | --- |
| `ValueError: Bar has 2 values per series but 1 labels` | one label per category |
| `ValueError: Bar series must have the same length, got a: 2, b: 1` | pad short series with NaN, which leaves a gap |
| `ValueError: Scatter has 2 x values but 1 y values` | as many `x` as `y` |
| `ValueError: Pie values must be zero or above` | a pie shows shares; use a `Bar` for signed values |
| `ValueError: Bar highlight 'zz' is not one of '1', '2'` | a category or series by name or index |
| `ValueError: curve is one of 'linear', 'smooth', not 'spline'` | the message lists the choices (`direction`, `swatch` and the rest work the same way) |
| `ValueError: Plot layers mix category and numeric x values; give every layer the same kind` | give every layer category labels, or numbers as `x` |
| `TypeError: Plot layers are charts with axes or annotations, got Pie` | show a pie beside a plot, in a [layout](layout.md) |

The [charts reference](../reference/charts.md) lists every chart and its parameters.
