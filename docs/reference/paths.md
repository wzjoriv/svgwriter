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
| `callout` | `callout(x, y, width, height, *, tail, corner_radius=8)` | `Path` |
| `arrow` | `arrow(x1, y1, x2, y2, head=10)` | `Path` |
| `grid` | `grid(x, y, width, height, *, rows, cols)` or `*, spacing` | `Path` |
| `spiral` | `spiral(cx, cy, *, turns, start_radius, end_radius)` | `Path` |
| `wave` | `wave(x, y, width, *, amplitude, wavelength, kind="sine")` | `Path` |

```python
import svgwriter as svg
from svgwriter import paths

doc = svg.Document(240, 120)
doc += paths.callout(10, 10, 120, 50, tail=(40, 100), fill="white", stroke="black")
doc += paths.heart(180, 40, 50, fill="crimson")
doc += paths.wave(10, 100, 220, amplitude=6, wavelength=40, stroke="steelblue")
badge = paths.regular_polygon(180, 85, 14, 6, corner_radius=3, fill="gold")
cutout = badge - paths.cross(180, 85, 14)
```

Presets carry a [theme role](../guides/themes.md), so they follow the document theme: registered shapes
are `shape` (filled with the palette's primary color), `callout` is `box`, `arrow` is `arrow.line`, `grid`
is `grid`, `spiral` and `wave` are `line`; `outline`, `dashed_line` and `dot`
are `outline`, `line` and `dot`. Presentation keywords you pass go into the inline
`style`, so they win over the role. `grid`, `spiral` and `wave` return open paths with `fill="none"`.
`wave` takes `kind="sine"` (smooth cubic segments), `"square"`, `"triangle"` or `"sawtooth"`.

## Parametric stars, polygons and arcs

A parametric shape is a path that keeps the numbers it was drawn from. `paths.star(..., parametric=True)`
and `paths.regular_polygon(..., parametric=True)` build one, `paths.Star.create` and `paths.Arc.create`
take every parameter, and `paths.Star` and `paths.Arc` are live views on an existing one: assigning a
parameter redraws the path. `paths.parametric(element)` returns the right view, or None for any other
element. Angles are in degrees. The result is an ordinary path, so every export format draws it.

```python
import svgwriter as svg
from svgwriter import paths

doc = svg.Document(200, 100)
logo = doc.add(paths.star(50, 50, 30, 12, 5, parametric=True, fill="gold"))
hexagon = doc.add(paths.regular_polygon(150, 50, 25, 6, parametric=True, fill="teal"))

star = paths.parametric(logo)
star.sides = 7                          # 7 tips, redrawn
star.rounded = 0.2                      # smooth corners
pie = doc.add(paths.Arc.create(100, 80, 15, 15, start=0, end=270, fill="tomato"))
paths.Arc(pie).kind = "chord"
print(star.sides, round(star.angle), paths.parametric(hexagon).flatsided)
```

`corner_radius` does not combine with `parametric=True`; set `rounded` instead. The parameters are stored
under Inkscape's names, so the shapes stay editable with Inkscape's star and ellipse tools, and stars and
arcs drawn in Inkscape come back as parametric shapes (see [Inkscape files](../guides/inkscape.md)).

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
.. automodule:: svgwriter.library.registry
   :members:
```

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
