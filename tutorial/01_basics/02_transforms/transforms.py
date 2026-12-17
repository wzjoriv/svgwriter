"""# Transforms

You will build: a potted flower whose petals are one petal and its linked clones turned round the centre,
whose two leaves are one leaf and its mirror image, and whose pot is drawn once and moved into place.

Run it from this folder with ``python transforms.py``, or open ``transforms.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# Start with a light tile and a green stem. `FLOWER` is the point the petals will turn around.

# %%
WIDTH, HEIGHT = 320, 360
FLOWER = (160, 110)
PETALS = 12

doc = svg.Document(WIDTH, HEIGHT)
doc.rect(0, 0, WIDTH, HEIGHT, rx=24, fill="#f0fdf4")
doc.line(FLOWER, (160, 290), stroke="#15803d", stroke_width=6)
doc

# %% [markdown]
# One leaf: an ellipse to the right of the stem, tilted up with `rotate(angle, about=point)`. A negative angle
# turns anticlockwise; `about` is the point it turns around, here where the leaf meets the stem.

# %%
leaf = svg.ellipse(190, 230, 30, 11, fill="#22c55e")
leaf.rotate(-30, about=(160, 230))
doc.add(leaf)
doc

# %% [markdown]
# `flip_x(about=point)` mirrors a shape left to right across a point. A mirrored copy (`clone()`) of the leaf
# gives the other side of the stem.

# %%
doc.add(leaf.clone().flip_x(about=(160, 230)))
doc

# %% [markdown]
# Draw one petal straight above the flower's centre.

# %%
petal = doc.ellipse(FLOWER[0], FLOWER[1] - 45, 14, 38, fill=svg.LinearGradient.vertical("#f472b6", "#7c3aed"))
doc

# %% [markdown]
# Eleven more, each turned a further 30 degrees about the centre, make a ring of twelve. These are linked
# clones, `clone(linked=True)`: each one shows the first petal rather than holding a copy of it. A yellow disc
# covers the middle.

# %%
for i in range(1, PETALS):
    doc.add(petal.clone(linked=True)).rotate(360 * i / PETALS, about=FLOWER)
doc.circle(FLOWER, r=24, fill="#fde047")
doc

# %% [markdown]
# Because the clones are linked, changing the first petal changes all twelve. The leaf's mirror image, a plain
# `clone()`, is a separate shape, so the leaf would change alone.

# %%
petal.fill = svg.LinearGradient.vertical("#93c5fd", "#4338ca")
doc

# %% [markdown]
# `place(x, y)` moves a shape so its centre lands on a point. The pot is drawn around (0, 0), where it is easy
# to think about, then placed at the foot of the stem.

# %%
pot = svg.polygon([(-40, -25), (40, -25), (30, 25), (-30, 25)], fill="#c2410c")
doc.add(pot.place(160, 295))
doc

# %% [markdown]
# A label 8 units under the pot: `below` says where it goes, so no coordinates are needed. Placing shapes
# next to each other like this is the subject of the next lesson.

# %%
label = doc.text("bloom", font_size=18, fill="#166534", font_family="Arial, Helvetica, sans-serif")
label.below(pot, gap=8)
doc

# %% [markdown]
# Save an SVG and a PNG at twice the size. Next: [1.3 Alignment and points](../03_alignment/alignment.py) lines shapes
# up with each other.

# %%
doc.save("02_transforms.svg")
doc.save("02_transforms.png", scale=2)
