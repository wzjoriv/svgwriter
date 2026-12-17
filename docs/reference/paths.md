# Composite shapes and effects

Presets that build a ready-to-draw element from a few numbers: shapes and lines. Shadows, glows and
markers are in the [preset libraries](presets.md). Every preset forwards keyword arguments to the element it builds, so `fill=`, `stroke=` and
`id=` work as they do on the plain classes, and the result takes transforms, `place(...)` and boolean
operations like any other element.

| Preset | Signature | Returns |
| --- | --- | --- |
| `star` | `star(cx, cy, outer, inner=None, points=5, *, corner_radius=0, parametric=False)` | `Polygon`, or `Path` when rounded or parametric |
| `regular_polygon` | `regular_polygon(cx, cy, r, sides, *, rotation=0, corner_radius=0, parametric=False)` | `Polygon`, or `Path` when rounded or parametric |
| `gear` | `gear(cx, cy, radius, teeth=12)` | `Polygon` |
| `heart` | `heart(cx, cy, size)` | `Path` |
| `cross` | `cross(cx, cy, size, *, thickness=None)` | `Polygon` |
| `rounded_rect` | `rounded_rect(x, y, width, height, *, radius=0)` | `Path` |
| `callout` | `callout(x, y, width, height, *, tail, shape="speech", corner_radius=8)` | `Path` |
| `arrow` | `arrow(x1, y1, x2, y2, head=10)` | `Path` |
| `grid` | `grid(x, y, width, height, *, rows, cols)` or `*, spacing` | `Path` |
| `spiral` | `spiral(cx, cy, *, turns, start_radius, end_radius)` | `Path` |
| `wave` | `wave(x, y, width, *, amplitude, wavelength, kind="sine")` | `Path` |

`doc.paths` reaches the same shapes and adds the result where the document is building: `doc.paths.heart(...)`
is `doc.add(svg.paths.heart(...))`, and every group has it too (`group.paths.star(...)`). Shape classes
and shapes you register appear there as well, and editors see each shape's arguments and result.

```python
import svgwriter as svg
from svgwriter import paths

doc = svg.Document(240, 120)
doc.paths.callout(10, 10, 120, 50, tail=(40, 100), fill="white", stroke="black")
doc.paths.heart(180, 40, 50, fill="crimson")
doc.paths.wave(10, 100, 220, amplitude=6, wavelength=40, stroke="steelblue")
badge = paths.regular_polygon(180, 85, 14, 6, corner_radius=3, fill="gold")
cutout = badge - paths.cross(180, 85, 14)
```

`rounded_rect` takes one `radius` for every corner or four, `(top_left, top_right, bottom_right,
bottom_left)`; radii that do not fit shrink together, as CSS `border-radius` does, so a large radius gives a
pill.

```python
import svgwriter as svg

doc = svg.Document(200, 60)
card = doc.paths.rounded_rect(10, 10, 80, 40, radius=8, fill="white", stroke="black")
tab = doc.paths.rounded_rect(110, 10, 80, 40, radius=(12, 12, 0, 0), fill="steelblue")
pill = doc.paths.rounded_rect(10, 52, 180, 6, radius=100, fill="gold")
```

