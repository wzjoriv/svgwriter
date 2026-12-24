# Thousands of elements: batches

Every svgwriter element is a Python object, which is what makes it easy to edit, query and animate. A
scatter plot of 100,000 points, a particle field or a grid of tiles does not need that per shape: the
shapes share a kind and differ only in numbers. `svg.batch` makes them from numpy arrays in one call and
keeps them as columns, so building, moving, recoloring and writing them are a few array operations.

```python
import numpy as np
import svgwriter as svg

rng = np.random.default_rng(0)
x, y = rng.normal(200, 60, (2, 2_000))
doc = svg.Document(400, 400)
dots = doc.add(svg.batch.points(x, y, 2, fill=svg.batch.colormap("viridis", np.hypot(x - 200, y - 200)),
                                opacity=0.6))
print(len(dots), dots.compact)
doc
```

The output is ordinary SVG: one `<circle>` per point inside a `<g>`, the same markup a loop of
`doc.circle(...)` calls writes, so browsers, editors and every exporter see real shapes.

Reach for a batch when there are hundreds of shapes or more of one kind, made from data. For a few
dozen shapes, plain elements are as fast and simpler to edit; for a plot with axes and a legend, see
[Charts](charts.md). A batch is a group (`svg.batch.Batch`), so it places, transforms and exports like
one, and its items become ordinary elements whenever you need one
([Items, expanding and animation](#items-expanding-and-animation)).

## Making batches

Each factory takes scalars or arrays and broadcasts them together with numpy's rules, so a scalar applies
to every item, a column vector against a row vector makes a grid, and 2-D arrays (`np.meshgrid`) are
flattened in order.

| Factory | Items |
| --- | --- |
| `svg.batch.circles(cx, cy, r)` | `<circle>` |
| `svg.batch.ellipses(cx, cy, rx, ry)` | `<ellipse>` |
| `svg.batch.points(x, y, size=2)` | dots: circles of diameter `size` |
| `svg.batch.rects(x, y, width, height, rx=None, ry=None)` | `<rect>` |
| `svg.batch.lines(x1, y1, x2, y2)` | `<line>` |
| `svg.batch.polylines(points)` | `<polyline>`, any vertex count each |
| `svg.batch.polygons(points)` | `<polygon>`, any vertex count each |
| `svg.batch.texts(text, x=0, y=0)` | `<text>`; the strings broadcast too |
| `svg.batch.instances(shape, x, y, angle=0, scale=1, pick=None)` | `<use>` copies of any element; given a list of shapes, `pick` chooses each copy's |

Every other keyword is an SVG attribute in Python spelling, with one value for all items or an array
with one value per item:

```python
import numpy as np
import svgwriter as svg

heights = np.array([12, 30, 22, 41, 18])
bars = svg.batch.rects(np.arange(5) * 14, 50 - heights, 10, heights, rx=2,
                       fill="steelblue", stroke_width=[0, 0, 2, 0, 0], stroke="black")
print(bars.item_markup()[2])
bars
```

A value given once goes on the batch's `<g>` when the property is inherited (`fill`, `stroke`,
`stroke_width`, `font_size`...) and on every item when it is not (`opacity`), so a shared opacity still
makes overlapping dots darker, as it would for separate shapes.

## Colors and colormaps

`fill`, `stroke` and the other color attributes take one paint, a list of colors (names, hex text or
`svg.Color` objects such as `svg.colors.tomato`), a `Color` array, or an `(N, 3)` or `(N, 4)` array: floats in `0..1` or integers in `0..255`, with alpha written as `fill-opacity` or
`stroke-opacity`. `svg.batch.colormap(colormap, values, vmin=None, vmax=None)` turns data into a `Color` array of the
shape of the values (`colormap.at` stretched over `vmin..vmax`; `.rgb` gives the numbers) from a [colormap](colors.md#colormaps): a built-in one by name (perceptual `viridis` or
`turbo`, diverging `red_blue`, categorical `colorblind`, ...; `svg.colors.colormaps.list()` lists them), a `svg.colors.Colormap`
or a list of your own colors. A gradient or pattern applies to the whole batch: pass one, not one per
item. For named colors and mixing whole runs of colors (`svg.colors.red.mix("blue", t)`), see
[Colors](colors.md):

```python
import numpy as np
import svgwriter as svg

temperature = np.linspace(-5, 35, 9)
swatches = svg.batch.rects(np.arange(9) * 12, 0, 10, 10,
                           fill=svg.batch.colormap("inferno", temperature, vmin=-10, vmax=40))
print(swatches.column("fill")[:3].tolist())
swatches
```

## Transforming and restyling

`translate`, `rotate`, `scale`, `skew`, `flip_x` and `flip_y` take broadcast arguments too and move
each item on its own; rotation, scaling and skewing pivot about each item's center (a text's anchor point, an instance's placed anchor) unless
`about=(x, y)` gives pivots. `set` restyles every item, with the same rules as the factories, and
`column(name)` reads one attribute for all items (`column("transform")` is an `(N, 6)` array of
matrices).

```python
import numpy as np
import svgwriter as svg

n = 500
angle = np.linspace(0, 12 * np.pi, n)
field = svg.batch.instances(svg.polygon([(-3, -1.5), (3, 0), (-3, 1.5)]), 200 + angle * 4 * np.cos(angle), 200 + angle * 4 * np.sin(angle),
                            angle=np.degrees(angle) + 90, fill=svg.batch.colormap("plasma", angle))
field.scale(np.linspace(0.5, 2, n)).translate(0, -10)
field.set(opacity=np.linspace(1, 0.3, n))
print(field.bbox)
field
```

`batch.to_path()` joins every item's outline into one `<path>` without merging them (fast, a few
milliseconds per thousand items), and `batch.union()` merges them into one outline without overlaps.

