# Diagrams and graphs

Draw flowcharts and other diagrams from their source languages, graphs from the graph libraries, and diagrams
that open and stay editable in draw.io. PowerPoint, Word and Excel files are in {doc}`office`; saving and the
other formats are in [Export and import](export.md).

(diagrams)=

## Diagram languages

Graphviz (`.dot`, `.gv`) and Mermaid (`.mmd`, `.mermaid`) files load through their own command-line
tools, so layouts match what those tools draw: `svg.Document.open("graph.dot")` runs `dot -Tsvg`, and
`svg.Document.open("flow.mmd")` runs `mmdc` with SVG (not HTML) labels. The result is an ordinary document to
edit, combine or export to any format. Install Graphviz or `@mermaid-js/mermaid-cli`, or point
`SVGWRITER_DOT` / `SVGWRITER_MMDC` at the executables; a missing tool raises `DiagramToolError` with
the install hint. A tool gets 60 seconds before it is stopped: `svg.Document.open("flow.mmd", timeout=180)`
allows more for one file, and the `SVGWRITER_TOOL_TIMEOUT` environment variable (in seconds) for every call,
LaTeX included.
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
