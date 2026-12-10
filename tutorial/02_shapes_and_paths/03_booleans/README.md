# Booleans

You will build: a flower sticker made by merging petals, punching a hole and cutting a letter out of a coin.

Run it from this folder with ``python booleans.py``, or open ``booleans.ipynb``.

```python
import svgwriter as svg
```

Six petals, each a turned copy of one ellipse. Drawn as thin outlines, they overlap in a tangle of lines.

```python
WIDTH, HEIGHT = 400, 250
CENTER_X, CENTER_Y = WIDTH / 2, HEIGHT / 2
PETALS = 6
FONT = "Arial, Helvetica, sans-serif"

doc = svg.Document(WIDTH, HEIGHT)
doc.rect(0, 0, WIDTH, HEIGHT, fill="ivory")
petal = svg.ellipse(CENTER_X, CENTER_Y - 50, 22, 50)
petals = [petal.clone().rotate(360 * i / PETALS, about=(CENTER_X, CENTER_Y)) for i in range(PETALS)]
tangle = doc.group(*[p.clone().update(fill="none", stroke="orchid") for p in petals])
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="400"></p>

`union` merges shapes into one new shape with a single clean edge. It replaces the tangle, which is removed.

```python
flower = petals[0].union(*petals[1:])
doc.remove(tangle)
doc += flower.update(fill=svg.LinearGradient.vertical("orchid", "indigo"), stroke="indigo", stroke_width=2)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="400"></p>

Subtracting a shape (`-`) cuts it away: a hole through the middle of the flower.

```python
flower -= svg.circle(CENTER_X, CENTER_Y, 30)
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="400"></p>

Text can be cut out too: a gold coin with the letter "A" punched through it, sitting in the hole.

```python
letter = svg.text("A", x=CENTER_X, y=CENTER_Y + 12, font_size=34, font_family=FONT, font_weight="bold",
                  text_anchor="middle")
doc += (svg.circle(CENTER_X, CENTER_Y, 26) - letter).update(fill="gold")
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="400"></p>

`stroked(width)` turns a shape's outline into a filled shape of its own: a circle becomes a thin ring that
frames the sticker and could be cut or merged like any other shape.

```python
doc += svg.circle(CENTER_X, CENTER_Y, 110).stroked(4).update(fill="indigo")
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="400"></p>

Save it. Next: [2.4 Project: icon set](../04_project_icon_set/) puts this module together in an icon set.

```python
doc.save("03_booleans.svg")
```
