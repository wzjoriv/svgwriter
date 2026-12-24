(python-objects)=

# Python objects in and out

Put plots, maps, images, graphs and your own classes into a drawing, and turn a drawing into a figure, an
array or a picture another library can use. Files and bytes are formats (`doc.save`, `doc.export`,
`svg.Document.open`, see {doc}`export`); live Python objects go through converters, in both directions.

## In from Python objects

`doc.add(obj)` and `svg.Document.from_object(obj)` take objects from other libraries. Anything with
`_repr_svg_` (diagrams, formulas) or a matplotlib-style `savefig` becomes a `<g>` holding its `<svg>`, so
it can be moved and scaled; networkx, igraph and rustworkx graphs are drawn (see [Graphs](diagrams.md#graphs)); PIL
images, numpy pixel arrays and objects with only `_repr_png_` or `_repr_jpeg_` (the IPython display
protocol) become an `<image>`; a `skia.Path` becomes a `<path>` and a `skia.Picture` its drawing; shapely
and geopandas geometries are drawn as shapes (see [Maps and geometry](#maps-and-geometry)), and osmnx street
graphs and GeoDataFrames with a CRS as maps (see [Maps](maps.md)).
`from_object` makes a new document: one the size of the object's own `<svg>`, or fitted to the content.
An object nothing can draw raises a `TypeError` naming what `add` and `from_object` take
(`cannot draw float objects: add() takes elements, documents, ...`); give your class a [`__svgwriter__` method](#your-own-classes), or register a
converter.

```python
import numpy as np
import svgwriter as svg

pixels = np.zeros((20, 40, 4))
pixels[..., 0] = pixels[..., 3] = 1               # a red strip
strip = svg.Document.from_object(pixels)
print(strip.root.width, strip.root.height)        # 40.0 20.0
strip
```

## Out to Python objects

`doc.to_object(name, **options)` goes the other way:

| Call | Gives |
| --- | --- |
| `doc.to_object("numpy", scale=2)` | a float32 RGBA array (the options of `doc.rasterize`) |
| `doc.to_object("matplotlib")` | a new `Figure` sized to the document, the drawing on it as vector artists (needs matplotlib) |
| `doc.to_object("pil")` | a `PIL.Image` in RGBA (needs pillow) |
| `doc.to_object("skia")` | a `skia.Picture` recorded at the document's size, to replay onto any skia canvas |
| `doc.to_object("shapely", tolerance=0.1)` | one shapely geometry of every shape (needs `pysvgwriter[geo]`) |

`svg.converters.list()` names every converter. A misspelled name raises `svg.errors.UnknownNameError`
with the closest one, and an option the target does not take raises a `TypeError` suggesting the right
spelling (`to_object("numpy", sclae=2)` asks for `scale`).

## Drawing onto targets

`doc.draw_on(target, **options)` draws onto something you already have. The converter that accepts the
target does the drawing, so every target goes through the one method:

| Target | What happens |
| --- | --- |
| `skia.Canvas` | drawn at the canvas's current matrix and clip (a raster surface, a PDF page, a picture recorder) |
| matplotlib `Axes` | real artists in data coordinates; returns them |
| matplotlib `Figure` | the same over the whole figure, in figure fractions (0 to 1) |

```python
import skia

surface = skia.Surface(80, 40)
canvas = surface.getCanvas()
canvas.scale(2, 2)
strip.draw_on(canvas)
picture = strip.to_object("skia")                        # the same drawing, recorded
```

On matplotlib axes, shapes become `PathPatch` artists with their fill, stroke, opacity, dashes, caps and
joins, text becomes `Text` with its font family, size, weight and anchor, and pictures become images, so a
saved PDF or SVG figure stays vector. `extent=(left, right, bottom, top)` places the page in data units,
like `imshow`; it defaults to the axes' current limits. `keep_aspect=True` (the default) keeps the page's
proportions on screen and centers it in the extent; `zorder=` stacks it among the plot's artists:

```python
import matplotlib.pyplot as plt

badge = svg.Document(120, 60)
badge.rect(0, 0, 120, 60, rx=10, fill="teal", opacity=0.8)
badge.text("peak", x=60, y=38, font_size=24, fill="white", text_anchor="middle")

fig, ax = plt.subplots()
ax.plot([0, 1, 2, 3, 4], [0, 3, 8, 3, 0])
artists = badge.draw_on(ax, extent=(1.5, 2.5, 8.5, 10))
fig.savefig("plot.pdf")                           # the badge stays vector
badge
```

`doc.to_object("matplotlib")` makes the figure for you: it is as large as the document (a physical size such as
`210 * svg.mm` stays in inches, plain user units count 100 per inch) and the drawing sits on the figure itself,
in figure fractions, with no axes (`fig.axes` is empty). It takes `keep_aspect=`, `zorder=`, `fallback=` and `dpi=` like `draw_on`:

```python
fig = badge.to_object("matplotlib")
fig.savefig("badge.pdf")                          # vector
```

Gradient fills become a small image clipped to their shape, and elements with filters or masks become a
picture of how they look (`fallback="drop"` keeps them as plain shapes, `dpi=` sets the picture's
resolution). Text is drawn above the shapes with matplotlib's fonts. Anything matplotlib cannot show is
named in one `ExportLossWarning`.

Add a converter of your own by decorating a `svg.formats.Converter` subclass with `@svg.registry.converter` (see
[Formats, converters and renderers](extending/formats.md); `svg.converters.list()` lists them,
`svg.registry.converter.unregister(name)` removes one, and packages ship them through the `svgwriter.converter`
entry-point group (see [Write an extension](extending/packages.md))); one that overrides `draws_on(target)` and `draw_on(document, target, **options)`
adds a target to `doc.draw_on`. For an element, `svg.Document.from_object(element).to_object("pil")` makes a picture
of just that element.

## Your own classes

Give any class a `__svgwriter__(self)` method that returns an element, a document or anything else
`add` accepts, and `doc.add(obj)` and `group.add(obj)` draw it. A neural network, a graph or a circuit
can describe its own picture this way:

```python
class Network:
    def __init__(self, layers):
        self.layers = layers

    def __svgwriter__(self):
        picture = svg.group()
        for column, size in enumerate(self.layers):
            for row in range(size):
                picture.circle(20 + 60 * column, 20 + 25 * row, 8, fill="teal")
        return picture

doc = svg.Document(200, 150)
doc.add(Network([3, 5, 2]))
doc
```

The IPython display protocol works the same way for a class that already has `_repr_svg_`:

```python
class Badge:
    def _repr_svg_(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="9" fill="tomato"/></svg>'

doc.add(Badge()).translate(150, 10).scale(0.5)
doc
```

## matplotlib, both ways

`doc.to_object("matplotlib")` makes a figure of a drawing, and `doc.draw_on(ax)` draws onto axes you already have
(see [Drawing onto targets](#drawing-onto-targets)), so svgwriter shapes can annotate plots and stay editable there.
In the other direction, `doc.add(fig)` puts a figure into a drawing as vector shapes, a group at the
figure's size (96 user units per inch) that places like any element:

```python
fig, ax = plt.subplots(figsize=(3, 2))
ax.plot([0, 1, 2, 3, 4], [0, 3, 8, 3, 0])
page = svg.Document(420, 200)
plot = page.add(fig)                                        # 288 by 192 units
page.text("peak at x = 2", font_size=14).right_of(plot, gap=10)
page
```

## Maps and geometry

`doc.add(geom)` draws a shapely (or geopandas, or any `__geo_interface__`) geometry with its coordinates
kept: points become small circles, line strings polylines, a polygon one path with its holes (filled
even-odd), and the `Multi` types and collections groups. Map y points up and SVG y points down, so y is
negated and north stays up; `svg.geo.draw(geom, flip=False)` keeps y as it is, `scale=` enlarges a map in
degrees and `radius=` sizes the points. GeoJSON mappings work too, and a Feature keeps its id as the
element id and its properties as `data-*` attributes (`name` also as the label). The colors are the theme's
`geo.area`, `geo.line` and `geo.point` roles; colors set on the drawn elements win over them.

Data that knows where on Earth it is, an osmnx street graph or a GeoDataFrame with a `crs`, is drawn as a map
instead: projected onto the page, north up, each kind of feature in its own layer
([Maps](maps.md)).

`doc.to_object("shapely")` goes back: filled shapes become polygons, unfilled strokes line strings, transforms
applied and curves flattened to within `tolerance=` user units; it takes the same `flip=` and `scale=`.
`svg.geo.geometry(doc)` gives the same as a GeoJSON mapping without shapely.

```python
from shapely.geometry import LineString, Polygon

field = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)], [[(20, 10), (40, 10), (40, 30), (20, 30)]])
road = LineString([(-10, 20), (70, 20)])
doc = svg.Document.from_object(field)
doc.add(road)
doc.fit_to_content()
print(doc.to_object("shapely").geom_type)                # GeometryCollection
print(svg.geo.draw(field, scale=2).tag)           # path
doc
```

Files go through the `geojson` and `wkt` formats ([Export](export.md)), which need no shapely:
`svg.Document.open("parks.geojson")` draws each Feature as one element, and `doc.save("parks.geojson")`
writes each top-level element as a Feature.
