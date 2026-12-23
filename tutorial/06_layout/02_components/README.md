# Components

You will build: a dial of your own as a component class that redraws when you change it, saved to a file
and opened again as the same class, a label made by a function component, plus objects from your own code
that draw themselves.

Run it from this folder with ``python components.py``, or open ``components.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

Make your own shape with `@svg.component` on a `svg.Group` subclass. The annotated class attributes are
its parameters, and `draw()` returns the pieces, here by name: `ring`, `arc` and `label`. The colored
arc is a dashed ring: one dash as long as *value* of the ring's length, then a gap for the rest.

```python
FONT = "Arial, Helvetica, sans-serif"
RING = 2 * np.pi * 42  # the length of a ring of radius 42


@svg.component("tutorial.dial", preview={"value": 0.72})
class Dial(svg.Group):
    """A round dial showing *value* from 0 to 1."""

    value: float = 0.5
    color: str = "#0ea5e9"

    def draw(self) -> dict[str, svg.Element]:
        ring = svg.circle(50, 50, 42, fill="none", stroke="#e2e8f0", stroke_width=10)
        arc = svg.circle(50, 50, 42, fill="none", stroke=self.color, stroke_width=10,
                         stroke_dasharray=(RING * self.value, RING), transform="rotate(-90 50 50)")
        label = svg.text(f"{self.value:.0%}", font_size=22, fill="#0f172a", font_family=FONT)
        label.center = ring.center
        return {"ring": ring, "arc": arc, "label": label}


Dial(0.72)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Components" width="200"></p>

Change a parameter and the dial draws itself again. Its named parts take any edit, and the edit stays
through every redraw: here the label turns bold, then the value changes.

```python
dial = Dial(0.3, color="#8b5cf6")
dial.parts.label.font_weight = "bold"
dial.value = 0.85
dial
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Components" width="200"></p>

Use it like any shape: put a few in a row, add the row to a document and save the file.

```python
doc = svg.Document(theme="default")
row = svg.HStack(*(Dial(value, color=color) for value, color in ((0.25, "#f43f5e"), (0.6, "#f59e0b"),
                                                                 (0.9, "#10b981"))),
                 gap=10, padding=10, fill="#f8fafc")
doc.add(row)
doc.save("02_dials.svg")
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Components" width="322"></p>

Open the file again: the dials come back as `Dial` objects, with their values, not a pile of circles.
Every other program sees an ordinary SVG group.

```python
opened = svg.Document.open("02_dials.svg")
dials = list(opened[0].slots)
print([type(element).__name__ for element in dials], dials[0].value)
```

```text
['Dial', 'Dial', 'Dial'] 0.25
```

Parameters and parts keep a component live. Anything else (deleting a child, adding one) would be undone
by the next redraw, so take a plain copy first: `plain()` gives ordinary elements that no longer redraw.
`plain=True` opens a whole file that way.

```python
flat = dials[0].plain()
del flat[0]            # drop the gray ring, for good
print(type(flat).__name__, len(flat))
print([type(element).__name__ for element in svg.Document.open("02_dials.svg", plain=True)])
```

```text
Group 2
['Group']
```

A function can be a component too. `@svg.component` records each call, so the file keeps the arguments
and opening it calls the function again. The name in quotes is what the file saves. Returning a mapping
names the pieces, so the label gets `parts` like the dial.

```python
@svg.component("tutorial.tag", preview={"text": "Draft"})
def tag(text: str, color: str = "#6366f1") -> dict[str, svg.Element]:
    """A rounded label."""
    pill = svg.rect(0, 0, 90, 28, rx=14, fill=color)
    words = svg.text(text, font_size=14, fill="white", font_family=FONT)
    words.center = pill.center
    return {"pill": pill, "words": words}


shipped = tag("Shipped", color="#10b981")
shipped.parts.pill.stroke = "#065f46"
tags = svg.Document(theme="default")
tags.add(svg.HStack(tag("Draft"), shipped, gap=20, padding=6))
tags.save("02_tags.svg")
print(open("02_tags.svg", encoding="utf-8").read().count('"tutorial.tag"'), "tags saved with their arguments")
tags
```

```text
2 tags saved with their arguments
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 4 of Components" width="213"></p>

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
numpy array of colors. The last item is a dial taken from the opened file. A row lines them up.

```python
class Swatch:
    """Anything that renders itself with ``_repr_svg_``."""

    def _repr_svg_(self) -> str:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
                '<rect width="100" height="100" rx="14" fill="#fda4af"/>'
                '<path d="M20 75 L50 20 L80 75 Z" fill="#9f1239"/></svg>')


u, v = np.mgrid[0:64, 0:64] / 63
heat = np.dstack([u, v, 1 - u * v])

board = svg.Document(theme="default")
picture = board.add(heat)
picture.scale(1.5)
board.add(svg.HStack(Thermometer(28), Swatch(), picture, dials[2].clone(), gap=20, padding=12,
                     align="center", fill="#f8fafc"))
board
```

<p align="center"><img src="outputs/17-1.png" alt="Figure 5 of Components" width="398"></p>

Save the board. Next: [6.3 Shared definitions](../03_shared_definitions/) writes arrows and
gradients once and reuses them.

```python
board.save("02_board.svg")
```
