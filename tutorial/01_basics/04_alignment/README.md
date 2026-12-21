# Alignment

You will build: a product card for a desk lamp, placed piece by piece on the card's named points, then a shelf
of three cards set side by side.

Run it from this folder with ``python alignment.py``, or open ``alignment.ipynb``.

```python
import svgwriter as svg
```

Draw the card. Its `bbox` is the box around it: `box.left`, `box.top`, `box.right` and `box.bottom` are the
edges (plain numbers), while `box.center`, `box.top_left` and friends are (x, y) points.

```python
FONT, INK, MUTED, BLUE, GUIDE = "Arial, Helvetica, sans-serif", "#0f172a", "#64748b", "#0369a1", "#e11d48"
doc = svg.Document(480, 330)
doc.rect(0, 0, 480, 330, fill="#eef2f6")
card = doc.rect(150, 30, 180, 270, rx=14, fill="white", stroke="#cbd5e1")
box = card.bbox
print(box.center, box.top_left, box.bottom_right)
doc
```

```text
Point(x=240.0, y=165.0) Point(x=150.0, y=30.0) Point(x=330.0, y=300.0)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Alignment" width="480"></p>

Every box has nine named points: its corners, the middles of its edges and its center. On a copy of the
picture, a dot and the name mark each one. `box.point(name)` looks a point up by its name.

```python
points = svg.Document(root=doc.root.clone())
for name in ("top_left", "top_center", "top_right", "center_left", "center", "center_right",
             "bottom_left", "bottom_center", "bottom_right"):
    dot = points.circle(box.point(name), r=4, fill=GUIDE)
    label = points.text(name, font_size=11, fill=GUIDE, font_family=FONT)
    if name.startswith("top"):
        label.above(dot, gap=5)
    else:
        label.below(dot, gap=5)
points
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Alignment" width="480"></p>

To see which point each piece lands on, `guide` shows a copy of the drawing with a dot on each point used
and its name written beside the card, on the side the point is nearer to.

```python
def guide(*marks: tuple[str, svg.Point]) -> svg.Document:
    """A copy of the drawing with each named point in *marks* marked and labeled."""
    shown = svg.Document(root=doc.root.clone())
    for index, (name, spot) in enumerate(marks):
        left = spot[0] < box.center[0] or (spot[0] == box.center[0] and index % 2 == 0)
        edge = box.left - 30 if left else box.right + 30
        shown.line(spot, (edge, spot[1]), stroke=GUIDE, stroke_width=1, stroke_dasharray="3 2")
        shown.circle(spot, r=4, fill=GUIDE, stroke="white", stroke_width=1.5)
        label = shown.text(name, font_size=11, fill=GUIDE, font_family=FONT)
        if left:
            label.center_right = (edge - 4, spot[1])
        else:
            label.center_left = (edge + 4, spot[1])
    return shown
```

`align` puts one point of a shape on the same point of another: the photo panel's `top_center` goes on the
card's `top_center`, moved 10 units down by `offset`. A shape has the same points as its box, and you can set
them: the lamp hangs off its shade. The stem's `top_center` goes on the shade's `bottom_center`, and the
base's `top_center` on the stem's `bottom_center`.

```python
photo = doc.rect(width=160, height=110, rx=8, fill="#e0f2fe").align(card, "top_center", offset=(0, 10))
shade = doc.polygon([(0, 30), (52, 30), (38, 0), (14, 0)], fill=BLUE)
shade.center = photo.center + (0, -22)
stem = doc.rect(width=5, height=40, fill="#334155")
stem.top_center = shade.bottom_center
base = doc.rect(width=48, height=8, rx=4, fill="#334155")
base.top_center = stem.bottom_center
doc.circle(7, fill="#fbbf24").center = shade.bottom_center
guide(("card.top_center", card.top_center), ("shade.bottom_center", shade.bottom_center),
      ("stem.bottom_center", stem.bottom_center))
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Alignment" width="480"></p>

To put one shape next to another, say so: `title.below(photo, gap=12, align="left")` sets the title 12 units
under the photo with their left edges lined up. The note and the price go under it the same way.

```python
title = doc.text("Desk lamp", font_size=18, font_weight="bold", fill=INK, font_family=FONT)
title.below(photo, gap=12, align="left")
note = doc.text("Warm LED, dimmable, 40 cm", font_size=11, fill=MUTED, font_family=FONT).below(title, gap=6, align="left")
price = doc.text("$24", font_size=20, font_weight="bold", fill=BLUE, font_family=FONT).below(note, gap=10, align="left")
guide(("photo.bottom_left", photo.bottom_left), ("title.bottom_left", title.bottom_left),
      ("note.bottom_left", note.bottom_left))
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Alignment" width="480"></p>

The button sits on the card's `bottom_left` corner, moved 10 units in and 10 up, and its label goes on its
`center`. The heart button goes to its right with `right_of(button, gap=8)`, centered on it top to bottom.

```python
button = doc.rect(width=118, height=32, rx=16, fill=BLUE).align(card, "bottom_left", offset=(10, -10))
doc.text("Add to cart", font_size=13, font_weight="bold", fill="white", font_family=FONT).center = button.center
heart = doc.rect(width=34, height=32, rx=16, fill="white", stroke="#cbd5e1").right_of(button, gap=8)
doc.text("\u2665", font_size=16, fill=GUIDE, font_family=FONT).center = heart.center
guide(("card.bottom_left", card.bottom_left), ("button.center_right", button.center_right))
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Alignment" width="480"></p>

A point can be set from any other point: the "NEW" sticker's `center` goes right on the card's `top_right`
corner, so it hangs half off the card.

```python
sticker = doc.rect(width=50, height=24, rx=12, fill="#f59e0b")
sticker.center = card.top_right
doc.text("NEW", font_size=12, font_weight="bold", fill="#451a03", font_family=FONT).center = sticker.center
guide(("card.top_right", card.top_right))
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 6 of Alignment" width="480"></p>

Whole groups line up the same way. `doc.group(...)` gathers everything after the background into one
`product`; on a shelf, the first copy goes in 24 units from the left, and each next copy goes 24 units
right of the one before with `right_of(previous, gap=24)`.

```python
product = doc.group(*doc.root.children[1:])
shelf = svg.Document(700, 320)
shelf.rect(0, 0, 700, 320, fill="#eef2f6")
previous = shelf.add(product.clone())
previous.top_left = (24, 24)
for _ in range(2):
    previous = shelf.add(product.clone()).right_of(previous, gap=24)
shelf
```

<p align="center"><img src="outputs/17-1.svg" alt="Figure 7 of Alignment" width="480"></p>

Save both. Next: [1.5 Project: name badge](../05_project_name_badge/) puts this module together in a
name badge.

```python
doc.save("04_alignment.svg")
shelf.save("04_shelf.svg")
```
