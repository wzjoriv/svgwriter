"""# Project: a name badge

You will build: a conference name badge with a coloured header, a round photo spot with initials, a name and
role lined up under it, and a ring of little stars round the photo, using only what this module taught.

Run it from this folder with ``python name_badge.py``, or open ``name_badge.ipynb``.

Skills from this module: shapes and text (lesson 1), `rotate` and `place` (lesson 2), and lining shapes up with
`center`, `top` and friends (lesson 3).
"""

import svgwriter as svg

# %% [markdown]
# Choose the words and colours first, so the rest of the code never needs to change.

# %%
NAME, ROLE, EVENT = "Ada Lovelace", "Speaker", "PyCon 2026"
MAIN, LIGHT, INK = "#0f766e", "#ccfbf1", "#0f172a"
FONT = "Arial, Helvetica, sans-serif"
WIDTH, HEIGHT = 240, 330

# %% [markdown]
# The card: a white rounded rectangle with a slot for the lanyard and a coloured header band. The header is
# rounded at every corner, so a plain band along its bottom squares off the bottom corners. Each piece is placed
# from the one before it: the slot 20 units into the card, the event name under the slot.

# %%
doc = svg.Document(WIDTH, HEIGHT)
card = doc.rect(4, 4, WIDTH - 8, HEIGHT - 8, rx=16, fill="white", stroke="#cbd5e1", stroke_width=2)
header = doc.rect(4, 4, WIDTH - 8, 130, rx=16, fill=MAIN)
band = doc.rect(width=header.bbox.width, height=40, fill=MAIN)
band.bottom_left = header.bottom_left
slot = doc.rect(60, 10, rx=5, fill="white")
slot.center = card.top_center + (0, 20)
event = doc.text(EVENT, font_size=16, font_weight="bold", fill="white", font_family=FONT)
event.top_center = slot.bottom_center + (0, 12)
doc

# %% [markdown]
# The photo spot sits on the edge of the header: its centre goes on the header's bottom edge.
# The initials go in its centre.

# %%
photo = doc.circle(44, fill=LIGHT, stroke="white", stroke_width=6)
photo.center = (header.center.x, header.bottom)
initials = "".join(word[0] for word in NAME.split())
doc.text(initials, font_size=32, font_weight="bold", fill=MAIN, font_family=FONT).center = photo.center
doc

# %% [markdown]
# The name goes 30 units under the photo (room for the stars later) and the role 6 units under the name, both centred on the card.

# %%
name = doc.text(NAME, font_size=22, font_weight="bold", fill=INK, font_family=FONT)
name.center = photo.center
name.top = photo.bottom + 30
role = doc.text(ROLE.upper(), font_size=13, letter_spacing=3, fill=MAIN, font_family=FONT)
role.center = name.center
role.top = name.bottom + 6
doc

# %% [markdown]
# A ring of stars round the photo: each star is placed 60 units straight above the photo's centre and turned
# about that centre with `rotate`, a further 30 degrees each time.

# %%
STARS = 12
for index in range(STARS):
    star = svg.paths.star(0, 0, 6, 2.6, fill="#f59e0b")
    doc += star.place(photo.center - (0, 60)).rotate(index * 360 / STARS, about=photo.center)
doc

# %% [markdown]
# A pill 18 units under the role says where to go, with a thin line on each side of it.

# %%
pill = doc.rect(96, 24, rx=12, fill=LIGHT)
pill.center = role.center
pill.top = role.bottom + 18
doc.text("Room 3", font_size=12, fill=MAIN, font_family=FONT).center = pill.center
doc.line((card.left + 24, pill.center.y), pill.center_left - (8, 0), stroke="#cbd5e1", stroke_width=2)
doc.line(pill.center_right + (8, 0), (card.right - 24, pill.center.y), stroke="#cbd5e1", stroke_width=2)
doc

# %% [markdown]
# Save the badge. Try your own name, role and colours at the top and run it again.
# Next: [2.1 Paths](../../02_shapes_and_paths/01_paths/paths.py) draws your own shapes, line by line and curve by
# curve.

# %%
doc.save("04_name_badge.svg")
doc.save("04_name_badge.png", scale=2)
