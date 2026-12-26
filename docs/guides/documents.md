# Build and edit documents

A document is the page you draw on: build it from shapes and groups, find and change what is in it, reorder, link and
connect its elements, and read or write it as SVG text. Showing a drawing while you work is in
{doc}`show`; saving to other formats is in {doc}`export`.

## Building

```python
import vecscript as vs

doc = vs.Document(200, 100)
with doc.group(stroke="black", fill="gold") as g:     # shortcuts inside go into the group
    doc.circle(50, 50, 20)
    doc.rect(100, 30, 40, 40)
doc += vs.circle(170, 50, 10)                         # or add elements directly
doc += [vs.line(0, 99, 200, 99, stroke="gray")]
doc
```

`add` takes one element or several: `doc.add(x)` returns `x`, `doc.add(a, b, c)` returns them as a list, and
`add_all(items)` takes an iterable. Groups, layouts and `scene3d` nodes add the same way.

`doc.width` and `doc.height` read and set the canvas size (a `viewBox` that matched the old size follows,
so the drawing keeps its scale), and `doc.clone()` is an independent copy with its definitions, theme and
metadata.

### Where new elements go

`doc.circle(...)` and the other shortcuts add to the insertion point, `doc.current`: the root, or the
innermost container opened with `with`. `doc.group(...)` and `doc.layer(...)` open one they make;
`doc.nest(element)` adds any container (a link, a layout, a group you built) and opens it the same way.
`vs.Document.writing(path, width=..., height=...)` builds a document in a block and saves it when the
block ends:

```python
with vs.Document.writing("badge.svg", width=120, height=60) as badge:
    with badge.nest(vs.A(href="https://example.com")) as link:
        print(badge.current is link)                  # True: shortcuts now go into the link
        ring = badge.circle(30, 30, 20, fill="gold")
    badge.text("Docs").right_of(ring, gap=10)        # back at the root
badge
```

### Short forms

The number of positional numbers decides what they mean, and a shape without a position sits at the origin:
`rect(s)` is an `s` by `s` square and `rect(w, h)` a `w` by `h` rectangle, both with the corner at 0, 0;
`circle(r)` and `ellipse(rx, ry)` are centered at 0, 0. The full forms are unchanged
(`rect(x, y, w, h)`, `circle(cx, cy, r)`, `ellipse(cx, cy, rx, ry)`), a point can replace the position
(`circle((50, 50), 20)`), and a keyword size keeps the positionals as the position
(`rect(5, 5, width=10, height=10)`). The same forms work on `vs.rect`, `doc.rect`, `group.rect` and the
other containers; a wrong count raises a `TypeError` that lists them.

```python
doc.rect(40, 20, fill="tomato")           # 0, 0, 40, 20
doc.circle(8, fill="navy")                # centered at 0, 0
doc.ellipse((60, 40), 12, 6)              # a point for the center
doc
```

### Shared attributes

`doc.defaults(**attrs)` gives every element built through `doc` (or a group) inside the block those attributes,
unless the call passes its own. Blocks nest and merge with the inner one winning, and leaving a block restores
the outer ones. Groups, links, definitions (gradients, filters) and elements made with `vs.rect(...)` are left
alone. `vs.types.StyleKeywords` types a shared style, so a checker verifies its keys:

```python
look: vs.types.StyleKeywords = {"stroke": "black", "stroke_width": 2}
with doc.defaults(**look), doc.defaults(fill="tomato"):
    doc.rect(10, 10, 30, 30)                        # tomato, black outline
    with doc.defaults(fill="navy"):
        doc.circle(80, 25, 15)                      # navy, black outline
    doc.circle(120, 25, 15, stroke="none")          # tomato, no outline
doc.rect(150, 10, 30, 30, **look)                   # the same dict works in any builder call
doc
```

## Finding elements

Index a document for its top-level content, give an id for any element, and search the whole tree by tag
or class with `find` (the first match) and `find_all` (every match, in document order). Groups and other
containers have the same methods for what is inside them.

