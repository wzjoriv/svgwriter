# Components

You will build: a dial of your own as a class, saved to a file and opened again as the same class, ready to
change, a label made by a function component, plus objects from your own code that draw themselves.

Run it from this folder with ``python components.py``, or open ``components.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

Make your own shape by subclassing `svg.Group`: the constructor takes the settings and adds the parts.
That is all a component needs. The coloured arc is a dashed ring: one dash as long as *value* of the
ring's length, then a gap for the rest.

```python
FONT = "Arial, Helvetica, sans-serif"
RING = 2 * np.pi * 42  # the length of a ring of radius 42


class Dial(svg.Group):
    """A round dial showing *value* from 0 to 1."""

    def __init__(self, value: float, *, color: str = "#0ea5e9", **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.add(svg.circle(50, 50, 42, fill="none", stroke="#e2e8f0", stroke_width=10))
        self.add(svg.circle(50, 50, 42, fill="none", stroke=color, stroke_width=10,
                            stroke_dasharray=(RING * value, RING), transform="rotate(-90 50 50)"))
        self.add(svg.text(f"{value:.0%}", x=50, y=58, font_size=22, text_anchor="middle", fill="#0f172a",
                          font_family=FONT))


Dial(0.72)
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="200"></p>

Use it like any shape: add a few to a document, move them and save the file.

```python
doc = svg.Document(340, 120)
doc.rect(0, 0, 340, 120, fill="#f8fafc")
for index, (value, color) in enumerate(((0.25, "#f43f5e"), (0.6, "#f59e0b"), (0.9, "#10b981"))):
    doc.add(Dial(value, color=color)).translate(10 + index * 110, 10)
doc.save("02_dials.svg")
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="340"></p>

Open the file again: the dials come back as `Dial` objects, not a pile of circles. Every other program sees
an ordinary SVG group.

```python
opened = svg.Document.open("02_dials.svg")
print([type(element).__name__ for element in opened])
```

```text
['Rect', 'Dial', 'Dial', 'Dial']
```

`plain=True` opens everything as plain SVG elements instead, for when you only want the drawing.

```python
plain = svg.Document.open("02_dials.svg", plain=True)
print([type(element).__name__ for element in plain])
```

```text
['Rect', 'Group', 'Group', 'Group']
```

A function can be a component too. `@svg.component` records each call, so the file keeps the arguments
and opening it calls the function again. The name in quotes is what the file saves.

```python
@svg.component("tutorial.tag")
def tag(text: str, color: str = "#6366f1") -> svg.Group:
    """A rounded label."""
    return svg.group(svg.rect(0, 0, 90, 28, rx=14, fill=color),
                     svg.text(text, x=45, y=19, font_size=14, text_anchor="middle", fill="white", font_family=FONT))


tags = svg.Document(210, 40)
tags.add(tag("Draft")).translate(5, 6)
tags.add(tag("Shipped", color="#10b981")).translate(115, 6)
tags.save("02_tags.svg")
print(open("02_tags.svg", encoding="utf-8").read().count('"tutorial.tag"'), "tags saved with their arguments")
tags
```

```text
2 tags saved with their arguments
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="210"></p>

Your own classes can also draw themselves without subclassing: a `__svgwriter__` method returns what to
draw, and `add` accepts the object.

```python
class Thermometer:
    """A thermometer reading *degrees* from 0 to 40."""

    def __init__(self, degrees: float) -> None:
        self.degrees = degrees

    def __svgwriter__(self) -> svg.Group:
        level = 80 * self.degrees / 40
        return svg.group(svg.rect(14, 0, 12, 90, rx=6, fill="#e2e8f0"),
                         svg.rect(14, 90 - level, 12, level, rx=6, fill="#ef4444"),
                         svg.circle(20, 96, 12, fill="#ef4444"))
```

Objects that show themselves in Jupyter with `_repr_svg_` or `_repr_png_` work too, and so does a plain
numpy array of colours. The last item is a dial taken from the opened file: `opened[1]` is its first
`Dial`, after the background rect.

```python
class Swatch:
    """Anything that renders itself with ``_repr_svg_``."""

    def _repr_svg_(self) -> str:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
                '<rect width="100" height="100" rx="14" fill="#fda4af"/>'
                '<path d="M20 75 L50 20 L80 75 Z" fill="#9f1239"/></svg>')


u, v = np.mgrid[0:64, 0:64] / 63
heat = np.dstack([u, v, 1 - u * v])

board = svg.Document(440, 130)
board.rect(0, 0, 440, 130, fill="#f8fafc")
board.add(Thermometer(28)).place(20, 10, at="top_left")
board.add(Swatch()).place(90, 15, at="top_left")
board.add(heat).scale(1.5).place(210, 15, at="top_left")
board.add(opened[1].clone()).place(320, 15, at="top_left")
board
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="440"></p>

Save the board. Next: [6.3 Shared definitions](../03_shared_definitions/) writes arrows and
gradients once and reuses them.

```python
board.save("02_board.svg")
```
