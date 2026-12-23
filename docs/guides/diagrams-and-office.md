# Diagrams and Office files

Diagram languages come in through their own tools, graph libraries draw straight into a document, and
draw.io diagrams and PowerPoint, Word and Excel files go both ways.
Saving and the other formats are in [Export and import](export.md).

## Diagrams

Graphviz (`.dot`, `.gv`) and Mermaid (`.mmd`, `.mermaid`) files load through their own command-line
tools, so layouts match what those tools draw: `svg.Document.open("graph.dot")` runs `dot -Tsvg`, and
`svg.Document.open("flow.mmd")` runs `mmdc` with SVG (not HTML) labels. The result is an ordinary document to
edit, combine or export to any format. Install Graphviz or `@mermaid-js/mermaid-cli`, or point
`SVGWRITER_DOT` / `SVGWRITER_MMDC` at the executables; a missing tool raises `DiagramToolError` with
the install hint.
Without `mmdc`, Mermaid flowcharts (`graph` / `flowchart`: node shapes, edge styles and labels, chains, `&`
groups, subgraphs) are parsed and laid out by svgwriter itself, so they need no tool at all.

PlantUML (`.puml`) and D2 (`.d2`) load the same way through `plantuml` and `d2`. Math comes from LaTeX
itself: `svg.latex(r"\int_0^1 x^2\,dx = \frac{1}{3}", display=True)` returns the typeset formula as
outlines. Without TeX it falls back to Ziamath (pure Python, `pysvgwriter[math]`) and then to matplotlib's
mathtext; `engine="tex"`, `"ziamath"` or `"mathtext"` picks one. MathML, AsciiMath, text equations and
conversions are in [Equations](equations.md).

## Graphs

networkx, python-igraph and rustworkx graphs draw themselves: `doc.add(G)`, or
`svg.graphs.draw(G, layout="circular", node_radius=8)` for options. Install the library
with `pysvgwriter[graph]` (all three), or install just the one you use.
Nodes are circles with ids `node-<name>`, edges are lines (arcs when a directed edge runs both ways)
with arrowheads for directed graphs, and node or edge attributes (`fill`, `radius`, `label`,
`stroke`, `width`) style single items; `edge_labels=True` writes each edge's `label` or `weight`.
The colors and the label font come from the theme's `graph.node`, `graph.edge`, `graph.arrow`,
`graph.label` and `graph.edge.label` roles, so a theme and its dark side restyle the graph;
`node_fill=`, `edge_stroke=` and `edge_width=` set them for one drawing.

```python
import igraph as ig
import svgwriter as svg

g = ig.Graph([(0, 1), (1, 2), (2, 0)], directed=True)
g.vs["name"] = ["a", "b", "c"]
g.es["weight"] = [1, 2, 3]
graph = svg.Document()
graph.add(svg.graphs.draw(g, layout="kamada_kawai", edge_labels=True))
graph.fit_to_content(padding=10)                    # the page wraps the drawing, with a margin
```

Each library reads its own way: networkx node and edge data; igraph vertex and edge attributes, with
vertices keyed by `name` when set (else by index); rustworkx payloads, where a dict holds the
attributes and any other node payload is the label (any other edge payload the weight).

`layout=` takes a name from the graph's own library (`"spring"`, `"circular"`, `"kamada_kawai"` and
`"random"` work for all three, plus each library's others, such as networkx `"spectral"`, igraph
`"sugiyama"` or rustworkx `"spiral"`; an unknown name lists the choices), ready positions
(`{node: (x, y)}`, an igraph `Layout`, a rustworkx `Pos2DMapping`), or a function of the graph
returning them. `seed=` makes random layouts reproducible.

## draw.io

draw.io (diagrams.net) files go both ways, and every part stays editable in draw.io:

```python
import svgwriter as svg

doc = svg.Document(260, 90)
ask = doc.rect(10, 25, 80, 40, rx=6, fill="#dae8fc", stroke="#6c8ebf")
doc.text("Ask", x=ask.bbox.center[0], y=50, font_size=14, text_anchor="middle")
done = doc.ellipse(ask.bbox.right + 120, 45, 40, 22, fill="#d5e8d4", stroke="#82b366")
doc.line(ask, done, stroke="black", marker_end="arrow")

doc.save("flow.drawio")          # open it in draw.io and move the boxes: the arrow follows
doc.save("flow.drawio.svg")      # an SVG picture that draw.io also opens as the diagram
again = svg.Document.open("flow.drawio")
```

What the writer makes of each part:

- Rectangles (rounded ones too) and ellipses stay draw.io rectangles and ellipses. Any other outline
  becomes a shape of its own (an inline stencil) that keeps its curves and still takes draw.io's fill,
  line color, line width and resizing. An open path of straight segments becomes a line.
- A connector (`doc.line(a, b)`, `doc.path(a, b, kind="elbow")`) whose two ends are drawn becomes an edge
  glued to them, with its markers as draw.io arrowheads; an elbow keeps where it leaves and meets each
  shape and its bends.
