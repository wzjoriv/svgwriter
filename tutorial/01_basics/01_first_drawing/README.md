# Your first drawing

You will build: a little house under a sunny sky, saved as an SVG file.

Run it from this folder with ``python first_drawing.py``, or open ``first_drawing.ipynb``.

```python
import svgwriter as svg
```

A `Document` is your canvas, here 320 units wide and 200 tall. `(0, 0)` is the top-left corner and y grows
downwards. `doc.rect(x, y, width, height)` and `doc.circle(cx, cy, r)` draw a shape and return it; a cell that
ends with `doc` shows the picture.

```python
WIDTH, HEIGHT = 320, 200
doc = svg.Document(WIDTH, HEIGHT)
sky = doc.rect(0, 0, WIDTH, HEIGHT, fill="lightskyblue")
sun = doc.circle(260, 50, 30, fill="gold")
doc.rect(0, 170, WIDTH, 30, fill="seagreen")
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Your first drawing" width="320"></p>

Keep a shape in a variable and you can change it later: the sky fades to white and the sun gets an orange rim.

```python
sky.fill = svg.LinearGradient.vertical("lightskyblue", "white")
sun.stroke = "orange"
sun.stroke_width = 4
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Your first drawing" width="320"></p>

A group keeps shapes together: everything drawn inside the `with` block shares the group's settings, here a
brown outline.

```python
with doc.group(stroke="saddlebrown", stroke_width=2):
    doc.rect(100, 90, 100, 80, fill="wheat")
    doc.polygon([(90, 90), (150, 50), (210, 90)], fill="firebrick")
    doc.rect(140, 130, 20, 40, fill="sienna")
    doc.rect(112, 106, 16, 16, fill="lightblue")
    doc.rect(172, 106, 16, 16, fill="lightblue")
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Your first drawing" width="320"></p>

Shapes are painted in the order you draw them, so a later shape covers an earlier one. This cloud, drawn last,
passes in front of the sun.

```python
with doc.group(fill="white"):
    for cx, cy, r in [(222, 62, 14), (240, 54, 18), (260, 62, 14)]:
        doc.circle(cx, cy, r)
    doc.rect(222, 62, 38, 14)
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Your first drawing" width="320"></p>

Text is a shape too. `text_anchor="middle"` centers it on its `x`.

```python
doc.text("Home", x=WIDTH / 2, y=30, text_anchor="middle", font_family="Georgia, serif", font_size=22)
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Your first drawing" width="320"></p>

Save the picture as an SVG file next to this script. Next: [1.2 Units](../02_units/) measures in
millimeters, points and inches.

```python
doc.save("01_first_drawing.svg")
```
