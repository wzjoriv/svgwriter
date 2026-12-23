# Documents

## Building

```python
import svgwriter as svg

doc = svg.Document(200, 100)
with doc.group(stroke="black", fill="gold") as g:     # shortcuts inside go into the group
    doc.circle(50, 50, 20)
    doc.rect(100, 30, 40, 40)
doc += svg.circle(170, 50, 10)                         # or add elements directly
doc += [svg.line(0, 99, 200, 99, stroke="gray")]
```

`add` takes one element or several: `doc.add(x)` returns `x`, `doc.add(a, b, c)` returns them as a list, and
`add_all(items)` takes an iterable. Groups, layouts and `scene3d` nodes add the same way.

`doc.width` and `doc.height` read and set the canvas size (a `viewBox` that matched the old size follows,
so the drawing keeps its scale), and `doc.clone()` is an independent copy with its definitions, theme and
metadata.

### Short forms

The number of positional numbers decides what they mean, and a shape without a position sits at the origin:
`rect(s)` is an `s` by `s` square and `rect(w, h)` a `w` by `h` rectangle, both with the corner at 0, 0;
`circle(r)` and `ellipse(rx, ry)` are centered at 0, 0. The full forms are unchanged
(`rect(x, y, w, h)`, `circle(cx, cy, r)`, `ellipse(cx, cy, rx, ry)`), a point can replace the position
(`circle((50, 50), 20)`), and a keyword size keeps the positionals as the position
(`rect(5, 5, width=10, height=10)`). The same forms work on `svg.rect`, `doc.rect`, `group.rect` and the
other containers; a wrong count raises a `TypeError` that lists them.

```python
doc.rect(40, 20, fill="tomato")           # 0, 0, 40, 20
doc.circle(8, fill="navy")                # centered at 0, 0
doc.ellipse((60, 40), 12, 6)              # a point for the center
```

### Shared attributes

`doc.defaults(**attrs)` gives every element built through `doc` (or a group) inside the block those attributes,
unless the call passes its own. Blocks nest and merge with the inner one winning, and leaving a block restores
the outer ones. Groups, links, definitions (gradients, filters) and elements made with `svg.rect(...)` are left
alone. `svg.types.StyleKeywords` types a shared style, so a checker verifies its keys:

```python
look: svg.types.StyleKeywords = {"stroke": "black", "stroke_width": 2}
with doc.defaults(fill="tomato", **look):
    doc.rect(10, 10, 30, 30)                        # tomato, black outline
    with doc.defaults(fill="navy"):
        doc.circle(80, 25, 15)                      # navy, black outline
    doc.circle(120, 25, 15, stroke="none")          # tomato, no outline
doc.rect(150, 10, 30, 30, **look)                   # the same dict works in any builder call
```

## Access

```python
doc.rect(150, 68, 40, 24, fill="tomato", id="logo")
print(doc[0].tag, doc[-1].tag, len(doc))    # top-level content
print(doc["logo"])                          # any element by id
print("logo" in doc)
for element in doc:
    print(element.tag)
for element in doc.root.iter("circle"):     # the whole tree
    print(element.cx)
```

## Removing

`el.remove()` takes an element out of whatever holds it; `parent.remove(child)` does the same from the
parent's side. The element still exists, so you can add it somewhere else.

```python
doc = svg.Document(200, 100)
keep = doc.circle(50, 50, 30, fill="teal")
gone = doc.rect(110, 20, 60, 60, fill="tomato", id="box")
gone.remove()                    # or doc.root.remove(gone)
print(len(doc), gone.parent)     # 1 None
```

## Drawing order

SVG paints children in order, so a later sibling covers an earlier one. Every element can move among
its siblings, in a document or in any group, and returns itself:

- `el.to_front()` and `el.to_back()` move it to the top or the bottom.
- `el.bring_forward(n=1)` and `el.send_backward(n=1)` step it over `n` siblings, stopping at the ends.
- `a.swap(b)` trades places. Siblings swap positions. With different parents, each takes the other's
  place in the other parent.
