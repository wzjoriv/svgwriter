"""# Measuring

You will build: a trail with a marker every kilometer, and a lake that knows which campsites are on its shore.

Run it from this folder with ``python measuring.py``, or open ``measuring.ipynb``.
"""

import numpy as np

import svgwriter as svg

# %% [markdown]
# A winding trail and a lake. Keep both in variables: they are measured and tested below.

# %%
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(360, 240)
doc.rect(0, 0, 360, 240, rx=16, fill="#ecfccb")
lake = doc.ellipse(250, 70, 80, 42, fill="#7dd3fc")
trail = (doc.path(fill="none", stroke="#b45309", stroke_width=4, stroke_linecap="round")
         .move_to(30, 200).curve_to(90, 220, 110, 130, 170, 150).smooth_curve_to(250, 230, 330, 180))
doc

# %% [markdown]
# `length` is how long the trail is, measured along its curves rather than in a straight line.

# %%
length = trail.length
print(f"the trail is {length:.0f} units long")

# %% [markdown]
# `at_length(d)` finds the point `d` units along the trail. If 60 units is one kilometer, a numbered marker goes
# every 60 units, its number centered on it as in lesson 1.4.

# %%
KM = 60
for km in range(1, int(length // KM) + 1):
    spot = trail.at_length(km * KM)
    doc.circle(spot, r=9, fill="white", stroke="#b45309", stroke_width=2)
    doc.text(str(km), font_size=11, font_family=FONT).center = spot
doc

# %% [markdown]
# `contains` tests points against a shape, many at once. Forty spots near the lake are picked at random as
# campsites; the ones that fall in the water are grayed out, the dry ones stay green.

# %%
rng = np.random.default_rng(3)
camps = rng.uniform((160, 20), (340, 120), size=(40, 2))
wet = lake.contains(camps)
for (x, y), in_lake in zip(camps, wet, strict=True):
    doc.circle((x, y), r=3, fill="#64748b" if in_lake else "#15803d")
print(f"{wet.sum()} of {len(camps)} campsites are in the lake")
doc

# %% [markdown]
# Save it. Next: [2.3 Booleans](../03_booleans/booleans.py) merges and cuts shapes.

# %%
doc.save("02_measuring.svg")
