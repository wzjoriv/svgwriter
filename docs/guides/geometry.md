# Place, transform and measure

Put elements where you want them: beside, under or centered on other elements, turned, scaled or tipped in 3D,
and measure where they ended up. To place many things at once, stacks and grids are in [Layout](layout.md);
outlines, boolean operations and measuring along paths are in [Paths](paths.md).

The quickest way to place something is next to something else:

```python
import svgwriter as svg

doc = svg.Document(220, 90)
card = doc.rect(10, 10, 80, 50, rx=6, fill="steelblue")
badge = doc.circle(0, 0, 8, fill="tomato").right_of(card, gap=6, align="top")
note = doc.rect(0, 0, 80, 12, fill="gold").below(card, gap=4, align="left")
doc
```

The rest of this page explains what those calls change (the element's transform), the anchor things turn
about, and every way to move, align and measure.

## Local geometry, one transform

An element's SVG coordinates (`cx`, `x`, `width`, `d`, `points`) are its *local* geometry and are written
exactly as given. Everything that places the element afterwards edits its transform, `el.matrix`, an immutable
affine {class}`~svgwriter.Matrix`.

```python
c = svg.circle(50, 50, 10, fill="tomato")
c.translate(20, 0).rotate(90)
print(c.cx)          # 50.0: the local geometry never changes
print(c.position)    # Point(x=70.0, y=50.0): where the anchor (center) is now
print(c.matrix)      # the transform as one matrix
print(c)             # <circle cx="50" cy="50" r="10" transform="..."/>
c
```

## The anchor

Rotation, scaling, skewing and flipping pivot on the **anchor**, given in local coordinates. By default it
is the center of the element's bounding box and follows geometry edits; set it to pin it.

```python
doc = svg.Document(140, 140)
doc.rect(30, 40, 40, 20, fill="#ccc")        # the original, for comparison
r = doc.rect(30, 40, 40, 20, fill="steelblue")
print(r.anchor)              # Point(x=50.0, y=50.0): the center, in the rect's own coordinates
r.anchor = (0, 0)            # pivot on the top-left corner from now on
r.rotate(30)
r.anchor = None              # back to the center
r.rotate(-30, about=(60, 60))     # or pass a pivot for one call
doc
```

## Parent frame or local frame

Each method composes in the **parent** frame by default: `translate(10, 0)` moves ten units right on
screen whatever the current rotation. `local=True` uses the element's own (rotated, scaled) axes.

```python
doc = svg.Document(80, 80)
doc.rect(20, 20, 20, 20, fill="#ccc")                                       # where both start
a = doc.rect(20, 20, 20, 20, fill="tomato").rotate(90).translate(20, 0)            # right on screen
b = doc.rect(20, 20, 20, 20, fill="royalblue").rotate(90).translate(20, 0, local=True)   # its own x axis: down
print(a.position, b.position)
doc
```

| method | effect |
| --- | --- |
| `translate(dx, dy)` | move |
| `rotate(degrees, about=None)` | rotate, positive turns from +x towards +y |
| `scale(sx, sy=None, about=None)` | scale; negative factors mirror |
| `skew(x_degrees, y_degrees)` | shear |
| `flip_x()`, `flip_y()` | mirror about the anchor (or `about=`) |
| `apply(M)` | compose any matrix |
| `place(x, y)` / `position = (x, y)` | move the anchor to a point |
| `reset()` | drop the transform |
| `transformed(M)` | a new `<path>` with the transform and then `M` baked into its coordinates |

All return the element, so they chain. Gradients and patterns have the same methods; they edit
`gradientTransform` and `patternTransform`.

## 3D transforms

Every element can also be turned in 3D, with the same transforms as CSS: the element stays flat, is moved
in space and is drawn as seen from the front. x points right, y down the page (as in SVG) and z towards the
viewer. The pivot is the anchor, or `about=`, as for `rotate`.

| method | effect |
| --- | --- |
| `rotate_x(degrees)` | turn about the horizontal axis; positive tips the top away |
| `rotate_y(degrees)` | turn about the vertical axis; positive swings the right side away |
| `rotate_z(degrees)` | turn in the page plane (the same as `rotate`) |
| `rotate3d(x, y, z, degrees)` | turn about any axis |
| `translate_z(dz)`, `translate3d(dx, dy, dz)` | move towards (positive z) or away from the viewer |
| `scale_z(sz)`, `scale3d(sx, sy, sz)` | scale depth too |
| `perspective(distance, about=None)` | view from `distance` units in front; `about` is the perspective origin |
| `apply(svg.Matrix3D(...))`, `matrix3d = ...` | compose or set any 4x4 matrix (CSS `matrix3d`) |
| `backface_visible = False` | hide the element while its back faces the viewer |

Without perspective the view is orthographic: a turned element is an exact 2D affine transform, written as
an ordinary `transform`. Add `perspective(d)` after the turns to see depth: nearer parts grow, farther ones
shrink.

```python
doc = svg.Document(420, 150)
for i, (turn, eye) in enumerate([(0, None), (50, None), (50, 300), (50, 120)]):
    card = svg.group(svg.rect(0, 0, 80, 100, rx=6, fill="steelblue"),
                     svg.circle(40, 40, 22, fill="gold"),
                     svg.text("3D", x=40, y=88, font_size=18, text_anchor="middle", fill="white"))
    card.translate(20 + 100 * i, 25).rotate_y(turn)
    if eye:
        card.perspective(eye)
    doc.add(card)
doc
```

The cards are: flat, turned 50 degrees without perspective, then with the eye 300 and 120 units away.

SVG itself has no 3D transform, so with perspective svgwriter writes what the element looks like, the same
in SVG, PNG, PDF and PowerPoint: shapes, paths and text become a `<path>` whose points are projected
exactly (curves are split until they are within 0.02 user units of the true curve), images are resampled
into a new picture, and groups project each child. The 3D transform stays on the element (`el.matrix3d`),
so later edits and animations build on it, and the written group keeps it as `data-transform-3d`. Stroke
widths follow the average stretch rather than thinning towards the far edge.

```python
import numpy as np

doc = svg.Document(360, 160)
rows, columns = np.mgrid[0:60, 0:90]
checks = ((rows // 10 + columns // 10) % 2)[..., None] * np.array([0.9, 0.5, 0.2]) + 0.1
floor = doc.add(svg.Image(checks, 20, 30, 320, 110))
floor.rotate_x(60).perspective(200)
doc.add(svg.text("rotate_x(60).perspective(200)", x=180, y=20, font_size=12, text_anchor="middle"))
doc
```

A card with two faces uses `backface_visible`: each face hides while it is turned away.

```python
doc = svg.Document(300, 130)
for i, turn in enumerate([0, 60, 120]):
    front = svg.rect(0, 0, 70, 90, rx=6, fill="steelblue")
    back = svg.rect(0, 0, 70, 90, rx=6, fill="tomato").rotate_y(180)
    front.backface_visible = back.backface_visible = False
    doc.add(svg.group(back, front).translate(20 + 95 * i, 20).rotate_y(turn).perspective(250))
doc
```

3D turns animate like the 2D ones: `el.animate.rotate_x`, `rotate_y`, `rotate3d`, `translate_z` and
`perspective`. SMIL cannot express them, so svgwriter writes them sampled 30 times a second (as
`animateTransform` steps without perspective, as projected outlines' `d` values with it); `Document.snapshot`,
video and animated GIF/APNG play the exact motion.

```python
doc = svg.Document(140, 130)
front = svg.rect(0, 0, 80, 100, rx=6, fill="steelblue")
back = svg.rect(0, 0, 80, 100, rx=6, fill="tomato").rotate_y(180)
front.backface_visible = back.backface_visible = False
card = doc.add(svg.group(back, front).translate(30, 15).perspective(250))
card.animate.rotate_y(180, duration=2, repeat="indefinite")
doc.snapshot(0.6)
```

## Operators

Numbers and pairs transform a **copy**; element operands keep their structural meaning.

```python
dot = svg.circle(0, 0, 8, fill="steelblue")
results = [
    dot,                                                # the original
    dot + (10, 20),                                     # translated copy
    dot * 2,                                            # scaled copy about the anchor
    svg.rect(0, 0, 24, 6, fill="tomato") @ 45,          # rotated copy ("at 45 degrees")
    svg.Matrix.translate(5, 0) @ dot,                   # matrix in the parent frame
    dot + svg.circle(20, 0, 8, fill="gold"),            # a <g> holding both
]
row = svg.Document(340, 60)
row += svg.HStack(*results, gap=24, padding=10, align="center")  # the results side by side
dot += (1, 1)                   # in place
row
```

`*` and `@` never bake coordinates. To fold the transform into the geometry, convert:
`el.to_path()` returns a `<path>` whose `d` already includes the transform.

Things to keep in mind:

- A bare number broadcasts like numpy: `el + 5` moves by `(5, 5)`, while the method `el.translate(5)`
  follows SVG's `translate(5)` and moves by `(5, 0)`.
- Operators never take elements out of a document: `a + b` copies operands that already have a parent.
  The in-place forms work in place: `a -= b` puts the resulting `<path>` where `a` was, keeping its id.
- `+` groups and `-` cuts, so `a + b - b` is not `a`: the group is cut by `b`'s outline.
- Images composite through their pixels: `img.pixels | other.pixels` (see *Compositing images*); on the
  element, numbers and offsets transform, so `img * 2` scales.

## Bounds

```python
doc = svg.Document(100, 100)
box = doc.rect(30, 30, 40, 40, fill="lightsteelblue").rotate(45)
print(box.local_bbox)     # before the transform
print(box.bbox)             # after it, in parent coordinates
print(box.exact_bbox)       # tight box of the transformed outline
for found, color in ((box.local_bbox, "tomato"), (box.bbox, "seagreen"), (box.exact_bbox, "purple")):
    doc.rect(*found, fill="none", stroke=color, stroke_width=1.5)      # the three boxes drawn on the shape
doc
```

`el.visual_bbox` is the box of what you see: `bbox` grown by half the stroke width, markers and filter
effects such as shadows and glows. Layout containers measure with it (see [Layout](layout.md)).

## Placing and aligning

Boxes have edges (`left`, `right`, `top`, `bottom`) and named points (`center`, `top_left`,
`top_center`, `bottom_right`, ...; `box.point("top")` is the middle of the top edge). Elements use the
same names to move by their bounds:

```python
title = svg.rect(0, 0, 80, 20, fill="steelblue")
badge = svg.circle(0, 0, 6, fill="tomato").align(title, "center_left", to="center_right", offset=(4, 0))
note = svg.rect(0, 0, 30, 8, fill="gold").align(title, "top_left", to="bottom_left", offset=(0, 2))
logo = svg.Polygon.regular(0, 0, 10, 5, fill="seagreen").place(100, 100, at="bottom_right")
print(note.bbox.top, badge.bbox.left)
placed = svg.Document(110, 110, view_box=(-5, -5, 110, 110))
placed += [title, badge, note, logo]
placed
```

`place(x, y, at=...)` moves a named point onto a coordinate (or a point: `place(a.center)`, which
converts from `a`'s coordinate space like the setters below); `align(target, at, to=...)` moves it onto a
point of another element, box or `(x, y)`, so `a.align(b, "top", to="bottom")` stacks `a` under `b`.
The names are `center`, the corners `top_left`, `top_right`, `bottom_left` and `bottom_right`, the edge
middles `top_center`, `center_left`, `center_right` and `bottom_center`, and the edges `top`, `bottom`,
`left` and `right` (each edge's middle). Text adds `baseline_left`, `baseline_center` and `baseline_right`,
on the line its letters sit on, so `label.place(x, y, at="baseline_left")` puts text the way SVG's `x`
and `y` do. An unknown name raises a `ValueError` listing the names.

A document's page has the same edges and points: `doc.view_box` is a `ViewBox`, read like a `BBox`
(`doc.view_box.center`, `doc.view_box.top_right`, `doc.view_box.point("bottom")`), and `align(doc, ...)`
lines an element up with the page.

On a turned, skewed or mirrored element, `place(..., at=)` reads the name on the element's own box and
carries it along, the way `rotate(about=)` does: `at="top_left"` is the corner that was the top-left before
it turned, so a tilted sign hangs from its own corner. `align`, `right_of` and the point attributes use the
upright `bbox` instead:

```python
yard = svg.Document(160, 120)
post = yard.rect(70, 20, 8, 90, fill="sienna")
sign = yard.rect(0, 0, 60, 18, rx=3, fill="gold").rotate(15).place(post.top_right, at="top_left")
yard.circle(*post.top_right, 2.5, fill="tomato")
yard
```

### Margins and insets

`box.inset(d)` moves every edge of a box inwards and `box.grow(d)` outwards, with `d` written like CSS
padding: one distance, `(vertical, horizontal)` or `(top, right, bottom, left)`. Both return a box of the
same kind, so `doc.view_box.inset(20)` is the page inside a 20-unit margin. `fit(box, padding=)` keeps that
space clear when scaling into a box (or into a document's page):

```python
poster = svg.Document(240, 140)
frame = poster.rect(*poster.view_box.inset(10), rx=8, fill="none", stroke="steelblue", stroke_width=2)
art = poster.add(svg.paths.star(5, 30, 12, fill="gold")).fit(poster, padding=(22, 60, 46, 60))
label = poster.text("Sale", font_size=14).place(poster.view_box.bottom_center + (0, -24), at="baseline_center")
poster.rect(*label.bbox.grow((2, 6)), rx=4, fill="tomato").to_back()
poster
```

### Beside another element

`right_of`, `left_of`, `below` and `above` put an element next to another one (or a box), `gap=` units away
from its edge. `align=` lines them up across: `"center"` (the default; `"middle"` and `"centre"` say the same), `"top"` or `"bottom"` beside,
`"left"` or `"right"` above and below. `"start"` and `"end"` name the same edges (the top or left, the
bottom or right), the words stacks use, so `below(card, align="end")` and `VStack(..., align="right")` both
line up right edges; a side of the other axis (`below(align="top")`) raises an error saying so. Beside text,
`align="baseline"` sets two texts on one line whatever their sizes:

```python
tag = svg.Document(200, 70)
box = tag.rect(10, 10, 60, 30, rx=4, fill="steelblue")
price = tag.text("42", font_size=28).right_of(box, gap=10)
unit = tag.text("EUR", font_size=12).right_of(price, gap=3, align="baseline")   # sits on price's baseline
tag
```

These moves happen once: moving `card` later leaves the badge where it was. With `keep=True` (on `place`,
`align`, `right_of` and the others) the placement is kept, and the element follows its target whenever the
target moves, until the document is written or measured:

```python
pinned = tag.circle(0, 0, 4, fill="seagreen").below(box, gap=4, keep=True)
box.translate(0, 10)                         # the green dot moves along
print(pinned.top - box.bottom)               # 4.0
tag
```

To scale an element into a box, `el.fit(box, mode=, padding=)` keeps its aspect and centers it ([Layout](layout.md#figures-graphs-pictures-and-documents)).
Drawing order (which element paints over which) is in [Drawing order](documents.md#drawing-order).

Elements also have the box's edges and points as attributes. Reading one gives the edge (a number) or
point of the element's bounds; assigning one moves the element so that edge or point lands there:

```python
card = svg.rect(20, 20, 100, 50, fill="lightsteelblue")
heading = svg.rect(0, 0, 40, 8, fill="navy")
heading.center = card.center              # centered on the card
heading.top = card.top + 4                # then 4 units below the card's top edge
pin = svg.circle(0, 0, 3, fill="tomato")
pin.center = card.bottom_right            # on the card's corner
print(heading.top_left, pin.center)
sheet = svg.Document(140, 90)
sheet += [card, heading, pin]
sheet
```

## Points as vectors

A `Point` is also a vector: `+` and `-` add and subtract, `*` scales, `p.length` (or `abs(p)`) is its
length, `p.angle` its direction (0 to the right, 90 down the page, as `rotate` turns), `p.normalize()` the
same direction at length 1 and `p.rotate(degrees, about=)` a turned copy. Together they build things from
proportions instead of coordinates:

```python
clock = svg.Document(160, 160)
face = clock.circle(*clock.view_box.center, 60, fill="white", stroke="black", stroke_width=3)
hub = face.center
for hour in range(12):
    tick = hub + svg.Point(0, -60).rotate(hour * 30)
    clock.line(*(hub + (tick - hub) * 0.85), *tick, stroke="black", stroke_width=2)
hand = hub + (face.at_angle(-60) - hub).normalize() * 40
clock.line(*hub, *hand, stroke="tomato", stroke_width=4, stroke_linecap="round")
clock
```

### A point on the outline at an angle

`el.at(t)` walks an outline by length; `el.at_angle(degrees)` aims instead: it casts a ray from the
element's center (or from `about=`) and returns where the ray leaves the outline, on any shape, text or
`PathData`. It is exact for circles, ellipses, curves and arcs, under any transform, so labels and
connectors can sit around a shape at even angles:

```python
wheel = svg.Document(220, 160)
blob = wheel.ellipse(110, 80, 70, 40, fill="lightsteelblue").rotate(-15)
for degrees in range(0, 360, 45):
    wheel.circle(*blob.at_angle(degrees), 4, fill="tomato")
wheel
```

## Coordinate spaces

Every group, transform and nested `<svg>` starts a coordinate space of its own: an element's `center`,
edges and `bbox` are measured in its parent's space. Points and edges read from an element remember
that space, and assigning them to another element converts them, so things line up on the page even
when they sit in differently transformed groups:

```python
doc = svg.Document(120, 60)
g1 = doc.add(svg.Group())
g1.translate(50, 0).scale(2)
g2 = doc.add(svg.Group())
g2.translate(0, 100)
a = g1.add(svg.rect(10, 10, fill="steelblue"))
b = g2.add(svg.circle(3, fill="tomato"))
b.center = a.center             # on a's center, page (60, 10)
label = g2.add(svg.rect(20, 4, fill="gold"))
label.top = a.bottom + 4        # 4 units of a's space below a (8 on the page, since g1 doubles)
link = doc.line(a.center_right, b.center_left, stroke="gray")
print(b.center, a.to_page(a.center), b.to_page(b.center))
doc
```

- Arithmetic keeps the space: `a.center + (0, 8)` and `a.bottom + 4` still convert, with the offset
  measured in the space the value was read in. Mixing two spaces (`a.center - b.center`) gives a plain
  value.
- Plain tuples and numbers have no space: `b.center = (5, 5)` is in `b`'s parent's coordinates, as it
  always was.
- Points read from an element still print, compare and unpack as `Point(x, y)`, and edges are floats.
  The numbers are those of the space they were read in (`b.center` above prints `(60, -90)`).
- Shapes built from such points convert too: `line`, `circle`, `ellipse`, `rect`, `image`,
  `polyline` and `polygon` points, path commands (`path.move_to(a.center).line_to(b.top_left)`), and the
  `svg.paths` shapes and functions given a point. A shape that already has a parent converts each point
  at once; one still being built converts when it is added, and then plain numbers and relative
  offsets (`relative=True`) in it count as being in the same space as its points. Shapes keep their sizes (a circle's radius) in the units they
  were given in.
- Edges convert exactly when the two spaces are not rotated or skewed against each other; otherwise the
  edge line is crossed at the element's center.
- Boxes measured on an element (`bbox`, `exact_bbox`, `visual_bbox`) remember the space as well, so
  `b.center = a.bbox.center` and `b.top = a.bbox.bottom` line up too. A box derived from one (`union`)
  and a `BBox` you make yourself have no space.

When you need the numbers, convert explicitly. The page is the document's user space (its `viewBox`
units):

| call | gives |
|---|---|
| `el.to_page(p)` | *p* on the page; a plain *p* is in `el`'s own coordinates (before its `t`) |
| `el.from_page(p)` | a page point in `el`'s own coordinates |
| `el.page_matrix` | the `Matrix` from `el`'s own coordinates to the page |

```python
corner = a.to_page((0, 0))            # a's local origin on the page: (50, 0)
inside = g2.from_page(corner)         # the same spot in g2's coordinates: (50, -100)
print(corner, inside, a.page_matrix)
```

## Typing your own helpers

`svg.types` names every input form the API accepts (`svg.types.PointLike`, `ColorLike`, `LengthLike`,
`AngleLike`, `PathDataLike`, ...), so a helper that forwards to svgwriter takes exactly what svgwriter
takes: `def badge(at: svg.types.PointLike, fill: svg.types.ColorLike) -> svg.Group`.

## Units and angles

Plain numbers are user units (CSS pixels, 96 per inch). Lengths such as `svg.mm(5)` or `2 * svg.inch` and
angles such as `svg.deg(30)` carry their unit and combine across units; see the [Units guide](units.md).

## Many elements from arrays

`svg.batch` builds many shapes from arrays in one call; scalars apply to all and arrays give one value
each, like numpy broadcasting. Colors can be names, one color, or an `(n, 3|4)` array:

```python
import numpy as np

xs = np.linspace(0, 100, 50)
cloud = svg.batch.circles(xs, 50 + 20 * np.sin(xs / 10), 2, fill=np.random.rand(50, 3))
dots = cloud.items                       # ordinary elements, when you need to edit one by one
cloud
```

See [Performance and batches](batches.md) for every factory.

## Matrices and numpy

```python
import numpy as np

m = svg.Matrix.rotate(90) @ svg.Matrix.scale(2)
points = np.array([[1.0, 0.0], [0.0, 1.0]])
print((m @ points).round(6))         # maps (..., 2) arrays in one step
print(m.map(1, 0), m.map(points).round(6))   # the same as a method: a point, a pair or an array
print(svg.Matrix.rotate(90, about=(5, 5)).map(10, 5))  # rotate about a point, like el.rotate(about=)
print(np.asarray(m).shape)           # (3, 3) homogeneous matrix
```
