# Paths, boolean operations and measurement

Draw outlines of your own, combine shapes into new ones (union, cut, intersect), measure them, walk along
them and restyle their lines. Every result is an ordinary `<path>`, so it styles, moves, exports and
animates like any other element. Placing and transforming elements is in
[Place, transform and measure](geometry.md); the reference for the shape functions is
[Composite shapes and effects](../reference/paths.md).

## Building paths

```python
import svgwriter as svg

p = (svg.path(stroke="black", fill="none")
     .move_to(10, 90)
     .line_to(50, 10)
     .curve_to(60, 0, 80, 0, 90, 10)
     .arc_to(20, 20, 90, 50, clockwise=True)
     .close())
print(p.d)
p
```

Drawing methods: `move_to`, `line_to`, `horizontal_to`, `vertical_to`, `curve_to`, `smooth_curve_to`,
`quad_to`, `smooth_quad_to`, `arc_to(rx, ry, x, y, rotation=0, large=False, clockwise=True)`, `close`.
Each takes `relative=True` for the lowercase command. Path data text works too: `svg.path("M0 0 H10")`.
`svg.path()` is the one way to build path data step by step; `doc.path(...)` does the same inside a document.
A path through a list of points is `svg.Path.from_points(points, closed=True)`.

A path starts with `move_to`: drawing first raises a `ValueError` that says so. Path data text that does
not parse raises `svg.errors.PathSyntaxError` with the offset of the bad character
(`svg.path("M0 0 Q")`: "expected a number at offset 6").

`path.d` is a {class}`~svgwriter.PathData`, the commands as values: `subpaths()` splits it,
`to_absolute()` and `normalize()` (only `M`, `L`, `C`, `Q`, `A` and `Z`) rewrite it, `transformed(m)`
bakes a matrix into it, `walk()` yields each command with the pen position before it, and `bbox` and
`extremes()` bound it.

Every coordinate pair can be a point (a `svg.Point` or an `(x, y)` tuple): `.move_to(start).curve_to(c1, c2, end)`, and the shapes take one too: `svg.line(a, b)`, `svg.circle(center, 5)`, `svg.ellipse(center, 8, 3)`, `svg.rect(corner, 20, 10)`, `svg.text("a", at)`. Plain numbers work as always.

A line, polyline or open path that nothing strokes (no `stroke` on it or a group above, no theme role or style rule giving one) is drawn in the theme's foreground color when the document is written, so `doc.line(a, b)` is visible; the stroke is 1 wide unless a width is set or inherited. Set a stroke, or `stroke="none"`, and nothing is added. Filled shapes keep SVG's default.

## Several shapes in one path

Shape methods append a whole shape as a new subpath, so a chain of them draws one `<path>`: `circle`,
`ellipse`, `rect` (with `rx`/`ry`), `line`, `polygon`, `polyline` and every shape of `svg.paths` (`star`,
`regular_polygon`, `gear`, `arrow`, `heart`, `callout`, `cross`, `grid`, `spiral`, `wave`). Shapes you register
with `@svg.registry.shape` (plugins included) become path methods too, under their registered name. A shape that
isn't drawn from a center and a size takes `sample={...}`, the keyword arguments that draw it inside a 100-unit
square, for its preview and `svgwriter draw` (`@svg.registry.shape(sample={"x": 10, "y": 25, "width": 80, "height": 50})`). `svg.registry.shape.list()` lists them, `unregister(name)` removes one, and packages ship shapes through the `svgwriter.shape` entry-point group (see [Write an extension](extending/packages.md)).

```python
badges = svg.path(fill="gold", stroke="black").star(0, 0, 10).circle(30, 0, 6).heart(60, 0, 20)
print(len(badges.d.subpaths()))   # 3 subpaths, one <path>

@svg.registry.shape
def diamond(cx: float, cy: float, r: float, **kwargs) -> svg.Polygon:
    return svg.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], **kwargs)

print(svg.path().diamond(0, 0, 5).d)
svg.registry.shape.unregister("diamond")
badges
```