- A text centered on the shape drawn just before it (a node and its name, in the same group) becomes that
  shape's label; other text becomes text cells with its font, size, weight, style, color and rotation,
  set so the baseline stays where it was.
- A group of two or more shapes becomes a draw.io group, each `svg.Layer` a draw.io layer (hidden and
  locked kept), each link a link, each picture a picture, and each document of a list a page named by
  its `accessible_title` (else `Page-1`, `Page-2`, ...).
- Gradients become draw.io's two-color gradients along a side or radial ones, filters and masks pictures
  (`fallback=`, `dpi=`), and markers off connectors, patterns and clipping plain shapes. The export's
  report says what changed.

`compressed=True` compresses each page as older draw.io versions do. `.drawio.svg` writes the SVG of the
first page with the whole diagram in its `content` attribute, and `.drawio.png` the PNG with the diagram
in a text chunk: pictures everywhere, diagrams in draw.io. Other programs read the SVG as the SVG it is.

Reading takes `.drawio` (and `.dio`) files with plain or compressed pages, `.drawio.svg`, `.drawio.png`
and draw.io's clipboard text, `page=` choosing the page (`page=None` reads them all). Rectangles,
ellipses, rhombuses, triangles, hexagons, parallelograms, cylinders, documents, notes, clouds, actors and
the other common shapes are drawn from their outlines, inline stencils from their paths, labels as text by
their alignment and spacing, edges between two shapes as connectors glued to them, other edges as paths
through their waypoints, with arrowheads as markers. Groups and containers become groups, layers
`svg.Layer`s, links links. Shapes from draw.io's online libraries (AWS, Azure, ...) come in as their boxes
with their labels, and rich-text labels as plain text; the report lists them. A file svgwriter wrote
keeps its page; any other diagram is fitted to its drawing.

## Office files

`pip install "pysvgwriter[office]"` adds PowerPoint, Word and Excel:

- `.pptx` out: one slide per drawing (a list gives a deck), each outline an editable PowerPoint shape
  (curves, solid or gradient fill, outline with dashes, caps and joins, transparency, hyperlink), text
  as editable text boxes, images as pictures and SMIL as slide effects. Connectors are native connectors
  glued to the shapes at their ends and kept in drawing order; their arrowheads, dots and diamonds become
  PowerPoint line ends (sized small, medium or large, whichever is nearest) when they are the line's color,
  and other markers are drawn as shapes. Horizontal and vertical guides become the slide's guides, with
  their labels and colors. In: shapes, pictures, text
  boxes and effects of a slide (`svg.Document.open("deck.pptx", slide=2)`) as native SVG elements and
  presets, with the same paints and links.
  Preset shapes read back as paths, adjust handles included: rectangles, rounded rectangles, ellipses,
  lines, triangles, diamonds, parallelograms, trapezoids, pentagons, hexagons, chevrons, arrows, stars,
  plus, clouds, the rectangle, rounded rectangle, ellipse and cloud callouts (the cloud callout's bubbles
  are approximate), and the flowchart shapes (process, alternate process, decision, terminator, document,
  multiple documents, data, predefined process, manual input, preparation, connector, off-page connector,
  delay, display, merge, extract, sort, collate, or, summing junction, magnetic disk, punched card and
  punched tape). Any other preset warns and keeps its box. Theme colors (`schemeClr` with `lumMod`,
  `lumOff`, `tint` and `shade`) resolve through the deck's theme.
  Text boxes read as wrapping text blocks the size of the box: lines wrap at the box width minus its
  insets (unless the box is set not to wrap), sit at its top, middle or bottom, and keep each
  paragraph's alignment, line spacing, space before and after, indent level and bullets or numbers.
  Runs keep their own font, size, color, bold and italics. A box set to shrink text on overflow uses
  the scale PowerPoint saved, or shrinks the text until it fits when none was saved; a box set to
  resize to its text grows to fit it.
  On the way out, an `svg.TextBlock` (and a text box read from a deck) becomes one editable PowerPoint
  text box with the same wrap, insets, anchor, autofit and paragraphs, so a deck read and written again
  keeps text you can edit and reflow in PowerPoint.

- `.docx` out: the drawing as native Word shapes floating in one paragraph as tall as the drawing,
  with the same outlines, paints, text boxes and pictures as the PowerPoint export. In: paragraphs,
  headings (`Title`, `Heading 1`-`6`), bulleted and numbered lists and line breaks laid out top to
  bottom like Markdown, with each run's bold, italics, underline, strike-through, size, color and
  font as a styled `<tspan>`. Inline pictures and shapes take their place in the flow; floating ones
  keep their position, and their text boxes come back as text. Shape and text colors taken from the
  document's theme (with tint, shade or luminance changes) are resolved through it. Table cells are read as paragraphs.
  A file svgwriter wrote comes back as the drawing in place, as tall as the drawing and as wide as its
  rightmost shape (Word records no width for it). Links are dropped, and reported.
