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
FONT, INK, BLUE, GUIDE = "Arial, Helvetica, sans-serif", "#0f172a", "#0369a1", "#e11d48"
doc = svg.Document(360, 290)
doc.rect(0, 0, 360, 290, fill="#eef2f6")
card = doc.rect(100, 36, 160, 220, rx=14, fill="white", stroke="#cbd5e1")
box = card.bbox
print(box.center, box.top_left, box.bottom_right)
doc
```

```text
Point(x=180.0, y=146.0) Point(x=100.0, y=36.0) Point(x=260.0, y=256.0)
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="360"></p>

Every box has nine named points: its corners, the middles of its edges and its centre. On a copy of the
picture, a dot and the name mark each one. `box.point(name)` looks a point up by its name.

```python
points = svg.Document(root=doc.root.clone())
for name in ("top_left", "top_center", "top_right", "center_left", "center", "center_right",
             "bottom_left", "bottom_center", "bottom_right"):
    dot = points.circle(box.point(name), r=4, fill=GUIDE)
    label = points.text(name, font_size=10, fill=GUIDE, font_family=FONT)
    if name.startswith("top"):
        label.above(dot, gap=4)
    else:
        label.below(dot, gap=4)
points
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="360"></p>

To see where each piece lands, `guide` shows a copy of the drawing with a red ring on the points used.

```python
def guide(*spots: svg.Point) -> svg.Document:
    """A copy of the drawing with a ring on each of *spots*."""
    shown = svg.Document(root=doc.root.clone())
    for spot in spots:
        shown.circle(spot, r=6, fill="none", stroke=GUIDE, stroke_width=2)
    return shown
```

`align` puts one point of a shape on the same point of another: the photo panel's `top_center` goes on the
card's `top_center`, moved 8 units down by `offset`. A shape has the same points as its box, and you can set
them: the lamp hangs off its shade. The stem's `top_center` goes on the shade's `bottom_center`, and the
base's `top_center` on the stem's `bottom_center`.

```python
photo = doc.rect(width=144, height=110, rx=8, fill="#fef3c7").align(card, "top_center", offset=(0, 8))
shade = doc.polygon([(0, 30), (52, 30), (38, 0), (14, 0)], fill=BLUE)
shade.center = photo.center + (0, -22)
stem = doc.rect(width=5, height=40, fill="#334155")
stem.top_center = shade.bottom_center
base = doc.rect(width=48, height=8, rx=4, fill="#334155")
base.top_center = stem.bottom_center
doc.circle(7, fill="#fbbf24").center = shade.bottom_center
guide(card.top_center, shade.bottom_center, stem.bottom_center)
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="360"></p>

To put one shape next to another, say so: `title.below(photo, gap=14, align="left")` sets the title 14 units
under the photo with their left edges lined up, and the price goes under the title the same way. The button
sits on the card's `bottom_center`, 10 units up, and its label goes on its `center`.

```python
title = doc.text("Desk lamp", font_size=18, font_weight="bold", fill=INK, font_family=FONT)
title.below(photo, gap=14, align="left")
price = doc.text("$24", font_size=16, fill=BLUE, font_family=FONT).below(title, gap=6, align="left")
button = doc.rect(width=144, height=30, rx=15, fill=BLUE).align(card, "bottom_center", offset=(0, -10))
doc.text("Add to cart", font_size=13, font_weight="bold", fill="white", font_family=FONT).center = button.center
guide(photo.bottom_left, card.bottom_center)
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="360"></p>

A point can be set from any other point: the "NEW" sticker's `center` goes right on the card's `top_right`
corner, so it hangs half off the card.

```python
sticker = doc.rect(width=50, height=24, rx=12, fill="#f59e0b")
sticker.center = card.top_right
doc.text("NEW", font_size=12, font_weight="bold", fill="#451a03", font_family=FONT).center = sticker.center
guide(card.top_right)
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="360"></p>

Whole groups line up the same way. `doc.group(...)` gathers everything after the background into one
`product`; on a shelf, the first copy goes in 24 units from the left and each next copy goes 20 units
right of the one before with `right_of(gap=20)`.

```python
product = doc.group(*doc.root.children[1:])
shelf = svg.Document(620, 280)
shelf.rect(0, 0, 620, 280, fill="#eef2f6")
previous = shelf.add(product.clone())
previous.top_left = (24, 20)
for _ in range(2):
    previous = shelf.add(product.clone()).right_of(previous, gap=20)
shelf
```

<p align="center"><img src="outputs/15-1.svg" alt="Output of cell 15" width="480"></p>

Save both. Next: [1.4 Project: name badge](../04_project_name_badge/) puts this module together in a
name badge.

```python
doc.save("03_alignment.svg")
shelf.save("03_shelf.svg")
```

```text
WindowsPath('03_shelf.svg')
```