A path has one style, so shape methods take geometry only: `svg.path().star(0, 0, 10, fill="red")` raises
a `TypeError`; style the path instead (`svg.path(fill="red").star(0, 0, 10)`). The typed methods win over a
registered shape of the same name, so the registered `polygon` (a regular polygon) is reached as
`regular_polygon`, and `polygon(points)` takes vertices. The themed presets `dot`, `outline` and
`dashed_line` are styling over `circle`, `rect` and `line`, so the path uses those.

## Broadcasting

Every `svg.paths` function, and every shape method of a path, takes arrays for its numeric arguments
and broadcasts them with numpy rules: the result is one `<path>` with a subpath per item. With scalars
only, a function returns what it always has (a `Polygon` from `star`, a `Circle` from `dot`, ...).

```python
import numpy as np

row = svg.paths.star(np.arange(5) * 30, 0, 10, tips=[4, 5, 6, 7, 8], fill="gold")
print(row.tag, len(row.d.subpaths()))         # path 5
dots = svg.path(fill="teal").circle(np.linspace(0, 100, 11), 0, 2)
grid = svg.path().rect(np.arange(3)[:, None] * 12, np.arange(3) * 12, 10, 10)   # 3 x 3 squares
print(len(grid.d.subpaths()))                 # 9
svg.show(row, dots, grid)
```

Shapes registered with `@svg.registry.shape` broadcast the same way: parameters annotated `float`, `int` or
`svg.types.NumbersLike`, or not annotated, take arrays. Point arguments such as `callout(tail=...)` do not.

## Joining shapes with `+`

`a + b` with two shapes (`Rect`, `Circle`, `Ellipse`, `Line`, `Polyline`, `Polygon`, `Path`) joins their
outlines into one `<path>`, no `to_path()` needed. The result keeps the left operand's attributes and each
shape is placed as drawn (transforms are baked in). The subpaths are kept as they are, not merged: use
`|` for a boolean union. `shape + (dx, dy)` still moves a shape, and `shape + text` or `shape + group`
still groups; `a += b` puts the joined path where `a` was in its parent.

```python
icon = svg.rect(0, 0, 20, 20, fill="navy") + svg.circle(10, 10, 6) + svg.paths.star(30, 10, 8)
print(icon.tag, len(icon.d.subpaths()))      # path 3
moved = svg.circle(0, 0, 5) + (10, 0)        # still a moved circle
print(moved.tag)
svg.show(icon, moved)
```

## Ready-made shapes