- `.xlsx` out: the drawing as a picture at its natural size.

A text block becomes one wrapping PowerPoint text box:

```python
doc = svg.Document(480, 270)
doc.add(svg.TextBlock("Reef fish gather where the current brings plankton past the coral heads.",
                      width=200, padding=8, font_size=16)).translate(20, 20)
doc.export("pptx")   # one wrapping text box, 8 px insets
```

Formulas made with `svg.math` (LaTeX, MathML or AsciiMath) remember their source, so the
PowerPoint and Word exports write them as native, editable Office equations instead of outlines.
The LaTeX goes through MathML (`latex2mathml`) to Office Math: fractions, scripts, roots, sums and
integrals, accents, bars, limits, `\left`/`\right` delimiters, matrices, text and Greek letters.
Each equation is centered on the box the formula occupied, in Cambria Math at the drawn size; in Word
it floats over the shapes, or becomes an equation paragraph when the drawing holds nothing else.
LaTeX with no Office equivalent stays as outlines. Reading a deck back typesets each equation again
from its structure, as a `svg.latex` formula at the same size and place; without a math engine it
comes back as its characters.

```python
import svgwriter as svg

slide = svg.Document(320, 120)
slide.add(svg.latex(r"\int_0^1 x^2\,dx = \frac{1}{3}", display=True)).scale(2).place(160, 60)
slide.save("formula.pptx")      # an editable equation, not shapes
```

Without the extra these formats raise an `ImportError` that names the install command.

## Slide effects

PowerPoint keeps SMIL as slide effects that start with the slide, each at its own `begin` (no clicks
needed), and reading a deck turns them back into `element.animate` presets:

| SMIL (preset) | PowerPoint effect |
| --- | --- |
| opacity 0 to 1, 1 to 0 (`fade_in`, `fade_out`) | Fade entrance, Fade exit |
| `set visibility` (`appear`, `disappear`) | Appear, Disappear |
| translate or `animateMotion` (`translate`, `place`, `slide_in`, `follow`, `bounce`, `shake`) | custom motion path |
| rotate (`rotate`, `spin`) | Spin |
| scale (`scale`, `grow`, `shrink`, `pulse`) | Grow/Shrink |
| fill or stroke color (`tween("fill", ...)`, two-color `color_cycle`) | color change of the fill or the line |

`begin`, `duration`, `repeat`, `freeze` and there-and-back values (`pulse`, `color_cycle`) carry over; an
ease becomes PowerPoint's accelerate and decelerate fractions, so curves are approximated. Shapes with
an entrance effect are drawn in their visible state, since PowerPoint hides them until the effect.
PowerPoint spins and scales about the shape's center, so a named or custom pivot (`about=`, `anchor`)
other than the center is not kept, and motion paths are followed without turning. Anything else
(`morph`, `draw`, `create`, `write`, `wipe`, `typewriter`, `skew`, `blink`, sync-based `begin`) is
dropped, and listed in the export's one report (see below).

## Pictures where an effect has no shape

TikZ, EPS, PowerPoint, Word, Excalidraw, draw.io and the polyline formats work from a flattened copy of the
drawing: transforms, clipping, patterns and markers are worked into the shapes themselves. Masks and
filters cannot be. PowerPoint, Word, Excalidraw, draw.io and EPS draw an element with a filter or mask as a
picture of how it looks, placed over the element's painted area (a drop shadow's picture is larger than
its shape); everything else stays editable. `save(..., fallback="drop")` keeps those elements as shapes
without the effect instead, exactly as before, and `dpi=` sets the pictures' resolution (192 by default).
Text stays editable text, so a filter on text (a neon glow) is dropped.

- **Excalidraw** embeds each picture as an image element with its file.
- **draw.io** embeds each picture as an image cell.
- **EPS** writes it as a masked image (PostScript level 3). PostScript has no transparency, so pixels
  under half opaque, such as most of a soft shadow, are left out, and what lies beneath shows through.
- **TikZ**, **DXF**, **HPGL** and **G-code** cannot hold pictures, so they keep the shapes without the
  effect and the report says so: `dxf: 1 filter dropped; 1 mask dropped (this format cannot hold
  pictures to draw them)`.
- **PDF** draws filters and masks itself, as pixels where needed, so it needs no fallback.

`el.to_image(scale=...)` turns any element into a picture by hand.

Each export says what it changed in one `svg.errors.ExportLossWarning`, grouped and counted: pictures,
dropped text effects, animations PowerPoint can't play and hover interactions (shown in their resting
state), for example `pptx: 1 element with filters or masks drawn as an image (fallback='drop' keeps it as
shapes); 2 hover interactions dropped (resting state)`.

```python
card = svg.Document(width=200, height=100)
card.rect(10, 10, 80, 50, rx=8, fill="teal", filter=svg.filters.drop_shadow())
# card.save("card.pptx")                   # the shadowed card becomes a picture
# card.save("card.pptx", fallback="drop")  # an editable card without its shadow
```
