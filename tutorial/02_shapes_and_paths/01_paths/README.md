# Paths

You will build: a trail map with a winding route and an arrow at its end, and a pie chart drawn with arcs.

Run it from this folder with ``python paths.py``, or open ``paths.ipynb``.

```python
import math

import svgwriter as svg
```

A map background: grass, a lake and a few trees.

```python
WIDTH, HEIGHT = 360, 224
FONT = "Arial, Helvetica, sans-serif"
trail = svg.Document(WIDTH, HEIGHT)
trail.rect(0, 0, WIDTH, HEIGHT, rx=16, fill="#ecfccb")
trail.ellipse(260, 55, 60, 30, fill="#7dd3fc")
for x, y in ((60, 60), (90, 45), (120, 70), (250, 190), (290, 175)):
    trail.add(svg.paths.regular_polygon(x, y, 12, 3, fill="#4d7c0f"))
trail
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="360"></p>

`trail.path()` starts an empty path and each step adds to it. `move_to` puts the pen at the start;
`curve_to(x1, y1, x2, y2, x, y)` curves to `(x, y)`, pulled towards the two control points before it; and
`smooth_curve_to` carries on without a kink.

```python
path = (
    trail.path(fill="none", stroke="#b45309", stroke_width=4, stroke_dasharray="10 6", stroke_linecap="round")
    .move_to(30, 200)
    .curve_to(90, 220, 110, 130, 170, 140)
    .smooth_curve_to(220, 70, 280, 126)
)
trail
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="360"></p>

A marker puts a shape on the end of a line: `marker_end="arrow"` adds an arrow head in the line's colour to
show where the route goes.

```python
path.marker_end = "arrow"
trail.circle(30, 200, 7, fill="#b45309")
summit = trail.add(svg.paths.star(306, 124, 12, points=5, fill="#dc2626"))
trail.text("Summit", font_size=13, font_family=FONT, fill="#7f1d1d").above(summit, gap=4)
trail
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="360"></p>

## A pie chart

A slice is a line out from the centre, an arc along the rim and a line back. `arc_to(rx, ry, end)` draws the
arc; `large=True` picks the long way round, needed only for a slice over half the pie. `rim` works out where a
slice meets the rim.

```python
SHARES = {"Rent": (0.45, "#6366f1"), "Food": (0.25, "#f59e0b"), "Travel": (0.18, "#10b981"),
          "Other": (0.12, "#94a3b8")}
CX, CY, R = 120, 120, 90


def rim(fraction: float) -> tuple[float, float]:
    """The point on the rim a *fraction* of the way round, starting at the top."""
    angle = 2 * math.pi * fraction - math.pi / 2
    return CX + R * math.cos(angle), CY + R * math.sin(angle)


pie = svg.Document(360, 240)
pie.rect(0, 0, 360, 240, rx=16, fill="white")
slices = pie.group()
start = 0.0
for share, color in SHARES.values():
    slice_ = slices.path(fill=color, stroke="white", stroke_width=3).move_to((CX, CY)).line_to(rim(start))
    slice_.arc_to(R, R, rim(start + share), large=share > 0.5).close()
    start += share
pie
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="360"></p>

A legend finishes the chart, placed as you would describe it (lesson 1.3): a column of swatches 30 units right
of the pie, each 18 units under the one before, with its name 8 units to its right.

```python
previous = None
for name, (share, color) in SHARES.items():
    swatch = pie.rect(width=16, height=16, rx=4, fill=color)
    if previous is None:
        swatch.align(slices, "top_left", to="top_right", offset=(30, 24))
    else:
        swatch.below(previous, gap=18, align="left")
    pie.text(f"{name}  {share:.0%}", font_size=15, font_family=FONT, fill="#334155").right_of(swatch, gap=8)
    previous = swatch
pie
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="360"></p>

Save both. Next: [2.2 Measuring](../02_measuring/) measures paths and finds points on them.

```python
trail.save("01_trail.svg")
pie.save("01_pie.svg")
```
