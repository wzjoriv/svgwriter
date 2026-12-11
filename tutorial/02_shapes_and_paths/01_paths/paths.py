"""# Paths

You will build: a trail map with a winding route and an arrow at its end, and a pie chart drawn with arcs.

Run it from this folder with ``python paths.py``, or open ``paths.ipynb``.
"""

import math

import svgwriter as svg

# %% [markdown]
# A map background: grass, a lake and a few trees.

# %%
WIDTH, HEIGHT = 360, 224
FONT = "Arial, Helvetica, sans-serif"
trail = svg.Document(WIDTH, HEIGHT)
trail.rect(0, 0, WIDTH, HEIGHT, rx=16, fill="#ecfccb")
trail.ellipse(260, 55, 60, 30, fill="#7dd3fc")
for x, y in ((60, 60), (90, 45), (120, 70), (250, 190), (290, 175)):
    trail.add(svg.paths.regular_polygon(x, y, 12, 3, fill="#4d7c0f"))
trail

# %% [markdown]
# `trail.path()` starts an empty path and each step adds to it. `move_to` puts the pen at the start;
# `curve_to(x1, y1, x2, y2, x, y)` curves to `(x, y)`, pulled towards the two control points before it; and
# `smooth_curve_to` carries on without a kink.

# %%
path = (
    trail.path(fill="none", stroke="#b45309", stroke_width=4, stroke_dasharray="10 6", stroke_linecap="round")
    .move_to(30, 200)
    .curve_to(90, 220, 110, 130, 170, 140)
    .smooth_curve_to(220, 70, 280, 126)
)
trail

# %% [markdown]
# A marker puts a shape on the end of a line: `marker_end="arrow"` adds an arrow head in the line's colour to
# show where the route goes.

# %%
path.marker_end = "arrow"
trail.circle(30, 200, 7, fill="#b45309")
summit = trail.add(svg.paths.star(306, 124, 12, points=5, fill="#dc2626"))
label = trail.text("Summit", font_size=13, font_family=FONT, fill="#7f1d1d")
label.bottom_center = summit.top_center - (0, 4)
trail

# %% [markdown]
# ## A pie chart
#
# A slice is a line out from the centre, an arc along the rim and a line back. `arc_to(rx, ry, end)` draws the
# arc; `large=True` picks the long way round, needed only for a slice over half the pie. `rim` works out where a
# slice meets the rim.

# %%
SHARES = {"Rent": (0.45, "#6366f1"), "Food": (0.25, "#f59e0b"), "Travel": (0.18, "#10b981"),
          "Other": (0.12, "#94a3b8")}
CX, CY, R = 120, 120, 90


def rim(fraction: float) -> tuple[float, float]:
    """The point on the rim a *fraction* of the way round, starting at the top."""
    angle = 2 * math.pi * fraction - math.pi / 2
    return CX + R * math.cos(angle), CY + R * math.sin(angle)


pie = svg.Document(360, 240)
pie.rect(0, 0, 360, 240, rx=16, fill="white")
start = 0.0
for share, color in SHARES.values():
    slice_ = pie.path(fill=color, stroke="white", stroke_width=3).move_to((CX, CY)).line_to(rim(start))
    slice_.arc_to(R, R, rim(start + share), large=share > 0.5).close()
    start += share
pie

# %% [markdown]
# A legend finishes the chart: a swatch per slice, 34 units apart, with its name lined up beside it (lesson
# 1.3).

# %%
for row, (name, (share, color)) in enumerate(SHARES.items()):
    swatch = pie.rect(240, 48 + row * 34, 16, 16, rx=4, fill=color)
    label = pie.text(f"{name}  {share:.0%}", font_size=15, font_family=FONT, fill="#334155")
    label.center_left = swatch.center_right + (8, 0)
pie

# %% [markdown]
# Save both. Next: [2.2 Measuring](../02_measuring/measuring.py) measures paths and finds points on them.

# %%
trail.save("01_trail.svg")
pie.save("01_pie.svg")
