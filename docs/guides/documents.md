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

## Drawing order

SVG paints children in order, so a later sibling covers an earlier one. Every element can move among
its siblings, in a document or in any group, and returns itself:

- `el.to_front()` and `el.to_back()` move it to the top or the bottom.
- `el.bring_forward(n=1)` and `el.send_backward(n=1)` step it over `n` siblings, stopping at the ends.
- `a.swap(b)` trades places. Siblings swap positions. With different parents, each takes the other's
  place in the other parent.
- `group.sort(key=..., reverse=False)` (or `doc.sort(...)`) reorders every child, back to front. The key is a
  function or an attribute name, and the sort is stable.

Each element also has a `z`: a depth that stays on the Python object and is never written to the SVG.
It is 0 unless set, so `group.sort(key="z")` brings the higher values to the front and leaves the rest in
their order. A batch takes one depth per item as a vectorized column, `batch.item_z`. Sorting a compact
batch with `sort(key="z")` reorders its columns without expanding it.

```python
import svgwriter as svg

doc = svg.Document(220, 90)
label = doc.text("Behind?", x=20, y=52, font_size=28, font_weight="bold")
for x, color in [(40, "gold"), (90, "tomato"), (140, "teal")]:
    doc.circle(x, 45, 30, fill=color)
label.to_front()                        # the text was drawn first; now it is on top
doc[0].z = 1                            # the gold circle: in front of the other circles
doc.sort(key="z")                       # gold moves to the front; the rest keep their order
label.to_front()
```

A few things stay put: text nodes, and children that are not drawn (`<defs>`, `<style>`, `<title>`,
`<desc>`, `<metadata>`), so `to_back()` never moves anything in front of the definitions. In a layout
group (`HStack`, `VStack`, `Grid`, ...), these methods change only the drawing order: the child keeps
its place in the row or grid, and the frame's background stays behind everything. Use
`stack.move(child, index)` to change the place (see the [layout guide](layout.md)). Moving an element
that has no parent, or swapping an element with one it contains, raises `ValueError`.

```{note}
`z` only orders drawing for now. It is the hook a future 3D extension will build on.
```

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
sky[0].set("stop-color", "white")           # both documents show the new colour
dark.add(badge.clone())                     # dark.add(badge) would raise
```

## Auto-size

A document created without a size takes it from its content whenever it is written, rendered or
displayed; `fit()` makes that permanent.

```python
sketch = svg.Document()
sketch.circle(100, 100, 30, fill="gold", stroke="crimson", stroke_width=4)
print(sketch.content_bounds())       # BBox(x=68.0, y=68.0, width=64.0, height=64.0)
sketch.fit(padding=10)
```

## Python objects

Files and bytes are formats (`doc.save`, `doc.export`, `svg.Document.open`); live Python objects go
through converters, in both directions.

`doc.add(obj)` and `svg.Document.from_object(obj)` take objects from other libraries. Anything with
`_repr_svg_` (diagrams, formulas) or a matplotlib-style `savefig` becomes a `<g>` holding its `<svg>`, so
it can be moved and scaled; networkx, igraph and rustworkx graphs are drawn (see [Graphs](#graphs)); PIL
images, numpy pixel arrays and objects with only `_repr_png_` or `_repr_jpeg_` (the IPython display
protocol) become an `<image>`; a `skia.Path` becomes a `<path>` and a `skia.Picture` its drawing.
`from_object` makes a new document: one the size of the object's own `<svg>`, or fitted to the content.

```python
import numpy as np

pixels = np.zeros((20, 40, 4))
pixels[..., 0] = pixels[..., 3] = 1               # a red strip
strip = svg.Document.from_object(pixels)
print(strip.root.width, strip.root.height)        # 40.0 20.0
```

`doc.to(name, **options)` goes the other way:

| Call | Gives |
| --- | --- |
| `doc.to("numpy", scale=2)` | a float32 RGBA array (the options of `doc.rasterize`) |
| `doc.to("pil")` | a `PIL.Image` in RGBA (needs pillow) |
| `doc.to("skia")` | a `skia.Picture` recorded at the document's size, to replay onto any skia canvas |
| `doc.to("matplotlib", ax=ax)` | draws onto matplotlib axes as editable `PathPatch` artists and returns them |

`doc.draw_on(canvas)` draws straight onto a `skia.Canvas` you already have (a raster surface, a PDF page,
a picture recorder), at the canvas's current matrix:

```python
import skia