- `group.sort(key=..., reverse=False)` (or `doc.sort(...)`) reorders every child, back to front. The key is a
  function or an attribute name, and the sort is stable.

Each element also has a `z_index`: a depth that stays on the Python object and is never written to the SVG.
It is 0 unless set, so `group.sort(key="z_index")` brings the higher values to the front and leaves the rest in
their order. A batch takes one depth per item as a vectorized column, `batch.item_z`. Sorting a compact
batch with `sort(key="z_index")` reorders its columns without expanding it.

```python
import svgwriter as svg

doc = svg.Document(220, 90)
label = doc.text("Behind?", x=20, y=52, font_size=28, font_weight="bold")
for x, color in [(40, "gold"), (90, "tomato"), (140, "teal")]:
    doc.circle(x, 45, 30, fill=color)
```

Each new circle covers the one before it, and all three cover the label. Reorder them:

```python
doc[1].z_index = 1                         # the gold circle (doc[0] is the label): in front of the others
doc.sort(key="z_index")                       # gold moves to the front; the rest keep their order
label.to_front()                        # the text was drawn first; now it is on top of everything
```

A few things stay put: text nodes, and children that are not drawn (`<defs>`, `<style>`, `<title>`,
`<desc>`, `<metadata>`), so `to_back()` never moves anything in front of the definitions. In a layout
group (`HStack`, `VStack`, `Grid`, ...), these methods change only the drawing order: the child keeps
its place in the row or grid, and the frame's background stays behind everything. Use
`stack.reorder(child, index)` to change the place (see the [layout guide](layout.md)). Moving an element
that has no parent, or swapping an element with one it contains, raises `ValueError`.

## Definitions

Gradients, clip paths, patterns, markers and filters go into `<defs>` as soon as something that
references them is in the document:

```python
fade = svg.LinearGradient.horizontal("white", "black")
doc.rect(0, 0, 200, 100, fill=fade)          # fade is now in doc.defs, with an id
doc.defs += svg.Symbol(id="spare")           # or add definitions explicitly
```

`doc.define(gradient)` and `doc.defs +=` add a definition without drawing it. `doc.add(gradient)` (or a
filter, pattern or marker) draws a small sample that uses it, which is what a notebook shows for one.

## Sharing between documents

Definitions are shared live: one gradient, filter, pattern or marker can fill shapes in several
documents, and each document writes its current state, under ids numbered within that document.
Drawn elements live in one place: adding a shape that is already in another document raises
`svg.errors.OtherDocumentError`, so add a `clone()` instead.

```python
light, dark = svg.Document(100, 50), svg.Document(100, 50)
sky = svg.LinearGradient.horizontal("skyblue", "navy")
badge = light.rect(0, 0, 100, 50, fill=sky)
dark.rect(0, 0, 100, 50, fill=sky)
sky[0].stop_color = "white"               # both documents show the new color
dark.add(badge.clone())                     # dark.add(badge) would raise
```

## Auto-size

A document created without a size takes it from its content whenever it is written, rendered or
displayed; `fit_to_content()` makes that permanent.

```python
sketch = svg.Document()
sketch.circle(100, 100, 30, fill="gold", stroke="crimson", stroke_width=4)
print(sketch.content_bbox())       # BBox(x=68.0, y=68.0, width=64.0, height=64.0)
sketch.fit_to_content(padding=10)
```

`content_bbox()` is the painted bounds: strokes, markers and effects included, as the canvas needs.
`sketch.root.bbox` is the geometric box of the content, like a group's `bbox` (a nested `<svg>`'s `bbox` is
its viewport, as its parent sees it). The canvas itself is `root.width`, `root.height` and `root.view_box`.

```python
print(sketch.root.bbox)            # BBox(x=70.0, y=70.0, width=60.0, height=60.0): no stroke
```

## Python objects

Files and bytes are formats (`doc.save`, `doc.export`, `svg.Document.open`); live Python objects go
through converters, in both directions.

### In from Python objects