```python
doc.rect(150, 68, 40, 24, fill="tomato", id="logo")
print(doc[0].tag, doc[-1].tag, len(doc))    # top-level content
print(doc["logo"])                          # any element by id
print("logo" in doc)
print(doc.find_all(vs.Circle)[0].cx, len(doc.find_all("rect")))   # the first circle; every rect
for element in doc:
    print(element.tag)
for element in doc.iter("circle"):          # walk the whole tree, as doc.root.iter does
    print(element.cx)
doc
```

## Removing

`el.remove()` takes an element out of whatever holds it; `parent.remove(child)` does the same from the
parent's side. The element still exists, so you can add it somewhere else.

```python
doc = vs.Document(200, 100)
keep = doc.circle(50, 50, 30, fill="teal")
gone = doc.rect(110, 20, 60, 60, fill="tomato", id="box")
gone.remove()                    # or doc.root.remove(gone)
print(len(doc), gone.parent)     # 1 None
vs.show(doc, gone)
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
import vecscript as vs

doc = vs.Document(220, 90)
label = doc.text("Behind?", x=20, y=52, font_size=28, font_weight="bold")
for x, color in [(40, "gold"), (90, "tomato"), (140, "teal")]:
    doc.circle(x, 45, 30, fill=color)
doc
```

Each new circle covers the one before it, and all three cover the label. Reorder them:

```python
doc[1].z_index = 1                         # the gold circle (doc[0] is the label): in front of the others
doc.sort(key="z_index")                       # gold moves to the front; the rest keep their order
label.to_front()                        # the text was drawn first; now it is on top of everything
doc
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
fade = vs.LinearGradient.horizontal("white", "black")
doc.rect(0, 0, 200, 100, fill=fade)          # fade is now in doc.defs, with an id
doc.defs += vs.Symbol(id="spare")           # or add definitions explicitly
doc
```

`doc.define(gradient)` and `doc.defs +=` add a definition without drawing it, giving it an id.
`doc.linear_gradient(...)`, `doc.radial_gradient(...)`, `doc.clip_path(...)` and `doc.symbol(...)` build
one straight into `<defs>`. `doc.add(gradient)` (or a filter, pattern or marker) draws a small sample
that uses it, which is what a notebook shows for one.

A shape defined once can be drawn many times with `doc.use(shape, point, **attributes)`: each `<use>`
shows the definition, moved and painted on its own, and editing the definition changes every copy. The
copies place like any element:

```python
row = vs.Document(200, 60)
star = row.define(vs.paths.star(0, 0, 20))
first = row.use(star, fill="gold").place(30, 30)
second = row.use(star, fill="tomato").right_of(first, gap=20)
row.use(star, fill="teal").right_of(second, gap=20)
row
```

