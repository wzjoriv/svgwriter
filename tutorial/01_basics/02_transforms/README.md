# Transforms

You will build: a wide flower badge made from one petal turned, mirrored and moved into place.

Run it from this folder with ``python transforms.py``, or open ``transforms.ipynb``.

```python
import svgwriter as svg
```

Start with a dark rounded tile.

```python
WIDTH, HEIGHT = 480, 300
CENTER = (WIDTH / 2, HEIGHT / 2)
PETALS = 12

doc = svg.Document(WIDTH, HEIGHT)
doc.rect(0, 0, WIDTH, HEIGHT, rx=24, fill="#0f172a")
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="480"></p>

Draw one petal above the centre.

```python
petal = svg.ellipse(CENTER[0], CENTER[1] - 70, 18, 60, fill=svg.LinearGradient.vertical("#f472b6", "#7c3aed"))
doc.add(petal.clone())
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

`rotate(angle, about=point)` turns a shape around a point. Twelve turned copies make a ring.

```python
for i in range(1, PETALS):
    doc.add(petal.clone()).rotate(360 * i / PETALS, about=CENTER)
doc.circle(*CENTER, 34, fill="#fde047")
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

`flip_x` and `flip_y` mirror a copy: one corner arrow becomes four.

```python
corner = svg.paths.arrow(20, 20, 70, 20, head=10, stroke="#38bdf8", stroke_width=3)
doc += [
    corner,
    corner.clone().flip_x(about=CENTER),
    corner.clone().flip_y(about=CENTER),
    corner.clone().flip_x(about=CENTER).flip_y(about=CENTER),
]
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

`place(x, y)` moves a shape drawn around (0, 0) to a spot: here a name tag at the bottom.

```python
tag = svg.rect.from_center((0, 0), (110, 28), rx=14, fill="#f8fafc")
doc += tag.place(WIDTH / 2, HEIGHT - 30)
doc.text("bloom", x=WIDTH / 2, y=HEIGHT - 25, font_size=15, text_anchor="middle", fill="#0f172a",
         font_family="Arial, Helvetica, sans-serif")
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>

Save an SVG and a PNG at twice the size. Next: [1.3 Alignment and points](../03_alignment/) lines shapes
up with each other.

```python
doc.save("02_transforms.svg")
doc.save("02_transforms.png", scale=2)
```