`doc.add(obj)` and `svg.Document.from_object(obj)` take objects from other libraries. Anything with
`_repr_svg_` (diagrams, formulas) or a matplotlib-style `savefig` becomes a `<g>` holding its `<svg>`, so
it can be moved and scaled; networkx, igraph and rustworkx graphs are drawn (see [Graphs](diagrams-and-office.md#graphs)); PIL
images, numpy pixel arrays and objects with only `_repr_png_` or `_repr_jpeg_` (the IPython display
protocol) become an `<image>`; a `skia.Path` becomes a `<path>` and a `skia.Picture` its drawing; shapely
and geopandas geometries are drawn as shapes (see [Maps and geometry](#maps-and-geometry)).
`from_object` makes a new document: one the size of the object's own `<svg>`, or fitted to the content.

```python
import numpy as np

pixels = np.zeros((20, 40, 4))
pixels[..., 0] = pixels[..., 3] = 1               # a red strip
strip = svg.Document.from_object(pixels)
print(strip.root.width, strip.root.height)        # 40.0 20.0
```

### Out to Python objects

`doc.to_object(name, **options)` goes the other way:

| Call | Gives |
| --- | --- |
| `doc.to_object("numpy", scale=2)` | a float32 RGBA array (the options of `doc.rasterize`) |
| `doc.to_object("matplotlib")` | a new `Figure` sized to the document, the drawing on it as vector artists (needs matplotlib) |
| `doc.to_object("pil")` | a `PIL.Image` in RGBA (needs pillow) |
| `doc.to_object("skia")` | a `skia.Picture` recorded at the document's size, to replay onto any skia canvas |
| `doc.to_object("shapely", tolerance=0.1)` | one shapely geometry of every shape (needs `pysvgwriter[geo]`) |

### Drawing onto targets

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

### Your own classes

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
```

The IPython display protocol works the same way for a class that already has `_repr_svg_`:

```python
class Badge:
    def _repr_svg_(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="9" fill="tomato"/></svg>'

doc.add(Badge()).translate(150, 10).scale(0.5)
```

### matplotlib, both ways

`doc.to_object("matplotlib")` makes a figure of a drawing, and `doc.draw_on(ax)` draws onto axes you already have
(see [Drawing onto targets](#drawing-onto-targets)), so svgwriter shapes can annotate plots and stay editable there. With `doc.add(fig)` in the other direction,
figures and drawings move both ways.

### Maps and geometry

`doc.add(geom)` draws a shapely (or geopandas, or any `__geo_interface__`) geometry with its coordinates
kept: points become small circles, line strings polylines, a polygon one path with its holes (filled
even-odd), and the `Multi` types and collections groups. Map y points up and SVG y points down, so y is
negated and north stays up; `svg.geo.draw(geom, flip=False)` keeps y as it is, `scale=` enlarges a map in
degrees and `radius=` sizes the points. GeoJSON mappings work too, and a Feature keeps its id as the
element id and its properties as `data-*` attributes (`name` also as the label). The colors are the theme's
`geo.area`, `geo.line` and `geo.point` roles; colors set on the drawn elements win over them.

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
```

Files go through the `geojson` and `wkt` formats ([Export](export.md)), which need no shapely:
`svg.Document.open("parks.geojson")` draws each Feature as one element, and `doc.save("parks.geojson")`
writes each top-level element as a Feature.

## Layers

Layers split a drawing into named, stackable parts that editors list in their Layers panel. SVG files store
them as Inkscape layers, DXF files as DXF layers, and plotter exports draw one pass per layer.

`doc.layer(label)` returns the layer with that name at the insertion point, adding it when it is missing.
Use it with `with` to draw into it; inside a layer it finds or adds a sublayer. `doc.layers` lists every
layer and sublayer by label, including those read from a file.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
with doc.layer("Background"):
    doc.rect(0, 0, 200, 100, fill="#eeeeee")
with doc.layer("Shapes"):
    doc.circle(50, 50, 20, fill="teal")
    with doc.layer("Labels"):
        doc.text("A", x=46, y=55)
print(list(doc.layers))                 # ['Background', 'Shapes', 'Labels']
print(isinstance(doc.layers["Shapes"], svg.Layer))   # True
```

A layer is an `svg.Layer`, a `Group` subclass that writes a `<g>` with `inkscape:groupmode="layer"` and
`inkscape:label`, so browsers and every exporter treat it as a plain group. It adds three properties:
`name` (the label), `visible` (False writes `style="display:none"`, how Inkscape hides a layer) and
`locked` (`sodipodi:insensitive="true"`). Files read back with their layers as `Layer` objects.

```python
import svgwriter as svg

doc = svg.Document(100, 100)
doc.add(svg.Layer(svg.Rect(0, 0, 100, 100, fill="navy"), label="Sky", locked=True))
with doc.layer("Notes"):
    doc.text("draft", x=10, y=50)
doc.layers["Notes"].visible = False       # hidden in Inkscape and in every export
print({name: (layer.visible, layer.locked) for name, layer in doc.layers.items()})
```

Layers are normally top-level. Inkscape also reads layers inside layers (sublayers), and a layer inside a
plain group is allowed, but only top-level layers and sublayers appear in its Layers panel as a stack.

## Guides

Guides are lines for lining things up in an editor; they are never drawn. `doc.guides` lists them as
{class}`~svgwriter.Guide` values in the drawing's own coordinates (y down), and assigning a list replaces them.
`doc.guide(x=...)` adds a vertical guide, `doc.guide(y=...)` a horizontal one, and
`doc.guide(x, y, angle=...)` a slanted one. SVG files store them where Inkscape shows them and PowerPoint
slides as the slide's guides (horizontal and vertical ones; slanted guides are reported and left out); other
formats leave them out.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
doc.rect(20, 20, 160, 60, fill="lightsteelblue")
doc.guide(x=20, label="margin")
doc.guide(y=50)
doc.guide(100, 50, angle=45, color="#ff0000")
print([(g.x, g.y, g.angle) for g in doc.guides])
for x1, y1, x2, y2 in [(20, 0, 20, 100), (0, 50, 200, 50), (50, 0, 150, 100)]:     # guides are for the editor:
    doc.line(x1, y1, x2, y2, stroke="red", stroke_width=0.5, stroke_dasharray="4 2")   # sketched here as dashed lines
```

## Connectors

Give `doc.line` or `doc.path` two objects instead of coordinates and they join them with a
{class}`~svgwriter.Connector`: a line that follows the objects when they move and stays attached to them in
editors. `doc.line(a, b)` is straight; `doc.path(a, b, kind=...)` is `"elbow"` (horizontal and vertical runs,
the default), `"curved"` or `"straight"`. Each end leaves the outline facing the other object (circles and
diamonds included), or a named point of its box with `start=` and `end=` (`"right"`, `"top"`,
`"bottom_left"`, `"center"`, ... the names `place` and `align` take). `label="yes"` sets text beside the
middle of the line; `wire.label` is that text element. Connectors take every `Path` attribute (`stroke`,
`marker_end`, ...), and `source`, `target`, `start`, `end`, `kind` and `label` can be reassigned.

Following is lazy: moving an object changes nothing until the document is saved, rendered or the connector
measured, and then only connectors whose ends moved are drawn again. `wire.redraw()` does it at once, for
reading `wire.d` straight after a move. Placements follow the same way with `keep=True`
(`b.align(a, "center_left", to="center_right", keep=True)`), and a {class}`~svgwriter.Callout` with
`target=` points its tail at an object wherever it goes.

SVG files keep the link, so Inkscape reroutes the line when either object moves there, and files read back
with their connectors as `Connector` objects. PowerPoint files get a native connector glued to both shapes,
in its place among them; its `arrow`, `open_arrow`, `dot` and `diamond` markers become PowerPoint's own line
ends when they are the line's color, and other markers stay shapes of their own.
`wire.detach()` returns a plain `Path` with the same outline.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
a = doc.rect(10, 10, 50, 30, rx=4, fill="gold")
b = doc.circle(160, 70, 20, fill="teal")
wire = doc.path(a, b, stroke="crimson", stroke_width=3, fill="none", label="next")
print(wire.source is a, wire.target is b, wire.kind)
b.translate(0, -30)                      # the wire follows when the document is saved or shown
```


## Links

`doc.link(href=...)` (or {class}`~svgwriter.A`) makes what it holds clickable. A URL opens in a browser;
`href` set to an object, or `"#id"`, jumps to that object. Links work in SVG and HTML, in PDF (a clickable
area over each child; a jump goes to the object's position, on any page) and in PowerPoint (shapes and text
runs; a jump goes to the slide holding the object, and a target on no slide is dropped with a warning).
Raster formats cannot hold links. Reading a PDF or PowerPoint file back wraps the linked content in `A`.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
target = doc.rect(120, 40, 40, 40, fill="teal")
doc.link(svg.Text("Docs", x=10, y=30), href="https://example.com")
doc.link(svg.Text("Jump", x=10, y=70), href=target)
doc.save("links.pdf")
```

To link an element that is already drawn, call `el.link(href, target=None)`. It wraps the element in an
`A` that takes its place and returns the element, so it chains. `href` is a URL, `"#id"` or another
element (given an id if it has none), and `target="_blank"` opens a URL in a new browser tab. Linking again
updates the same `A`, and `el.unlink()` puts the element back.

```python
button = doc.rect(10, 80, 60, 15, fill="gold").link("https://example.com", target="_blank")
target.link("https://example.org")
button.unlink()
```

## Attributes

Every SVG attribute is readable and writable by its Python name. Unknown names raise with a suggestion;
custom attributes go through `attributes={...}`, `data_*` keywords or `el.set(name, value)`.

```python
r = svg.rect(0, 0, 60, 60, fill="teal", stroke="navy", stroke_width=6, data_kind="tile")
r.stroke_linejoin = "round"
print(r.stroke_linejoin, r.width, r.computed("fill", "black"))
```

Presentation attributes (`fill`, `stroke`, `opacity`, ...) can live as attributes or inside the `style`
attribute. `el.inline_style()` moves them into `style`, and `el.expand_style()` moves them back out into
attributes; both return the element, so they chain. Use them to match what another tool expects, or to
make a file's styling uniform before saving.

```python
r.inline_style()
print(r.has("fill"), r.style["fill"])         # False teal
r.expand_style()
print(r.get("fill"))                          # teal
```

## Parsing and writing

```python
text = doc.to_string()
back = svg.Document.from_string(text)
doc.save("figure.svg", pretty=True, precision=3)
```

## Documents inside documents

A document has one outermost `<svg>`, its root. SVG allows further `<svg>` elements inside as their
own viewports, and `doc.add(other)` uses that: it adds a copy of the other document's `<svg>` (its size
and `viewBox` kept) inside a `<g>`, so the whole drawing moves and scales as one piece:

```python
icon = svg.Document(24, 24)
icon.circle(12, 12, 10, fill="teal")
sheet = svg.Document(200, 100)
sheet.add(icon).place(50, 50)        # a copy; later edits to icon do not change sheet
```

Explicit ids keep their values, so give embedded drawings distinct ids if they are referenced.

## Showing a drawing

`doc.show()` shows a document now, and `element.show()` any element, component, chart or preset alone in a
page fitted to it. `svg.show(a, b, c)` puts several side by side.

```python
import svgwriter as svg

doc = svg.Document(200, 120)
doc.circle(100, 60, 40, fill="teal")
doc.show()                                   # a notebook cell's output, or the live tab of a script

for radius in (10, 20, 30):
    svg.circle(0, 0, radius, fill="tomato").show()   # one picture per loop step

svg.show(doc, svg.charts.Bar([3, 1, 2]))     # side by side
```

Where the picture goes depends on where the code runs:

- **in a notebook** (Jupyter, VS Code, Colab) it appears in the cell's output, also from the middle of a
  cell or inside a loop;
- **in a script** the first call opens one browser tab served from `127.0.0.1:8765`, and later calls
  update that tab in place. Earlier pictures stay in a strip above the drawing to step back through. Run the
  script again and the open tab picks up the new run instead of a second tab opening; when the script ends
  the tab keeps its last picture. Two scripts running at once take the next free port and get a tab each;
- **without a browser or display** (a server, a container) the address is printed, or the picture is saved
  to a temporary file and its path printed. `show()` never stops a script for want of a screen.

`seconds=` shows one moment of an animation as a still (`doc.show(seconds=1.5)`), the frame
`doc.snapshot(1.5)` draws. `window=True` opens a desktop window with the picture as PNG instead of the browser;
it needs Tk (`python3-tk` on Debian and Ubuntu, `python-tk` on Homebrew) and blocks until the window is
closed. `viewer=` takes any function to hand the shown document to, as tests do:

```python
shown = []
doc.show(viewer=shown.append)
```

`show()` shows a drawing; `element.animate.appear(at=2)` makes an element appear two seconds into its
animation. For controls beside the picture, see {doc}`widgets`.

## Seeing objects in notebooks

In Jupyter, documents display as SVG (`_repr_svg_`) and PNG (`_repr_png_`). Every svgwriter object shows a picture when it is the last line of a notebook cell, and `doc.add(obj)`
draws the same picture, so a sheet of previews is one loop away:

| Object | Picture |
| --- | --- |
| `Color`, `Palette` | a swatch; a chip, name and hex for every color |
| `Theme` (`svg.themes.get("default").dark`) | its palette and a sample of each role, on its own background |
| `Typeface`, a font `Face`, theme `Fonts` | a specimen of each face, size or weight |
| `Ease` | the curve over time, with its name |
| `Length`, unit factories (`svg.mm`) | a ruler of that length |
| `Angle`, unit factories (`svg.deg`) | an arc through the angle |
| `Point`, `BBox`, `ViewBox`, `PageSize` | a labeled dot; a dashed box; the page to scale |
| `Matrix`, `Transform`, `Rotate` and the other operations, a `decompose()` result | a grid before and after |
| `PathData`, a path command, `CenterArc` | the outline |
| filters, gradients, patterns, markers | a sample shape using them |
| `Scene` | the baked animation (or the drawing) |
| registries and catalogs (`svg.registry.effect`, `svg.themes`) | a sheet: each name under a sample, 36 at most |

```python
doc = svg.Document()
doc.add(svg.themes.get("default").dark)
doc.fit_to_content(padding=10)
```

```python
sheet = svg.Document()
for x, ease in enumerate(["linear", "ease-in", "ease-out", (0.3, -0.5, 0.7, 1.5)]):
    sheet.add(svg.Ease(ease)).translate(150 * x, 0)
sheet.fit_to_content(padding=10)
```

The pictures go through the same notebook markup as documents: ids are made unique per drawing, and
viewers that strip styles (GitHub) still see the colors. Pictures are not drawn for objects whose text says
it all (CSS styles, references, keywords, settings) or that live in a drawing already (`el.animate`,
characters of a text).

## Graphs

networkx, igraph and rustworkx graphs draw themselves with `doc.add(G)`; see [Graphs](diagrams-and-office.md#graphs).

## Seeing the geometry

`doc.wireframe()` (and `el.wireframe()`) returns a copy drawn as thin outlines: no fills, filters,
masks or opacity, images as their box, text at its real size. `bounds=True` adds each shape's bounding
box, dashed, which helps when something lands in the wrong place; `stroke=` and `stroke_width=` set the
outline. The original is not changed.

```python
doc = svg.Document(width=200, height=80)
doc.rect(10, 10, 80, 60, rx=8, fill="teal", filter=svg.filters.drop_shadow())
doc.circle(140, 40, 25, fill="gold").rotate(20)
wire = doc.wireframe(bounds=True)        # the original is unchanged
```
