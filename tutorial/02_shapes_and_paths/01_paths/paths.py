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
# `trail.path()` draws a path step by step: move to the start, then curve from point to point.

# %%
path = (
    trail.path(fill="none", stroke="#b45309", stroke_width=4, stroke_dasharray="10 6", stroke_linecap="round")
    .move_to(30, 200)
    .curve_to(90, 220, 110, 130, 170, 140)
    .smooth_curve_to(220, 70, 300, 130)
)
trail

# %% [markdown]
# A marker puts a shape on the ends of a line: an arrow head shows where the route goes.

# %%
path.marker_end = svg.markers.arrow(4, color="#b45309")
trail.circle(30, 200, 7, fill="#b45309")
trail.add(svg.paths.star(300, 130, 12, points=5, fill="#dc2626"))
trail.text("Summit", x=300, y=112, font_size=13, text_anchor="middle", font_family=FONT, fill="#7f1d1d")
trail

# %% [markdown]
# ## A pie chart
#
# A slice is a line out from the centre, an arc along the rim and a line back. `arc_to` draws the arc.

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
    slice_ = pie.path(fill=color, stroke="white", stroke_width=3).move_to(CX, CY).line_to(*rim(start))
    slice_.arc_to(R, R, *rim(start + share), large=share > 0.5).close()
    start += share
pie

# %% [markdown]
# A legend finishes the chart.

# %%
for row, (name, (share, color)) in enumerate(SHARES.items()):
    y = 60 + row * 34
    pie.rect(240, y - 12, 16, 16, rx=4, fill=color)
    pie.text(f"{name}  {share:.0%}", x=264, y=y + 1, font_size=15, font_family=FONT, fill="#334155")
pie

# %% [markdown]
# Save both. Next: [2.2 Measuring](../02_measuring/measuring.py) measures paths and finds points on them.

# %%
trail.save("01_trail.svg")
pie.save("01_pie.svg")
