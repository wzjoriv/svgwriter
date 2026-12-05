# Themes

You will build: one small diagram drawn in every built-in theme, and a sheet showing them all side by side.

Run it from this folder with ``python themes.py``, or open ``themes.ipynb``.

```python
import svgwriter as svg
```

Instead of colours, give shapes a role such as `as_role("box")` or `as_role("title")`. The theme decides
how each role looks, so one drawing can wear many looks. Shapes from `svg.paths` come with a role already.

```python
WIDTH, HEIGHT = 320, 220
SHADOW = 4


def card(theme: svg.Theme | str = "light") -> svg.Document:
    """A small diagram drawn only with roles."""
    doc = svg.Document(WIDTH, HEIGHT, theme=theme)
    doc.rect(0, 0, WIDTH, HEIGHT, rx=12).as_role("background")
    doc.text("Pipeline", x=20, y=38).as_role("title")
    doc.text(f"theme: {doc.theme.name}", x=20, y=60).as_role("caption")
    for index, label in enumerate(("read", "draw", "save")):
        x = 20 + index * 100
        doc.rect(x + SHADOW, 100 + SHADOW, 80, 50, rx=8).as_role("shadow")
        doc.rect(x, 100, 80, 50, rx=8).as_role("box")
        doc.text(label, x=x + 40, y=130, text_anchor="middle").as_role("text")
        if index:
            doc += svg.paths.arrow(x - 18, 125, x - 2, 125, head=6)
    for index in range(3):
        doc += svg.paths.dot(26 + index * 16, 192, 5)
    doc.rect(220, 180, 80, 24, rx=12).as_role("shape")
    doc.text("done", x=260, y=197, text_anchor="middle").as_role("label")
    doc += svg.paths.star(290, 34, 14, 6)
    return doc


card()
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="320"></p>

The same drawing in other built-in themes: `dark`, `print`, `mono` and `brutalist`.

```python
card("dark")
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="320"></p>

```python
card("print")
```

<p align="center"><img src="outputs/06-1.svg" alt="Output of cell 6" width="320"></p>

```python
card("mono")
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="320"></p>

```python
card("brutalist")
```

<p align="center"><img src="outputs/08-1.svg" alt="Output of cell 8" width="320"></p>

Every theme side by side. `svg.themes.list()` names them all; each card is turned into a picture with
`rasterize` and laid on a grid.

```python
COLUMNS, GAP, SCALE = 4, 12, 2


def sheet(names: list[str] | None = None) -> svg.Document:
    """One card per theme in a grid, in registration order."""
    names = names or svg.themes.list()
    rows = -(-len(names) // COLUMNS)
    doc = svg.Document(COLUMNS * (WIDTH + GAP) - GAP, rows * (HEIGHT + GAP) - GAP)
    for index, name in enumerate(names):
        x, y = (index % COLUMNS) * (WIDTH + GAP), (index // COLUMNS) * (HEIGHT + GAP)
        doc += svg.Image(card(name).rasterize(scale=SCALE), x, y, WIDTH, HEIGHT)
    return doc


sheet()
```

<p align="center"><img src="outputs/10-1.png" alt="Output of cell 10" width="480"></p>

Save the sheet and one file per theme. Next: [3.4 Custom themes](../04_custom_themes/) makes a theme
of your own.

```python
sheet().save("03_themes.svg")
for name in svg.themes.list():
    card(name).save(f"03_theme_{name}.svg")
```