surface = skia.Surface(80, 40)
canvas = surface.getCanvas()
canvas.scale(2, 2)
strip.draw_on(canvas)
picture = strip.to("skia")                        # the same drawing, recorded
```

Add a converter of your own by decorating a `svg.Converter` subclass with `@svg.registry.converter` (see
[Extending](extending.md)). For an element, `svg.Document.from_object(element).to("pil")` makes a picture
of just that element.

The `_repr_svg_` protocol in practice:

```python
class Badge:
    def _repr_svg_(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="9" fill="tomato"/></svg>'

doc.add(Badge()).translate(150, 10).scale(0.5)
```

In Jupyter, documents display as SVG (`_repr_svg_`) and PNG (`_repr_png_`).

## Layers

Layers are what Inkscape's Layers panel shows, and they work in any document ([Working with Inkscape files](inkscape.md) covers the rest of what Inkscape stores).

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
print(svg.inkscape.is_layer(doc.layers["Shapes"]))
```

A layer is a `<g>` with `inkscape:groupmode="layer"` and `inkscape:label`, so browsers and every
exporter treat it as a plain group.


## Attributes

Every SVG attribute is readable and writable by its Python name. Unknown names raise with a suggestion;
custom attributes go through `attrs={...}`, `data_*` keywords or `el.set(name, value)`.

```python
r = svg.rect(0, 0, 60, 60, fill="teal", stroke="navy", stroke_width=6, data_kind="tile")
r.stroke_linejoin = "round"
print(r.stroke_linejoin, r.width, r.computed("fill", "black"))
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

## Drawing your own objects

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

`add` also takes objects from other libraries: matplotlib figures (`savefig`), ziaplot plots, anything with
`_repr_svg_` (parsed into elements), anything with only `_repr_png_` or `_repr_jpeg_` (an `<image>`),
and numpy pixel arrays.

## Seeing objects in notebooks

Every svgwriter object shows a picture when it is the last line of a notebook cell, and `doc.add(obj)`
draws the same picture, so a sheet of previews is one loop away:

| Object | Picture |
| --- | --- |
| `Color`, `Palette` | a swatch; a chip, name and hex for every color |
| `Theme` (`svg.themes.get("dark")`) | its palette and a sample of each role, on its own background |
| `Typeface`, a font `Face`, theme `Fonts` | a specimen of each face, size or weight |
| `Ease` | the curve over time, with its name |
| `Length`, unit factories (`svg.mm`) | a ruler of that length |
| `Angle`, unit factories (`svg.deg`) | an arc through the angle |
| `Point`, `BBox`, `ViewBox`, `PageSize` | a labelled dot; a dashed box; the page to scale |
| `Matrix`, `Transform`, `Rotate` and the other operations, a `decompose()` result | a grid before and after |
| `PathData`, `PathBuilder`, a path command, `CenterArc` | the outline |
| filters, gradients, patterns, markers | a sample shape using them |
| `Scene` | the baked animation (or the drawing) |
| registries (`svg.registry.effect`, `svg.themes`) | a catalogue sheet: each name under a sample, 36 at most |

```python
doc = svg.Document()
doc.add(svg.themes.get("dark"))
doc.fit(padding=10)
```

```python
sheet = svg.Document()
for x, ease in enumerate(["linear", "ease-in", "ease-out", (0.3, -0.5, 0.7, 1.5)]):
    sheet.add(svg.Ease(ease)).translate(150 * x, 0)
sheet.fit(padding=10)
```

The pictures go through the same notebook markup as documents: ids are made unique per drawing, and
viewers that strip styles (GitHub) still see the colors. Pictures are not drawn for objects whose text says
it all (CSS styles, references, keywords, settings) or that live in a drawing already (`el.animate`,
characters of a text).

## Back into matplotlib

`doc.to("matplotlib", ax=ax)` draws onto matplotlib axes as `PathPatch` artists with their curves,
colors, opacity and stroke widths, so svgwriter shapes can annotate plots and stay editable there
(`flip=False` keeps matplotlib's y axis pointing up). With `doc.add(fig)` in the other direction, figures
and drawings move both ways.

## Graphs

networkx, python-igraph and rustworkx graphs draw themselves: `doc.add(G)`, or
`svgwriter.graphs.draw(G, layout="circular", node_radius=8)` for options. Install the library
with `pysvgwriter[graph]` (all three), or install just the one you use.
Nodes are circles with ids `node-<name>`, edges are lines (arcs when a directed edge runs both ways)
with arrowheads for directed graphs, and node or edge attributes (`fill`, `radius`, `label`,
`stroke`, `width`) style single items; `edge_labels=True` writes each edge's `label` or `weight`.

```python
import igraph as ig

g = ig.Graph([(0, 1), (1, 2), (2, 0)], directed=True)
g.vs["name"] = ["a", "b", "c"]
g.es["weight"] = [1, 2, 3]
graph = svg.Document()
graph.add(svg.graphs.draw(g, layout="kamada_kawai", edge_labels=True))
graph.fit(padding=10)                    # the page wraps the drawing, with a margin
```

Each library reads its own way: networkx node and edge data; igraph vertex and edge attributes, with
vertices keyed by `name` when set (else by index); rustworkx payloads, where a dict holds the
attributes and any other node payload is the label (any other edge payload the weight).

`layout=` takes a name from the graph's own library (`"spring"`, `"circular"`, `"kamada_kawai"` and
`"random"` work for all three, plus each library's others, such as networkx `"spectral"`, igraph
`"sugiyama"` or rustworkx `"spiral"`; an unknown name lists the choices), ready positions
(`{node: (x, y)}`, an igraph `Layout`, a rustworkx `Pos2DMapping`), or a function of the graph
returning them. `seed=` makes random layouts reproducible.

## Seeing the geometry

`doc.wireframe()` (and `el.wireframe()`) returns a copy drawn as thin outlines: no fills, filters,
masks or opacity, images as their box, text at its real size. `bounds=True` adds each shape's bounding
box, dashed, which helps when something lands in the wrong place. The original is not changed.

```python
doc = svg.Document(width=200, height=80)
doc.rect(10, 10, 80, 60, rx=8, fill="teal", filter=svg.filters.drop_shadow())
doc.circle(140, 40, 25, fill="gold").rotate(20)
wire = doc.wireframe(bounds=True)        # the original is unchanged
```