A fill on a `<use>` paints its copy where the definition leaves the fill open; a value set on the
definition itself wins for every copy ([Element values beat roles](themes.md#element-values-beat-roles)).

## Sharing between documents

Definitions are shared live: one gradient, filter, pattern or marker can fill shapes in several
documents, and each document writes its current state, under ids numbered within that document.
Drawn elements live in one place: adding a shape that is already in another document raises
`vs.errors.OtherDocumentError`, so add a `clone()` instead.

```python
light, dark = vs.Document(100, 50), vs.Document(100, 50)
sky = vs.LinearGradient.horizontal("skyblue", "navy")
badge = light.rect(0, 0, 100, 50, fill=sky)
dark.rect(0, 0, 100, 50, fill=sky)
sky[0].stop_color = "white"               # both documents show the new color
dark.add(badge.clone())                     # dark.add(badge) would raise
vs.show(light, dark)
```

## Auto-size

A document created without a size takes it from its content whenever it is written, rendered or
displayed (`doc.auto_size` is then `True`); `fit_to_content()` makes that permanent.

```python
sketch = vs.Document()
sketch.circle(100, 100, 30, fill="gold", stroke="crimson", stroke_width=4)
print(sketch.content_bbox())       # BBox(x=68.0, y=68.0, width=64.0, height=64.0)
sketch.fit_to_content(padding=10)
```

`content_bbox()` is the painted bounds: strokes, markers and effects included, as the canvas needs.
`sketch.root.bbox` is the geometric box of the content, like a group's `bbox` (a nested `<svg>`'s `bbox` is
its viewport, as its parent sees it). The canvas itself is `doc.width`, `doc.height` and `doc.view_box`.
`doc.view_box` is always a `ViewBox`, the page's area in user units, so `doc.view_box.width` is the number
to lay things out against.

```python
print(sketch.root.bbox)            # BBox(x=70.0, y=70.0, width=60.0, height=60.0): no stroke
```

## Background

`Document(background=True)` paints the whole page in the theme's `background` role, so it changes with the
theme and its dark side. Another role name (`"surface"`), a color or a gradient works too. `doc.background` is
that rect: it is drawn first, always covers `doc.view_box` (it follows `width`, `height`, `view_box` and
`fit_to_content()`), and is page furniture rather than content, so `doc[0]`, `len(doc)` and `content_bbox()`
leave it out. Style it like any rect, assign a new value to restyle it, or `None` to remove it; it is saved
with a `data-vecscript-background` attribute, so a reopened file has it again:

```python
card = vs.Document(240, 120, theme="dracula", background=True)
card.background.rx = 12
card.width = 300                   # the background grows with the page
card.text("Night mode", font_size=20).as_role("title").place(card.view_box.center, at="center")
card
```

## Documents inside documents

A document has one outermost `<svg>`, its root. SVG allows further `<svg>` elements inside as their
own viewports, and `doc.add(other)` uses that: it adds a copy of the other document's `<svg>` (its size
and `viewBox` kept) inside a `<g>`, so the whole drawing moves and scales as one piece:

```python
icon = vs.Document(24, 24)
icon.circle(12, 12, 10, fill="teal")
sheet = vs.Document(200, 100)
sheet.add(icon).place(50, 50)        # a copy; later edits to icon do not change sheet
vs.show(icon, sheet)
```

Explicit ids keep their values, so give embedded drawings distinct ids if they are referenced.

## Attributes

Every SVG attribute is readable and writable by its Python name. Unknown names raise with a suggestion;
custom attributes go through `attributes={...}`, `data_*` keywords or `el.set(name, value)`.

```python
r = vs.rect(0, 0, 60, 60, fill="teal", stroke="navy", stroke_width=6, data_kind="tile")
r.stroke_linejoin = "round"
print(r.stroke_linejoin, r.width, r.computed("fill", "black"))
r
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

### Stylesheets

`doc.add_style(css)` adds a `<style>` sheet near the top of the document, and `class_=` (or
`el.classes`) puts elements in its classes. Rendering and every export apply it, so a class styles a
PNG, a PDF or a slide the same as the SVG:

```python
sheet = vs.Document(120, 50)
sheet.add_style(".accent { fill: crimson } .quiet { fill: #cbd5e1 }")
dot = sheet.circle(20, class_="accent").place(30, 25)
sheet.circle(20, class_="quiet").right_of(dot, gap=20)
print(dot.computed("fill"))                    # crimson, from the sheet
sheet
```

Colors that follow a theme are better written as roles (`.as_role("accent")`), which the theme turns
into a stylesheet of its own ({doc}`themes`).

### Title and description

`doc.accessible_title("...")` adds the `<title>` that screen readers announce and browsers show as a
tooltip, and `doc.accessible_description("...")` a `<desc>` with a longer text. Exports carry them: they
become the PDF's title and subject, the PowerPoint file's title and comments, and the page title of an HTML
file. `doc.title("...")` is different: visible title text styled by the theme ({doc}`text`).

## Parsing and writing

`doc.to_string()` is the SVG text and `vs.Document.from_string(text)` reads it back (any format it
recognizes, in fact; see [Opening files](export.md#opening-files-how-the-format-is-chosen)).
`doc.save(path)` writes a file and `vs.Document.open(path)` reads one:

```python
text = doc.to_string()
back = vs.Document.from_string(text)
doc.save("figure.svg", pretty=True, precision=3)
back
```

[SVG files](export.md#svg-files) lists every writing option (`pretty`, `precision`, `plain`, ...) and the
reading options (`strictness`, `plain`, `theme`).

## Layers

Layers split a drawing into named, stackable parts that editors list in their Layers panel. SVG files store
them as Inkscape layers, DXF files as DXF layers, and plotter exports draw one pass per layer.

`doc.layer(label)` returns the layer with that name at the insertion point, adding it when it is missing.
Use it with `with` to draw into it; inside a layer it finds or adds a sublayer. `doc.layers` lists every
layer and sublayer by label, including those read from a file.

```python
import vecscript as vs

