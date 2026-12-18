"""# Transforms

You will build: a potted flower whose petals are one petal and its linked clones turned round the center,
whose two leaves are one leaf and its mirror image, and whose pot is drawn once and moved into place. Then a
row of playing cards tilted in 3D.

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
# turns counterclockwise; `about` is the point it turns around, here where the leaf meets the stem.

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
# Draw one petal straight above the flower's center.

# %%
petal = doc.ellipse(FLOWER[0], FLOWER[1] - 45, 14, 38, fill=svg.LinearGradient.vertical("#f472b6", "#7c3aed"))
doc

# %% [markdown]
# Eleven more, each turned a further 30 degrees about the center, make a ring of twelve. These are linked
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
# `place(x, y)` moves a shape so its center lands on a point. The pot is drawn around (0, 0), where it is easy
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
# ## Turning in 3D
#
# `rotate` turns a shape flat on the page. `rotate_y` turns it about an upright line, like a door on its hinge,
# and `rotate_x` tips it forwards or back. `perspective(distance)` then views it from that far in front of the
# page: the side that comes towards you grows. Each card is one group, turned as a whole.


# %%
def card(name: str, fill: str = "#eef2ff") -> svg.Group:
    """A small card with *name* on it."""
    face = svg.group()
    face.rect(0, 0, 90, 120, rx=10, fill=fill, stroke="#4338ca", stroke_width=2)
    face.text(name, x=45, y=66, font_size=16, text_anchor="middle", fill="#312e81",
              font_family="Arial, Helvetica, sans-serif")
    return face


flat = card("flat")
door = card("rotate_y").rotate_y(45).perspective(300)
tipped = card("rotate_x").rotate_x(45).perspective(300)
both = card("both").rotate_x(25).rotate_y(-35).perspective(300)
cards = svg.Document()
cards += svg.HStack(flat, door, tipped, both, gap=24, padding=20, align="center")
cards

# %% [markdown]
# A card turned more than 90 degrees shows its back. `backface_visible = False` hides a shape whose back faces
# you, so a front and a back stacked together make a card that flips: here turned 30 and 150 degrees.

# %%
def flip_card(turn: float) -> svg.Group:
    """A two-sided card turned *turn* degrees about its upright middle."""
    front, back = card("front"), card("back", fill="#fef3c7")
    back.rotate_y(180)
    front.backface_visible = back.backface_visible = False
    return svg.group(back, front).rotate_y(turn).perspective(300)


flips = svg.Document()
flips += svg.HStack(flip_card(30), flip_card(150), gap=24, padding=20, align="center")
flips

# %% [markdown]
# Save an SVG and a PNG at twice the size. Next: [1.4 Alignment and points](../04_alignment/alignment.py) lines shapes
# up with each other.

# %%
doc.save("03_transforms.svg")
doc.save("03_transforms.png", scale=2)
cards.save("03_cards_3d.svg")
