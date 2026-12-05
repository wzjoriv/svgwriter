"""# Transforms

You will build: a flower badge: one petal turned into a ring, one corner mirrored into a frame and a
name tag moved into place.

Run it from this folder with ``python transforms.py``, or open ``transforms.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# Start with a dark rounded tile.

# %%
WIDTH, HEIGHT = 480, 300
CENTER = (WIDTH / 2, HEIGHT / 2)
FLOWER = (WIDTH / 2, HEIGHT / 2 - 16)
PETALS = 12

doc = svg.Document(WIDTH, HEIGHT)
doc.rect(0, 0, WIDTH, HEIGHT, rx=24, fill="#0f172a")
doc

# %% [markdown]
# Draw one petal above the flower's centre. `svg.ellipse` makes a shape without drawing it; `doc.add` puts a copy
# (`clone()`) on the page, so the original stays free to copy again.

# %%
petal = svg.ellipse(FLOWER[0], FLOWER[1] - 60, 16, 50, fill=svg.LinearGradient.vertical("#f472b6", "#7c3aed"))
doc.add(petal.clone())
doc

# %% [markdown]
# `rotate(angle, about=point)` turns a shape around a point. Eleven more copies, each
# turned a further 30 degrees, make a ring of twelve.

# %%
for i in range(1, PETALS):
    doc.add(petal.clone()).rotate(360 * i / PETALS, about=FLOWER)
doc.circle(FLOWER, r=30, fill="#fde047")
doc

# %% [markdown]
# `flip_x` and `flip_y` mirror a shape across a point, here the middle of the page: one corner bracket
# becomes a frame of four.

# %%
corner = svg.polyline([(24, 64), (24, 24), (64, 24)], fill="none", stroke="#38bdf8", stroke_width=4)
doc += [
    corner,
    corner.clone().flip_x(about=CENTER),
    corner.clone().flip_y(about=CENTER),
    corner.clone().flip_x(about=CENTER).flip_y(about=CENTER),
]
doc

# %% [markdown]
# `place(x, y)` moves a shape so its centre lands on a point. `svg.rect(110, 28)` is a 110 by 28 box at (0, 0);
# placed, it becomes a name tag at the bottom.

# %%
tag = svg.rect(110, 28, rx=14, fill="#f8fafc")
doc += tag.place(WIDTH / 2, HEIGHT - 34)
doc.text("bloom", x=WIDTH / 2, y=HEIGHT - 29, font_size=15, text_anchor="middle", fill="#0f172a",
         font_family="Arial, Helvetica, sans-serif")
doc

# %% [markdown]
# Save an SVG and a PNG at twice the size. Next: [1.3 Alignment and points](../03_alignment/alignment.py) lines shapes
# up with each other.

# %%
doc.save("02_transforms.svg")
doc.save("02_transforms.png", scale=2)