doc = vs.Document(200, 100)
with doc.layer("Background"):
    doc.rect(0, 0, 200, 100, fill="#eeeeee")
with doc.layer("Shapes"):
    doc.circle(50, 50, 20, fill="teal")
    with doc.layer("Labels"):
        doc.text("A", x=46, y=55)
print(list(doc.layers))                 # ['Background', 'Shapes', 'Labels']
print(isinstance(doc.layers["Shapes"], vs.Layer))   # True
doc
```

A layer is an `vs.Layer`, a `Group` subclass that writes a `<g>` with `inkscape:groupmode="layer"` and
`inkscape:label`, so browsers and every exporter treat it as a plain group. It adds these properties:
`name` (the label), `visible` (False writes `style="display:none"`, how Inkscape hides a layer),
`locked` (`sodipodi:insensitive="true"`) and `operation` (for cutting machines, below). Files read back with
their layers as `Layer` objects.

```python
import vecscript as vs

doc = vs.Document(100, 100)
doc.add(vs.Layer(vs.Rect(0, 0, 100, 100, fill="navy"), label="Sky", locked=True))
with doc.layer("Notes"):
    doc.text("draft", x=10, y=50)
doc.layers["Notes"].visible = False       # hidden in Inkscape and in every export
print({name: (layer.visible, layer.locked) for name, layer in doc.layers.items()})
doc
```

Layers are normally top-level. Inkscape also reads layers inside layers (sublayers), and a layer inside a
plain group is allowed, but only top-level layers and sublayers appear in its Layers panel as a stack.

A layer can also say what a cutting machine does with its lines: `operation="cut"` (cut along them) or
`operation="draw"` (draw them with a pen), as in `doc.layer("Cut", operation="cut")`. Sublayers take it from
their layer. Cutter files read it: an SVG saved with `cutter=` and the Brother ScanNCut FCM format
([Cutting machines](export.md#cutting-machines)).

## Guides

Guides are lines for lining things up in an editor; they are never drawn. `doc.guides` lists them as
{class}`~vecscript.Guide` values in the drawing's own coordinates (y down), and assigning a list replaces them.
`doc.guide(x=...)` adds a vertical guide, `doc.guide(y=...)` a horizontal one, and
`doc.guide(x, y, angle=...)` a slanted one. SVG files store them where Inkscape shows them and PowerPoint
slides as the slide's guides (horizontal and vertical ones; slanted guides are reported and left out); other
formats leave them out.

```python
import vecscript as vs

doc = vs.Document(200, 100)
doc.rect(20, 20, 160, 60, fill="lightsteelblue")
doc.guide(x=20, label="margin")
doc.guide(y=50)
doc.guide(100, 50, angle=45, color="#ff0000")
print([(g.x, g.y, g.angle) for g in doc.guides])
for x1, y1, x2, y2 in [(20, 0, 20, 100), (0, 50, 200, 50), (50, 0, 150, 100)]:     # guides are for the editor:
    doc.line(x1, y1, x2, y2, stroke="red", stroke_width=0.5, stroke_dasharray="4 2")   # sketched here as dashed lines
