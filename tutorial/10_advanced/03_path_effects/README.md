# Path effects

You will build: a hand-drawn treasure map with a wobbly island, a dashed trail with arrows along it, a brush
stroke river and a compass made with an effect of your own.

Run it from this folder with ``python path_effects.py``, or open ``path_effects.ipynb``.

Path effects turn an outline into new shapes, so PDF, PowerPoint and plotters all draw them exactly as here.

```python
import math

import svgwriter as svg
```

`roughen` breaks an outline into short wobbly pieces, as if drawn by hand. The same `seed` always gives the
same wobble.

```python
PAPER, INK = "#fef3c7", "#78350f"
doc = svg.Document(420, 260)
doc.rect(0, 0, 420, 260, fill=PAPER)
island = svg.ellipse(200, 130, 150, 90, fill="#fde68a", stroke=INK, stroke_width=2.5)
doc.add(island.roughen(12, 5, seed=3))
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="420"></p>

`dash` cuts a line into real dashes (pieces of path), and `stamp` repeats a small shape along it. Here an
arrow head every 40 units shows the way.

```python
trail = svg.path("M90 170 C130 90 200 200 250 120 S320 80 330 150", fill="none", stroke=INK, stroke_width=2.5)
doc.add(trail.clone().dash(8, 6))
arrow = svg.polygon([(-5, -5), (6, 0), (-5, 5)])
doc.add(trail.clone().update(fill=INK).stamp(arrow, 40, offset=20))
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="420"></p>

`taper` makes a brush stroke that changes width along the line: thin, thick, then thin again.

```python
river = svg.path("M40 40 C90 70 120 20 170 60 S240 70 230 130", fill="#0284c7")
doc.add(river.taper(1, 9, 3))
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="420"></p>

Make your own path effect with `@svg.registry.path_effect`: a function from path data to new path data.
This one turns any outline into a star of spikes round its centre; `fills=True` says the result is a shape
to fill.

```python
@svg.registry.path_effect(fills=True)
def spikes(data: svg.PathData, *, points: int = 8, depth: float = 0.5) -> svg.PathData:
    """A star with *points* spikes inside the bounding box of *data*."""
    box = svg.path(data).bbox
    cx, cy, radius = box.center.x, box.center.y, min(box.width, box.height) / 2
    corners = []
    for index in range(2 * points):
        r = radius if index % 2 == 0 else radius * depth
        angle = math.pi * index / points - math.pi / 2
        corners.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return svg.polygon(corners).to_path().get("d")


compass = svg.circle(360, 50, 30, fill=INK).path_effect("spikes", points=8, depth=0.35)
doc.add(compass)
north = doc.text("N", font_size=14, font_weight="bold", fill=INK, font_family="Georgia, serif")
north.bottom_center = compass.top_center - (0, 4)
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="420"></p>

Mark the treasure with an X, roughened like the rest so it looks drawn with the same pen.

```python
for dx in (-1, 1):
    doc.add(svg.line(330 - 10 * dx, 140, 330 + 10 * dx, 160, stroke="#b91c1c", stroke_width=4).roughen(4, 1.5))
doc
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="420"></p>

Save the map. This is the last lesson of the course: the
[demos](https://github.com/wzjoriv/svgwriter/tree/main/demos) show whole projects to explore next.

```python
doc.save("03_treasure_map.svg")
svg.registry.path_effect.unregister("spikes")
```

```text
<function __main__.spikes(data: svgwriter.model.pathdata.data.PathData, *, points: int = 8, depth: float = 0.5) -> svgwriter.model.pathdata.data.PathData>
```