The 3D transforms (`rotate_x`, `rotate_y`, `rotate_z`, `translate_z`, `scale_z`, `perspective`...) act
on the whole batch's `<g>` instead and take one value; given one value per item they raise an error
naming the per-item transforms. To turn items in 3D one by one, expand the batch and call them on each
item.

The batch's own `<g>` transform is `batch.matrix`, and roles style the whole batch: `batch.as_role("dot")`.

## Paint order and inspection

Items paint in order, the first at the back. `batch.sort(key, reverse=False)` reorders them: `item_z`
holds one depth per item (an element's `z_index`, never written to the SVG), and `sort(key="z_index")`
reorders the columns and keeps the batch compact, so big dots can go behind small ones. Any other key, a
function of an item or an attribute name such as `"r"`, expands the batch first:

```python
import numpy as np
import svgwriter as svg

rng = np.random.default_rng(1)
bubbles = svg.batch.circles(rng.uniform(20, 180, 40), rng.uniform(20, 80, 40), rng.uniform(4, 18, 40),
                            fill=svg.batch.colormap("viridis", np.arange(40)), stroke="white")
bubbles.item_z = -bubbles.column("r")          # bigger is deeper
bubbles.sort(key="z_index")
print(bubbles.compact, bubbles.item_type.__name__, bubbles.item_attributes)
bubbles
```

`item_type` is the element class of the items (`svg.Circle` for circles and dots, `svg.Use` for
instances), and `item_attributes` the SVG attributes a compact batch writes on every item. An instance
batch keeps the shapes it repeats in its `<defs>`: `batch.shape` is the first, `batch.shapes` all of them.

Mistakes fail when the batch is made or changed, naming the culprit: arrays that do not broadcast to one
value per item raise `ValueError` (`batch arguments do not broadcast together: cx (3,), cy (2,)`), a
gradient given per item and a 3D transform given per item raise `TypeError` saying what to pass instead.

## Items, expanding and animation

A batch stays *compact* (`batch.compact`) until an item is needed as an element: `batch[i]`, iteration,
`batch.items` or `batch.expand()` turn the columns into real child elements, which then edit like any
other. Batch methods keep working afterwards, item by item. Adding a drawn child (`append`, `insert`,
`+=`) or removing one expands the batch too, so the new child draws above the items; a title or an
animation of the `<g>` keeps it compact.

Queries see the items: `doc.root.find_all("circle")`, `find(svg.Circle)` and `iter("circle")` expand
each compact batch whose items match and return them, ready to edit. Queries for other elements leave
batches compact, and a plain `iter()` over every element visits the batch's `<g>` but not its compact
items.

```python
import svgwriter as svg

dots = svg.batch.circles([10, 30, 50], 20, 6, fill="teal")
dots[1].fill = "tomato"
dots[1].animate.pulse()
print(dots.compact, [item.get("fill") for item in dots])
dots
```

`batch.animate` runs any animation preset on every item. Array arguments with one value per item go to
their own item, and `stagger` starts each item that many seconds after the previous one:

```python
import numpy as np
import svgwriter as svg

doc = svg.Document(200, 40)
wave = doc.add(svg.batch.circles(np.arange(10) * 20 + 10, 20, 6, fill="navy"))
wave.animate.fade_in(0.5, stagger=0.1).translate(0, -10, duration=0.5, begin=np.linspace(1, 2, 10))
print([item.get("opacity") for item in doc.snapshot(0.3).root[0]][:4])
doc.snapshot(1.5)         # the dots part-way through their staggered hops
```

`batch.animate.whole` animates the batch as one unit and keeps it compact: `wave.animate.whole.spin(4)`
turns the row around its center, and `wave.animate.whole.fade_out(1)` fades every dot together.

`svg.ops.interpolate(a, b, t)` blends two batches of the same size: compact batches column by column
(numbers, colors, per-item transforms the short way round), others item by item.

## Rendering and export

Writing SVG, rendering PNG and the other raster formats keep a compact batch compact: its markup is
produced column by column. PDF, PowerPoint, TikZ and the other exporters that draw shape by shape expand
a copy, so every item stays a separate shape there. Style sheet rules that select items one by one
(`circle { ... }`) reach expanded items only; style a compact batch through its `<g>`.

Rough timings for 100,000 circles of random size and position, best of three on one desktop machine:

| Step | Element by element | Batch |
| --- | --- | --- |
| build | 2.8 s | 0.3 ms |
| transform every item | 3.9 s | 9 ms |
| write SVG | 1.4 s | 0.14 s |
| render PNG | 6.3 s | 1.7 s |

Most of the remaining rendering time is skia parsing and drawing 100,000 elements; `python scripts/dev.py
svgwriter bench` measures these steps on your machine.