`svg.paths` builds common outlines, each returning an ordinary element to style, move and combine:
`star` and `regular_polygon` (optionally with rounded corners), `rounded_rect` (one radius or one per
corner), `gear`, `heart`, `cloud`, `seal` (a badge with a scalloped edge), `ribbon` (a banner), `parallelogram`, the flowchart
`page`, `cylinder` and `decision`, `spiral`, `wave` (sine, triangle, square), `callout` (a speech bubble outline; [`svg.Callout`](layout.md#callouts) is the bubble that fits its text), `arrow`, `cross`, `grid` (graph paper), plus the
themed `dot`, `dashed_line` and `outline`. The classes of the same names (`Star`, `RegularPolygon`, `Gear`,
`Heart`, `Spiral`, `Wave`, `Arrow`, `Cross`, `RoundedRect`, and `Arc` for ellipses, arcs and pie slices) keep
their parameters: assign one (`star.tips = 7`) and the shape redraws, and a saved file opens as the class
again ([components](components.md)). Each shape is also an icon in the `shapes.` set (`svg.icon("shapes.heart")`), drawn by the same function ([Shapes, icons, mockups and components](components.md#shapes-icons-mockups-and-components)). Add shapes of your own with `@svg.registry.shape`. `doc.paths.star(...)`
(and `group.paths.star(...)`) draws a shape and adds it in one step, returning it.

Shapes with a center take short forms: without `cx, cy` they sit at the origin (`star(10)`,
`star(10, 4)`, `gear(20, teeth=8)`, `regular_polygon(10, 6)`, `heart(10)`, `cross(10)`, `dot()`), and a point
can replace them (`star((30, 30), 24)`). The count of positional numbers decides: `star(0, 0, 10)` is
unchanged; in the short form pass optional parameters beyond the second number (`tips=` of a star) by keyword. `arrow((0, 0), (40, 10))` takes its ends as points.

```python
shapes = [
    svg.paths.star(24, tips=5, fill="gold"),                # short form: centered on the origin
    svg.paths.regular_polygon(24, 6, fill="teal"),
    svg.paths.gear(24, teeth=10, fill="slategray"),
    svg.paths.heart(40, fill="crimson"),
    svg.paths.cloud(0, 0, 48, fill="lightsteelblue"),
    svg.paths.seal(0, 0, 48, fill="orange"),
    svg.paths.ribbon(0, 0, 70, 24, fill="royalblue"),
    svg.paths.spiral(0, 0, turns=3, start_radius=2, end_radius=24, stroke="navy"),
    svg.paths.wave(0, 0, 60, amplitude=8, wavelength=20, stroke="tomato"),
    svg.paths.callout(0, 0, 60, 36, tail=(10, 50), fill="white", stroke="black"),
]
row = svg.Document()
row += svg.HStack(*shapes, gap=12, align="center", padding=6)     # side by side, centered on one line
star = svg.paths.Star(0, 0, 10)
star.tips = 6                            # redrawn with six tips
print(len(star.points))                  # 12: a tip and a notch each
svg.show(row, star)
```

## Nodes as arrays

`path.nodes` is every end point and control point as an `(N, 2)` array. Assigning it rewrites `d`, so
numpy broadcasting edits the whole path at once:

```python
import numpy as np

wave = svg.path(fill="none", stroke="black").move_to(0, 0)
for x in range(10, 101, 10):
    wave.line_to(x, 0)
wave.nodes = wave.nodes + np.column_stack([np.zeros(11), 5 * np.sin(np.arange(11))])
rng = np.random.default_rng(0)
poly = svg.polyline(np.column_stack([np.linspace(0, 100, 50), rng.random(50) * 10]), fill="none", stroke="black")
print(poly.points.shape)        # (50, 2), read-only
svg.show(wave, poly)
```

One node at a time, `path[i]` is a live `PathNode`: the anchor `point` (or `x`, `y`) and the curve handles
`handle_in` and `handle_out` (None next to lines and arcs). Writing to it rewrites `d`. Nodes are the end points
of the drawing commands; `Z` is not one, and an arc's radii stay on its command (`node.command`). `len(path)`
counts the nodes and `path[a:b]` is a new `<path>` drawing that stretch. A float index is an error, since
`path[0.5]` would read like a position along the path: that is `at(0.5)`, `at_length(d)` or `frame_at(t)`.

```python
swoosh = svg.path("M10 60 C40 10 80 10 110 60 L150 60", fill="none", stroke="#7c3aed", stroke_width=3)
swoosh[0].handle_out = (30, 8)        # pull the curve higher at the start
swoosh[-1].x += 20                    # lengthen the tail
tail = swoosh[1:].update(stroke="#f59e0b")   # the nodes from 1 on, as their own path
handles = [svg.circle(*point, 3, fill="#7c3aed") for node in swoosh for point in (node.handle_in, node.handle_out)
           if point is not None]
sketch = svg.Document(190, 80)
sketch += [swoosh, tail, *handles]
sketch
```

## Boolean operations

Shapes, text, groups and `<use>` all have outlines, so they combine:

```python
a, b = svg.circle(0, 0, 30), svg.rect(0, -10, 60, 20)
union = a | b
inter = a & b
cut = a - b
either = a ^ b
logo = svg.rect(0, 0, 120, 50) - svg.text("SVG", x=10, y=40, font_size=40)
many = a.union(b, svg.circle(40, 0, 10))      # n-ary, one skia operation

operands = svg.group(a.update(fill="#ccc", opacity=0.7), b.update(fill="#999", opacity=0.7))
results = [(operands, "a and b"), (union.update(fill="steelblue"), "a | b"), (inter.update(fill="tomato"), "a & b"),
           (cut.update(fill="seagreen"), "a - b"), (either.update(fill="gold"), "a ^ b"),
           (logo.update(fill="purple"), "rect - text"), (many.update(fill="teal"), "a.union(b, c)")]
row = svg.Document()                          # the results side by side, each labelled underneath
row += svg.Grid(*(shape for shape, _ in results), *(svg.text(label, font_size=11) for _, label in results),
                columns=len(results), gap=(24, 8), padding=10, justify="center", align="center")
row
```

Results are `<path>` elements carrying the left operand's style. `simplify()` removes overlaps, and
`stroked()` turns a stroke into a filled outline.

Boolean operations combine filled areas. An open path (no `Z`) is treated as closed by a straight line,
so a lone line encloses nothing; when that leaves the result empty, svgwriter warns. Turn a line into
an area with `stroked()` first.

`+` is not a union: it joins the outlines as subpaths of one `<path>`, and the `fill-rule` then decides
what the overlap looks like. With `nonzero` (the default) overlapping outlines drawn the same way round
fill the overlap; with `evenodd` the overlap becomes a hole. `|` computes the true union, so the result
is the same under either rule:

```python
a, b = svg.path("M0 0 H40 V40 H0 Z", fill="steelblue"), svg.path("M20 0 H60 V40 H20 Z", fill="tomato")
joined = a + b                                # two subpaths, overlap filled (nonzero)
holed = (a + b).update(fill_rule="evenodd")   # overlap left empty
merged = a | b                                # one outline, overlap filled under any rule
print(joined.contains(28, 20), holed.contains(28, 20), merged.contains(28, 20))

results = [shape.update(fill="seagreen") for shape in (joined, holed, merged)]
operands = svg.Group(a.update(opacity=0.6), b.update(opacity=0.6))
row = svg.Document(350, 50)
row += svg.HStack(operands, *results, gap=30, padding=5)          # the operands, then the three results

row
```

## Measurement

```python
ring = svg.circle(50, 50, 40) - svg.circle(50, 50, 20)
print(ring.length)
print(ring.at_length(10))
print(ring.contains(50, 50), ring.contains(15, 50))
print(ring.exact_bbox)
marked = svg.Document(100, 100)               # the ring with the point 10 units along it marked
marked += [ring.update(fill="steelblue"), svg.circle(*ring.at_length(10), 3, fill="tomato")]
marked
```

## Walking along a path

Every outline can be walked by fraction of its length, 0 at the start and 1 at the end:

```python
wave = svg.path("M0 50 C40 0 60 100 100 50", stroke="steelblue", stroke_width=4, fill="none")
print(wave.at(0.5), wave.tangent_at(0.5), wave.normal_at(0.5))
points = wave.sample(5)                       # evenly spaced by distance
middle = wave.between(0.25, 0.75)             # a new <path> with the same style
first = wave.between(0, 20, by="length")      # or by distance
ticks = svg.ops.distribute([svg.rect(-1, -4, 2, 8) for _ in range(9)], along=wave)   # turned to follow it

board = svg.Document(100, 100)
board += [wave, middle.update(stroke="crimson", stroke_width=6), *ticks, first.update(stroke="orange", stroke_width=6)]
board += [svg.circle(x, y, 3, fill="gold", stroke="black") for x, y in points]
board
```

`normal_at` is the tangent turned a quarter counter-clockwise on screen, which points outwards on
rectangles, circles and ellipses. Each takes a distance instead in its `_length` form (`at_length`,
`tangent_at_length`, `normal_at_length`), and `between(..., by="length")` does the same. `sample` and
`distribute` on a closed outline do not repeat the start; `svg.ops.sample_frames(item, count)` gives the
full frames (below) at evenly spaced distances.

## Following a path

Three tools put things along a path and beside it:

- `frame_at(t)` (or `frame_at_length(d)`) gives the point, the unit tangent, the unit normal and the `angle` that
  `rotate()` takes, all at once.
- `offset(distance, join=)` draws the parallel curve: positive distances go to the left of the direction of travel
  (on screen), negative ones to the right. Rectangles, circles and ellipses are drawn clockwise on screen, so a
  positive distance grows them. Overlaps at the inside of corners and tight bends are cut away, and `join=`
  (`"miter"`, `"round"`, `"bevel"`) shapes the outside of corners.
- `place_along(path, t, by=, at=, offset=)` moves an element onto the path, its anchor (or the point `at`) on it,
  and turns it to face along. Placing it again moves and turns it there; the turns do not add up.

```python
import math

spine = svg.path("M30 110 C110 10 190 190 290 70", stroke="#0f766e", fill="none")


def width(t):
    return 6 + 26 * math.sin(math.pi * t)


ribbon = spine.taper(width)                                     # widest in the middle
rails = [spine.offset(side, join="round").update(stroke="#94a3b8", stroke_dasharray="4 3")
         for side in (22, -22)]                                 # parallel curves on either side
stripes = []
for step in range(1, 12):
    frame = spine.frame_at(step / 12)                           # point, tangent, normal, angle
    across = frame.normal * (width(step / 12) / 2)
    stripes.append(svg.line(frame.point + across, frame.point - across, stroke="white", stroke_width=2))
arrow = svg.polygon([(-6, -6), (8, 0), (-6, 6)], fill="#0f766e").place_along(spine, 1)
label = svg.text("downstream", font_size=12, fill="#334155").place_along(spine, 0.25, at="bottom_center", offset=26)

river = svg.Document(320, 180)
river += [*rails, ribbon, *stripes, arrow, label]
svg.show(spine, river)
```

To turn an element yourself, `rotate(frame.angle, about=frame.point)` turns it about the point on the path;
`rotate` turns about the element's anchor unless `about=` names another point, so SVG's `rotate(a cx cy)` is
`rotate(a, about=(cx, cy))`.

### Around a whole drawing

`silhouette()` is the area an element paints: for a group, every fill and every stroke in it (each stroke as
the area it covers, with its caps and joins) merged into one outline, hidden shapes left out. Its outer edges
run clockwise and the edges of its holes counter-clockwise, whatever way the shapes were drawn, so `offset`
grows the whole drawing with a positive distance. `holes=False` keeps only the outer edges. Together they
draw the white border and the cut line of a die-cut sticker:

```python
face = svg.group(svg.circle(0, 0, 40, fill="#f59e0b"),
                 svg.path("M-16 10 Q0 26 16 10", fill="none", stroke="#422006", stroke_width=6,
                          stroke_linecap="round"),
                 svg.circle(-14, -10, 6, fill="#422006"), svg.circle(14, -10, 6, fill="#422006"))
outline = face.silhouette(holes=False)
border = outline.offset(10, join="round").update(fill="white")          # the white edge around the art
cut = outline.offset(14, join="round").update(fill="none", stroke="magenta")   # where the blade runs
sticker = svg.group(cut, border, face)
svg.show(outline, sticker)
```

`svg.ops.silhouette(item, holes=)` is the same outline as path data.

## Corners

`corners()` lists the sharp vertices: their number (segment end points counted in drawing order),
position and the angle the outline turns there. `round_corners` replaces them with circular arcs (or
quadratics with `fillet="quad"`) on any shape; fillets shrink when the sides are too short:

```python
tri = svg.polygon([(0, 0), (60, 0), (0, 40)], fill="gold", stroke="black")
print([(c.index, round(c.angle.degrees)) for c in tri.corners()])
soft = tri.round_corners(6)                                  # every corner
blunt = tri.round_corners(6, where=lambda c: c.angle > svg.deg(120))  # only the sharpest
one = tri.round_corners(4, where=1, fillet="quad")          # a single vertex

shapes = [shape.update(stroke="black") for shape in (tri, soft, blunt, one)]
labels = [svg.text(label, font_size=12) for label in ("tri", "soft", "blunt", "one")]
row = svg.Document(340, 90)                                   # the four side by side, labels underneath
row += svg.Grid(*shapes, *labels, columns=4, gap=(24, 6), padding=10, justify="center")
row
```

## Smooth curves through points

`smooth()` draws a smooth curve through an outline's vertices, so a polyline of samples becomes a flowing line
and a polygon a rounded blob: each vertex is left heading from the vertex before it towards the one after it
(a cardinal spline, drawn as cubic Béziers). `tension=` runs from 0, the widest swing, to 1, straight lines;
`keep=` names corners to keep sharp, as vertex numbers or a predicate on `Corner` like `round_corners`'
`where=`. Open subpaths stay open and closed ones close smoothly. It is a path effect too
(`el.path_effect("smooth")`), and `svg.ops.smooth(item)` gives the path data:

```python
import math

shore = [(x * 20, 60 + 14 * math.sin(x * 1.3)) for x in range(13)]
line = svg.polyline(shore, fill="none", stroke="#94a3b8")
curve = line.smooth().update(stroke="#0f766e", stroke_width=2)
tight = line.smooth(tension=0.6).update(stroke="#ea580c")
land = svg.polygon([(0, 0), (240, 0), *reversed(shore)]).smooth(keep=[0, 1, 2, len(shore) + 1])
blob = svg.polygon([(300, 20), (370, 40), (350, 100), (290, 90)]).smooth().update(fill="#fde68a")

doc = svg.Document(400, 120)
doc += [land.update(fill="#dcfce7"), line, curve, tight, blob]
doc
```

The land keeps its four outer corners square (vertices 0, 1 and 2, and the last) while the shore between
them curves. `svg.charts.Line(data, curve="smooth")` draws chart lines the same way.

## Path effects

These turn an outline into new geometry, so every format (PDF, PowerPoint, DXF, plotters) draws the result
as it looks here:

- `roughen(segment, deviation, seed=)` breaks the outline into short pieces that wobble, for a hand-drawn look;
  the same seed draws the same wobble.
- `dash(*intervals, offset=)` cuts it into dashes as open paths, for formats that have no dash support.
- `stamp(shape, spacing, offset=, orient=)` repeats a shape along it (`"rotate"` with the path, `"translate"`
  upright, `"morph"` bent along it), for dotted lines, arrows along a curve or ticks.
- `taper(*widths, samples=)` draws a brush stroke whose width changes along the line (widths spread evenly,
  or one function of the position 0..1), filled with the element's stroke paint.
- `smooth(tension, keep=)` curves it through its vertices (see [Smooth curves through points](#smooth-curves-through-points)).
- `round_corners(radius, where=, fillet=)` rounds its sharp corners (see [Corners](#corners)).

Five more redraw the outline in another line style, each a preset, an `svg.ops` function and, but for
`wiggle` (an animation is called that), an element method: `el.path_effect.wiggle(wavelength, amplitude)` swings it into a smooth wave and `zigzag(wavelength, amplitude)`
into straight zigzags; `scallop(size, inward=)` turns it into a row of half-circle bumps (a cloud, a stamp's
edge); `sketch(passes, deviation, seed=)` draws it over a few times by an unsteady hand; and
`dotted(spacing, radius)` puts round dots along it, filled with the stroke paint. A closed outline takes a
whole number of waves, scallops or dots, so the pattern meets itself:

```python
names = ["wiggle", "zigzag", "scallop", "sketch", "dotted"]
cards = [svg.rect(0, 0, 64, 50, fill="#e0f2fe", stroke="#0369a1", stroke_width=2).path_effect(name)
         for name in names]
sheet = svg.Document()
sheet += svg.Grid(*cards, *(svg.text(name, font_size=11) for name in names), columns=5, gap=(18, 6), padding=10,
                  justify="center")
sheet
```

```python
doc = svg.Document(width=420, height=150)
doc.add(svg.rect(20, 20, 110, 70, rx=10, fill="#fde68a", stroke="#92400e", stroke_width=2).roughen(seed=2))
doc.add(svg.circle(210, 60, 40, fill="none", stroke="#0ea5e9", stroke_width=3).dash(12, 6))
doc.add(svg.path("M290 90 C320 20 350 140 400 60", fill="#e11d48")
        .stamp(svg.Polygon([(-4, -4), (5, 0), (-4, 4)]), 14))      # an arrowhead every 14 units
doc.add(svg.path("M20 125 L400 125", fill="#334155").stamp(svg.rect(-1, -6, 2, 12), 10))
doc
```

Each effect has one name and one set of parameters in three places: the element method (`el.dash(6, 4)`),
the registered preset (`el.path_effect.dash(6, 4)`, or `el.path_effect("dash", 6, 4)` with the name held in
a variable) and the function on path data in `svg.ops` (`svg.ops.dash(el, 6, 4)`, the element or path data
first). Lengths are numbers in user units or lengths such as `svg.mm(2)`, resolved against the document
holding the element like any other length; an effect applied before the element joins a millimeter page is
redone in page units when it does. The defaults are CSS pixels, so they keep their size on such a page.

Add your own with `@svg.registry.path_effect`: a function from path data to path data (`fills=True` when the
result is an outline to fill; `sample={"radius": 8}` gives the arguments its preview uses when it needs some).
`svg.path_effects.list()` lists them, `svg.registry.path_effect.unregister(name)` removes one, and packages ship them through the `svgwriter.path_effect` entry-point group (see [Write an extension](extending/packages.md)).

```python
brush = svg.path("M20 80 C80 10 140 110 200 40", stroke="#1e3a8a").taper(0, 14, 0)


@svg.registry.path_effect(fills=True)
def thicken(data: svg.PathData, *, width: float = 4) -> svg.PathData:
    return svg.path(data).stroked(width=width).get("d")


bar = svg.line(20, 100, 200, 100, stroke="#0f766e", fill="#0f766e").path_effect("thicken", width=12)
svg.registry.path_effect.unregister("thicken")
svg.show(brush, bar)
```

## Clipping and masking

To show only part of an element, clip it: `el.clip(*shapes)` keeps what lies inside the union of the
shapes, with a hard edge.

```python
doc = svg.Document(100, 100)
doc.rect(0, 0, 100, 100, fill="none", stroke="#999", stroke_dasharray="4 2")      # the unclipped square
art = doc.rect(0, 0, 100, 100, fill="teal").clip(svg.circle(50, 50, 40))
print(art.clip_region)                  # the <clipPath>, defined automatically
flat = art.flatten_clip()               # one path with the clip applied
art.clone().unclip()                    # the square again, on a copy
svg.show(doc, flat)
```

The clip shapes are in the element's local coordinates, so the clip moves with the element.
`units="objectBoundingBox"` measures them in fractions of the element's box instead, so
`clip(svg.circle(0.5, 0.5, 0.5), units="objectBoundingBox")` is the largest circle that fits any element.
Text clips through its glyph outlines (`art.clip(svg.text(...))`), and `flatten_clip()` turns the visible part
into real geometry for cutters and plotters.

A mask fades instead of cutting: `el.mask = svg.Mask(*shapes)` shows the element where the mask's content
is light and hides it where it is dark, with every gray in between, so a gradient in the mask gives a soft
edge:

```python
doc = svg.Document(200, 100)
fade = svg.LinearGradient.from_colors(["white", "black"])         # left to right: shown, then hidden
photo = doc.rect(0, 0, 200, 100, fill=svg.gradients.sunset())
photo.mask = svg.Mask(svg.rect(0, 0, 200, 100, fill=fade))
doc
```

Like a clip, the `<mask>` goes into `<defs>` by itself. Clipping is kept as shapes by every format; masks
need pixels in most formats outside SVG, PNG and PDF (see the format table in
[What each format keeps](export.md#what-each-format-keeps)).

## Conversions

| method | result |
| --- | --- |
| `to_path()` | a `<path>` with the transform and clip baked in (text through glyph outlines) |
| `to_group()` | a `<g>` holding a copy |
| `to_image(scale=, padding=, background=)` | an `<image>` with the rasterized element, placed where it was |
| `rasterize(scale=, pixels=)` | a numpy RGBA array of floats in `0..1` (`pixels=` sets its size instead of `scale`) |
| `clone()` / `clone(linked=True)` | a deep copy, or a `<use>` that renders the original |
| `wireframe(bounds=)` | a copy drawn as thin outlines, to see the geometry ([See your drawing](show.md#seeing-the-geometry)) |

Conversions that cannot work raise a `TypeError` that says why and what to use instead, for example
`svg.Image("photo.png").to_path()`.
