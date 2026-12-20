# Project: a name badge

You will build: a conference name badge with a colored header, a round photo spot with initials, a name and
role lined up under it, and a ring of little stars round the photo, using only what this module taught.

Run it from this folder with ``python name_badge.py``, or open ``name_badge.ipynb``.

Skills from this module: shapes and text (lesson 1), `rotate`, `place` and linked clones (lesson 2), and lining shapes up with
`center`, `top` and friends (lesson 3).

```python
import svgwriter as svg
```

Choose the words and colors first, so the rest of the code never needs to change.

```python
NAME, ROLE, EVENT = "Ada Lovelace", "Speaker", "PyCon 2026"
MAIN, LIGHT, INK = "#0f766e", "#ccfbf1", "#0f172a"
FONT = "Arial, Helvetica, sans-serif"
WIDTH, HEIGHT = 240, 330
```

The card: a white rounded rectangle with a slot for the lanyard and a colored header band. The header is
rounded at every corner, so a plain band along its bottom squares off the bottom corners. Each piece is placed
from the one before it: the slot 20 units into the card, the event name under the slot.

```python
doc = svg.Document(WIDTH, HEIGHT)
card = doc.rect(4, 4, WIDTH - 8, HEIGHT - 8, rx=16, fill="white", stroke="#cbd5e1", stroke_width=2)
header = doc.rect(4, 4, WIDTH - 8, 130, rx=16, fill=MAIN)
band = doc.rect(width=header.bbox.width, height=40, fill=MAIN)
band.bottom_left = header.bottom_left
slot = doc.rect(60, 10, rx=5, fill="white")
slot.center = card.top_center + (0, 20)
doc.text(EVENT, font_size=16, font_weight="bold", fill="white", font_family=FONT).below(slot, gap=12)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Project: a name badge" width="240"></p>

The photo spot sits on the edge of the header: its center goes on the header's bottom edge.
The initials go in its center.

```python
photo = doc.circle(44, fill=LIGHT, stroke="white", stroke_width=6)
photo.center = (header.center.x, header.bottom)
initials = "".join(word[0] for word in NAME.split())
doc.text(initials, font_size=32, font_weight="bold", fill=MAIN, font_family=FONT).center = photo.center
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: a name badge" width="240"></p>

The name goes 30 units under the photo (room for the stars later) and the role 6 units under the name, both centered on the card.

```python
name = doc.text(NAME, font_size=22, font_weight="bold", fill=INK, font_family=FONT).below(photo, gap=30)
role = doc.text(ROLE.upper(), font_size=13, letter_spacing=3, fill=MAIN, font_family=FONT).below(name, gap=6)
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: a name badge" width="240"></p>

A ring of stars round the photo: one star, drawn once, and twelve linked clones of it. Each clone is placed
60 units straight above the photo's center and turned about that center with `rotate`, a further 30 degrees
each time.

```python
STARS = 12
star = svg.paths.star(0, 0, 6, 2.6, fill="#f59e0b")
for index in range(STARS):
    doc += star.clone(linked=True).place(photo.center - (0, 60)).rotate(index * 360 / STARS, about=photo.center)
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Project: a name badge" width="240"></p>

A pill 18 units under the role says where to go, with a thin line on each side of it.

```python
pill = doc.rect(96, 24, rx=12, fill=LIGHT).below(role, gap=18)
doc.text("Room 3", font_size=12, fill=MAIN, font_family=FONT).center = pill.center
doc.line((card.left + 24, pill.center.y), pill.center_left - (8, 0), stroke="#cbd5e1", stroke_width=2)
doc.line(pill.center_right + (8, 0), (card.right - 24, pill.center.y), stroke="#cbd5e1", stroke_width=2)
doc
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Project: a name badge" width="240"></p>

Save the badge. Try your own name, role and colors at the top and run it again.
Next: [2.1 Paths](../../02_shapes_and_paths/01_paths/) draws your own shapes, line by line and curve by
curve.

```python
doc.save("05_name_badge.svg")
doc.save("05_name_badge.png", scale=2)
```