doc
```

## Connectors

Give `doc.line` or `doc.path` two objects instead of coordinates and they join them with a
{class}`~vecscript.Connector`: a line that follows the objects when they move and stays attached to them in
editors. `doc.line(a, b)` is straight; `doc.path(a, b, kind=...)` is `"elbow"` (horizontal and vertical runs,
the default), `"curved"` or `"straight"`. Each end leaves the outline facing the other object (circles,
diamonds, stars, rounded and turned rectangles, the shapes inside a group, the turned box of a text), or a
named point of its box with `start=` and `end=` (`"right"`, `"top"`, `"bottom_left"`, `"center"`, ... the
names `place` and `align` take). `label="yes"` sets text beside the
middle of the line; `wire.label` is that text element. Connectors take every `Path` attribute (`stroke`,
`marker_end`, ...), and `source`, `target`, `start`, `end`, `kind` and `label` can be reassigned.

Following is lazy: moving an object changes nothing until the document is saved, rendered or the connector
measured, and then only connectors whose ends moved are drawn again. `wire.redraw()` does it at once, for
reading `wire.d` straight after a move. Placements follow the same way with `keep=True`
(`b.align(a, "center_left", to="center_right", keep=True)`), and a {class}`~vecscript.Callout` with
`target=` points its tail at an object's outline wherever it goes ([Callouts](layout.md#pointing-at-an-element)).
A copy follows too: `wire.clone()` joins the same objects, and a clone of a group holding a connector and
its ends joins the copies.

SVG files keep the link and the named points, so Inkscape reroutes the line when either object moves there,
and files read back with their connectors as `Connector` objects that follow their ends: the line stays as
the file draws it until an end moves. PowerPoint files get a native connector glued to both shapes,
in its place among them; its `arrow`, `open_arrow`, `dot` and `diamond` markers become PowerPoint's own line
ends when they are the line's color, and other markers stay shapes of their own.
`wire.detach()` returns a plain `Path` with the same outline.

```python
import vecscript as vs

doc = vs.Document(200, 100)
a = doc.rect(10, 10, 50, 30, rx=4, fill="gold")
b = doc.circle(160, 70, 20, fill="teal")
wire = doc.path(a, b, stroke="crimson", stroke_width=3, fill="none", label="next")
print(wire.source is a, wire.target is b, wire.kind)
b.translate(0, -30)                      # the wire follows when the document is saved or shown
doc
```


## Links

`doc.link(href=...)` (or {class}`~vecscript.A`) makes what it holds clickable. A URL opens in a browser;
`href` set to an object, or `"#id"`, jumps to that object. Links work in SVG and HTML, in PDF (a clickable
area over each child; a jump goes to the object's position, on any page) and in PowerPoint (shapes and text
runs; a jump goes to the slide holding the object, and a target on no slide is dropped with a warning).
Raster formats cannot hold links. Reading a PDF or PowerPoint file back wraps the linked content in `A`.

```python
import vecscript as vs

doc = vs.Document(200, 100)
target = doc.rect(120, 40, 40, 40, fill="teal")
doc.link(vs.Text("Docs", x=10, y=30), href="https://example.com")
doc.link(vs.Text("Jump", x=10, y=70), href=target)
doc.save("links.pdf")
doc
```

To link an element that is already drawn, call `el.link(href, target=None)`. It wraps the element in an
`A` that takes its place and returns the element, so it chains. `href` is a URL, `"#id"` or another
element (given an id if it has none), and `target="_blank"` opens a URL in a new browser tab. Linking again
updates the same `A`, and `el.unlink()` puts the element back.

In an SVG embedded in a web page a link opens inside the embed. `vs.Document(link_target="_top")` (or
`doc.link_target = "_top"`) gives every link without a `target` of its own that one when the document is
written, so it opens in the whole window; `#id` links are left as they are.

```python
button = doc.rect(10, 80, 60, 15, fill="gold").link("https://example.com", target="_blank")
target.link("https://example.org")
button.unlink()
doc
```