Presets carry a [theme role](../guides/themes.md), so they follow the document theme: registered shapes
are `shape` (filled with the palette's primary color), `callout` is `box`, `arrow` is `arrow.line`, `grid`
is `grid`, `spiral` and `wave` are `line`; `outline`, `dashed_line` and `dot`
are `outline`, `line` and `dot`. Presentation keywords you pass go into the inline
`style`, so they win over the role. `grid`, `spiral` and `wave` return open paths with `fill="none"`.
`wave` takes `kind="sine"` (smooth cubic segments), `"square"`, `"triangle"` or `"sawtooth"`.

## Shapes that keep their parameters

The lowercase functions draw plain shapes. The classes `paths.Star`, `paths.Arc`, `paths.RegularPolygon`,
`paths.Gear`, `paths.Arrow`, `paths.Heart`, `paths.Spiral`, `paths.Wave`, `paths.Cross` and `paths.RoundedRect`
take the same arguments and keep them: assigning one (`gear.teeth = 8`) redraws the shape, and they are
[components](../guides/components.md), so a saved file opens as the class again. Each is an ordinary
path or polygon, so every export format draws it. `paths.star(..., parametric=True)` and
`paths.regular_polygon(..., parametric=True)` return a `Star`. Angles are in degrees.

```python
import svgwriter as svg
from svgwriter import paths

doc = svg.Document(200, 100)
star = doc.paths.Star(50, 50, 30, 12, sides=5, fill="gold")
hexagon = doc.paths.regular_polygon(150, 50, 25, 6, parametric=True, fill="teal")
wheel = doc.paths.Gear(150, 50, 12, teeth=8, fill="slategray")

star.sides = 7                          # 7 tips, redrawn
star.rounded = 0.2                      # smooth corners
wheel.teeth = 10
pie = doc.paths.Arc(100, 80, 15, 15, start=0, end=270, fill="tomato")
pie.kind = "chord"
print(star.sides, round(star.angle), hexagon.flatsided, wheel.to_params())
```

`Star` and `Arc` store their parameters under Inkscape's names too, so they stay editable with Inkscape's
star and ellipse tools. Opening a file reads a star or arc drawn in Inkscape as a `Star` or `Arc`;
`paths.parametric(path)` does the same in place for a path built or read some other way (None for any other
element).

`corner_radius` does not combine with `parametric=True`; set `rounded` instead (see also
[Inkscape files](../guides/inkscape.md)).

## Your own presets

A shape preset is a function that returns an element. Decorating it with `@svg.registry.shape`
registers it under the function's name (or `name=`) beside the built-in shapes (the list behind `svgwriter shapes`), and checks at call time
that it really returns an element. A taken name raises `ValueError` naming the function that owns it,
built-in shapes included; `replace=True` replaces one on purpose. `svg.registry.shape(role="shape")`
gives the built elements a theme role; `role=None` leaves them unthemed.

```python
import svgwriter as svg


@svg.registry.shape
def badge(cx: float, cy: float, r: float, **kwargs: object) -> svg.Group:
    ring = svg.Circle(cx, cy, r, fill="none", stroke="black")
    dot = svg.Circle(cx, cy, r / 3, **kwargs)
    return svg.Group(ring, dot)


print("badge" in svg.registry.shape.list(), badge(10, 10, 6, fill="gold").tag)
make = svg.registry.shape.get("badge")
svg.registry.shape.unregister("badge")
```

Follow the conventions of the built-in presets so yours feel the same: position and size as
positional arguments, options as keyword-only arguments, and style attributes passed through
`**kwargs` to the element. A package can publish presets by defining them with `svg.registry.shape` in a
module; importing that module registers them. `svg.registry.shape.get(name)` then looks a preset up by
name, and `svg.registry.shape.list()` lists everything available. Animation presets work the same way
(see the [animation guide](../guides/animation.md)), and so do patterns, filters, gradients, markers and
effects (see the [Presets guide](../guides/presets.md)).

## Preset functions

```{eval-rst}
.. automodule:: svgwriter.library.paths
   :members:
```

## Graphs

networkx, igraph and rustworkx graphs as node-link diagrams; see [Graphs](../guides/documents.md#graphs).

```{eval-rst}
.. automodule:: svgwriter.library.graphs
   :members:
```

## Maps and geometry

GeoJSON and shapely geometries as shapes, and drawings as geometries; see
[Maps and geometry](../guides/documents.md#maps-and-geometry).

```{eval-rst}
.. automodule:: svgwriter.library.geo
   :members:
```

## Equations

LaTeX, MathML and AsciiMath typeset as equation groups (`svg.math`; `svg.latex` is `svg.math.latex`);
see [Equations](../guides/equations.md).

```{eval-rst}
.. automodule:: svgwriter.library.math

.. autofunction:: svgwriter.library.math.latex
.. autofunction:: svgwriter.library.math.mathml
.. autofunction:: svgwriter.library.math.asciimath
.. autoclass:: svgwriter.library.math.Equation
   :members:
```
