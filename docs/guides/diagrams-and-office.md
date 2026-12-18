# Diagrams and Office files

Diagram languages come in through their own tools, graph libraries draw straight into a document, and
PowerPoint, Word and Excel files go both ways.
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
`svgwriter.graphs.draw(G, layout="circular", node_radius=8)` for options. Install the library
with `pysvgwriter[graph]` (all three), or install just the one you use.
Nodes are circles with ids `node-<name>`, edges are lines (arcs when a directed edge runs both ways)
with arrowheads for directed graphs, and node or edge attributes (`fill`, `radius`, `label`,
`stroke`, `width`) style single items; `edge_labels=True` writes each edge's `label` or `weight`.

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

## Office files

`pip install "pysvgwriter[office]"` adds PowerPoint, Word and Excel:

- `.pptx` out: one slide per drawing (a list gives a deck), each outline an editable PowerPoint shape
  (curves, solid or gradient fill, outline with dashes, caps and joins, transparency, hyperlink), text
  as editable text boxes, images as pictures and SMIL as slide effects. Connectors are native connectors
  glued to the shapes at their ends and kept in drawing order; their arrowheads, dots and diamonds become
  PowerPoint line ends (sized small, medium or large, whichever is nearest) when they are the line's colour,
  and other markers are drawn as shapes. Horizontal and vertical guides become the slide's guides, with
  their labels and colours. In: shapes, pictures, text
  boxes and effects of a slide (`svg.Document.open("deck.pptx", slide=2)`) as native SVG elements and
  presets, with the same paints and links.
  Preset shapes read back as paths, adjust handles included: rectangles, rounded rectangles, ellipses,
  lines, triangles, diamonds, parallelograms, trapezoids, pentagons, hexagons, chevrons, arrows, stars,
  plus, clouds, the rectangle, rounded rectangle, ellipse and cloud callouts (the cloud callout's bubbles
  are approximate), and the flowchart shapes (process, alternate process, decision, terminator, document,
  multiple documents, data, predefined process, manual input, preparation, connector, off-page connector,
  delay, display, merge, extract, sort, collate, or, summing junction, magnetic disk, punched card and
  punched tape). Any other preset warns and keeps its box. Theme colours (`schemeClr` with `lumMod`,
  `lumOff`, `tint` and `shade`) resolve through the deck's theme.
  Text boxes read as wrapping text blocks the size of the box: lines wrap at the box width minus its
  insets (unless the box is set not to wrap), sit at its top, middle or bottom, and keep each
  paragraph's alignment, line spacing, space before and after, indent level and bullets or numbers.
  Runs keep their own font, size, colour, bold and italics. A box set to shrink text on overflow uses
  the scale PowerPoint saved, or shrinks the text until it fits when none was saved; a box set to
  resize to its text grows to fit it.
  On the way out, an `svg.TextBlock` (and a text box read from a deck) becomes one editable PowerPoint
  text box with the same wrap, insets, anchor, autofit and paragraphs, so a deck read and written again
  keeps text you can edit and reflow in PowerPoint.

- `.docx` out: the drawing as native Word shapes floating in one paragraph as tall as the drawing,
  with the same outlines, paints, text boxes and pictures as the PowerPoint export. In: paragraphs,
  headings (`Title`, `Heading 1`-`6`), bulleted and numbered lists and line breaks laid out top to
  bottom like Markdown, with each run's bold, italics, underline, strike-through, size, colour and
  font as a styled `<tspan>`. Inline pictures and shapes take their place in the flow; floating ones
  keep their position, and their text boxes come back as text. Shape and text colours taken from the
  document's theme (with tint, shade or luminance changes) are resolved through it. Table cells are read as paragraphs.
  A file svgwriter wrote comes back as the drawing in place, as tall as the drawing and as wide as its
  rightmost shape (Word records no width for it). Links are dropped, and reported.
- `.xlsx` out: the drawing as a picture at its natural size.

A text block becomes one wrapping PowerPoint text box:

```python
doc = svg.Document(480, 270)
doc.add(svg.TextBlock("Reef fish gather where the current brings plankton past the coral heads.",
                      width=200, padding=8, font_size=16)).translate(20, 20)
svg.export.export(doc, "pptx")   # one wrapping text box, 8 px insets
```

Formulas made with `svg.math` (LaTeX, MathML or AsciiMath) remember their source, so the
PowerPoint and Word exports write them as native, editable Office equations instead of outlines.
The LaTeX goes through MathML (`latex2mathml`) to Office Math: fractions, scripts, roots, sums and
integrals, accents, bars, limits, `\left`/`\right` delimiters, matrices, text and Greek letters.
Each equation is centred on the box the formula occupied, in Cambria Math at the drawn size; in Word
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
| `set visibility` (`show`, `hide`) | Appear, Disappear |
| translate or `animateMotion` (`move_by`, `move_to`, `slide_in`, `follow`, `bounce`, `shake`) | custom motion path |
| rotate (`rotate`, `spin`) | Spin |
| scale (`scale`, `grow`, `shrink`, `pulse`) | Grow/Shrink |
| fill or stroke colour (`tween("fill", ...)`, two-colour `color_cycle`) | colour change of the fill or the line |

`begin`, `duration`, `repeat`, `freeze` and there-and-back values (`pulse`, `color_cycle`) carry over; an
ease becomes PowerPoint's accelerate and decelerate fractions, so curves are approximated. Shapes with
an entrance effect are drawn in their visible state, since PowerPoint hides them until the effect.
PowerPoint spins and scales about the shape's centre, so a named or custom pivot (`about=`, `anchor`)
other than the centre is not kept, and motion paths are followed without turning. Anything else
(`morph`, `draw`, `create`, `write`, `wipe`, `typewriter`, `skew`, `blink`, sync-based `begin`) is
dropped, and listed in the export's one report (see below).

## Pictures where an effect has no shape

TikZ, EPS, PowerPoint, Word, Excalidraw and the polyline formats work from a flattened copy of the
drawing: transforms, clipping, patterns and markers are worked into the shapes themselves. Masks and
filters cannot be. PowerPoint, Word, Excalidraw and EPS draw an element with a filter or mask as a
picture of how it looks, placed over the element's painted area (a drop shadow's picture is larger than
its shape); everything else stays editable. `save(..., fallback="drop")` keeps those elements as shapes
without the effect instead, exactly as before, and `dpi=` sets the pictures' resolution (192 by default).
Text stays editable text, so a filter on text (a neon glow) is dropped.

- **Excalidraw** embeds each picture as an image element with its file.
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
