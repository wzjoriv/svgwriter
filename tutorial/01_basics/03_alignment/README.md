# Alignment

You will build: a product card whose tab, price tag and icon snap to the card's edges and corners.

Run it from this folder with ``python alignment.py``, or open ``alignment.ipynb``.

```python
import svgwriter as svg
```

Draw the card. Its `bbox` is the box around it: `box.left`, `box.top`, `box.right` and `box.bottom` are the
edges (plain numbers), while `box.center`, `box.top_left` and friends are (x, y) points.

```python
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(320, 180)
doc.rect(0, 0, 320, 180, fill="#f1f5f9")
card = doc.rect(50, 45, 220, 100, rx=12, fill="white", stroke="#0369a1", stroke_width=2)
box = card.bbox
print(box.center, box.top_left, box.bottom_right)
doc
```

```text
Point(x=160.0, y=95.0) Point(x=50.0, y=45.0) Point(x=270.0, y=145.0)
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="320"></p>

`box.point(name)` looks a point up by name; in a name, `"top"` means the middle of the top edge. Dots on a copy
of the picture mark all nine points.

```python
marks = svg.Document(root=doc.root.clone())
for name in ("top_left", "top", "top_right", "left", "center", "right", "bottom_left", "bottom", "bottom_right"):
    marks.circle(box.point(name), r=4, fill="#0369a1")
marks
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="320"></p>

`align` puts one point of a shape on a point of another: the tab's bottom goes on the card's top, then
`offset` nudges it 6 units down so it overlaps the border.

```python
tab = svg.rect(70, 22, rx=11, fill="#0369a1")
doc += tab.align(card, "bottom", to="top", offset=(0, 6))
doc.text("NEW", font_size=12, font_weight="bold", fill="white", font_family=FONT).center = tab.center
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="320"></p>

With no `to`, both shapes use the same point: the price tag goes in the bottom-right corner, 10 units in.

```python
price = svg.rect(64, 26, rx=13, fill="#f59e0b")
doc += price.align(card, "bottom_right", offset=(-10, -10))
doc.text("$24", font_size=14, font_weight="bold", fill="#451a03", font_family=FONT).center = price.center
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="320"></p>

A shape has the same points as its box, and you can set them. A point plus `(dx, dy)` is a point moved that
far: the icon's `center` goes 34 units in from the middle of the card's left edge. To put one shape next to
another, say so: `title.right_of(icon, gap=14)` sets the title 14 units right of the icon, centred on it.

```python
icon = doc.circle(20, fill="#e0f2fe", stroke="#0369a1", stroke_width=2)
icon.center = card.center_left + (34, 0)
doc.text("Desk lamp", font_size=20, fill="#0f172a", font_family=FONT).right_of(icon, gap=14)
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="320"></p>

Shapes can line up with each other directly. `a.center = b.center` puts one centre on another,
`a.below(b, gap=8)` puts a shape 8 units below another (`above`, `left_of` and `right_of` do the other sides,
and `align="left"` lines up left edges instead of centres), `a.center = b.center + (160, 0)` puts it 160 units
to the right, and `doc.line(a.center_right, b.center_left)` joins the right side of one shape to the left side
of the next.

```python
parts = svg.Document(320, 120)
parts.rect(0, 0, 320, 120, fill="#f1f5f9")
bulb = parts.circle(80, 46, 26, fill="#fef3c7", stroke="#b45309", stroke_width=2)
spark = parts.circle(10, fill="#f59e0b")
spark.center = bulb.center
parts.text("Bulb", font_size=14, fill="#0f172a", font_family=FONT).below(bulb, gap=8)
chip = parts.rect(80, 28, rx=14, fill="#0369a1")
chip.center = bulb.center + (160, 0)
parts.text("$4", font_size=14, font_weight="bold", fill="white", font_family=FONT).center = chip.center
parts.line(bulb.center_right, chip.center_left, stroke="#94a3b8", stroke_width=2, stroke_dasharray=(4, 4))
parts
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="320"></p>

Save both. Next: [1.4 Project: name badge](../04_project_name_badge/) puts this module together in a
name badge.

```python
doc.save("03_alignment.svg")
parts.save("03_parts.svg")
```
