"""# Transforms

You will build: a potted flower whose petals are one petal turned round the centre, whose two leaves are one
leaf and its mirror image, and whose pot is drawn once and moved into place.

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
# Draw one petal straight above the flower's centre. `svg.ellipse` makes a shape without drawing it, so it can
# be copied as often as needed.

# %%
petal = svg.ellipse(FLOWER[0], FLOWER[1] - 45, 14, 38, fill=svg.LinearGradient.vertical("#f472b6", "#7c3aed"))
doc.add(petal.clone())
doc

# %% [markdown]
# Eleven more copies, each turned a further 30 degrees about the centre, make a ring of twelve. A yellow disc
# covers the middle.

# %%
for i in range(1, PETALS):
    doc.add(petal.clone()).rotate(360 * i / PETALS, about=FLOWER)
doc.circle(FLOWER, r=24, fill="#fde047")
doc

# %% [markdown]
# `place(x, y)` moves a shape so its centre lands on a point. The pot is drawn around (0, 0), where it is easy
# to think about, then placed at the foot of the stem.

# %%
pot = svg.polygon([(-40, -25), (40, -25), (30, 25), (-30, 25)], fill="#c2410c")
doc.add(pot.place(160, 295))
doc

# %% [markdown]
# A label 8 units under the pot. Setting a shape's `top` like this is the subject of the next lesson.

# %%
label = doc.text("bloom", x=WIDTH / 2, text_anchor="middle", font_size=18, fill="#166534",
                 font_family="Arial, Helvetica, sans-serif")
label.top = pot.bottom + 8
doc

# %% [markdown]
# Save an SVG and a PNG at twice the size. Next: [1.3 Alignment and points](../03_alignment/alignment.py) lines shapes
# up with each other.

# %%
doc.save("02_transforms.svg")
doc.save("02_transforms.png", scale=2)
