# Presets

You will build: picture sheets of every ready-made pattern, gradient, filter and marker, to pick from.

Run it from this folder with ``python presets.py``, or open ``presets.ipynb``.

```python
from collections.abc import Mapping

import svgwriter as svg
```

`svg.patterns`, `svg.gradients`, `svg.filters` and `svg.markers` hold ready-made looks; `list()` gives the
names in each. `sheet` lays out one sample per name in a `Grid` (module 6), each with its name under it.
`sizing="geometry"` sizes the cells by the shapes alone, so a shadow or glow spills over its cell instead of
pushing the others aside.
Patterns are fills, such as `fill=svg.patterns.stripes(angle=45, gap=6)`; without a `color=` they follow the
theme.

```python
CELL, GAP = 96, 16


def sheet(samples: Mapping[str, svg.Element], columns: int, background: str = "white") -> svg.Document:
    """A document with each sample above its name, in a grid of *columns*."""
    doc = svg.Document()
    doc += svg.Grid(*(svg.VStack(sample, svg.text(name, font_size=12, fill="#475569"), gap=4, align="center",
                                 sizing="geometry")
                      for name, sample in samples.items()),
                    columns=columns, gap=GAP, padding=GAP, align="start", justify="center", fill=background,
                    sizing="geometry")
    return doc


patterns = sheet({name: svg.rect(width=CELL, height=CELL, rx=10, fill=svg.patterns.get(name)(), stroke="#cbd5e1")
                  for name in svg.patterns.list()}, 5)
patterns.save("06_patterns.svg")
patterns
```

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Presets" width="480"></p>

Gradients blend colors smoothly, so `blend("red", "blue")` stays vivid through the middle.

```python
gradients = sheet({name: svg.rect(width=CELL, height=CELL, rx=10, fill=svg.gradients.get(name)())
                   for name in svg.gradients.list()}, 7)
gradients.save("06_gradients.svg")
gradients
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Presets" width="480"></p>

Filters go straight onto a shape: `card.filter = svg.filters.long_shadow()`. Each sample is a square 18
units inside a clear cell, so shadows and glows have room; `goo` gets three blobs, as it melts shapes
together.

```python
def filtered(name: str) -> svg.Group:
    """A *CELL*-square sample of the filter *name*."""
    cell = svg.group(svg.rect(width=CELL, height=CELL, fill="none"))
    if name == "goo":
        blobs = cell.add(svg.group(*(svg.circle(cx, CELL / 2, 15, fill="#0f766e") for cx in (30, 52, 70))))
        blobs.filter = svg.filters.goo()
    else:
        card = cell.add(svg.rect(18, 18, CELL - 36, CELL - 36, rx=8, fill="#6366f1", stroke="#312e81"))
        card.filter = svg.filters.get(name)()
    return cell


filters = sheet({name: filtered(name) for name in svg.filters.list()}, 6, background="#eef2ff")
filters.save("06_filters.svg")
filters
```

<p align="center"><img src="outputs/07-1.png" alt="Figure 3 of Presets" width="480"></p>

The same sample under every filter, to compare looks: a little landscape (a photo stand-in), a shape and text.
The sample is drawn once in its own coordinates, from (0, 0) to (`TILE`, `TILE`), and every cell gets a copy.

```python
TILE = 120


def sample() -> svg.Group:
    """A sunset landscape with a badge and a word on it, *TILE* units square."""
    return svg.group(
        svg.rect(0, 0, TILE, TILE, fill=svg.gradients.sunset()),
        svg.circle(84, 46, 16, fill="#fde68a"),
        svg.path(f"M0 86 Q30 60 60 82 T{TILE} 76 V{TILE} H0 Z", fill="#166534"),
        svg.rect(12, 14, 34, 34, rx=6, fill="#2563eb", stroke="white", stroke_width=2),
        svg.text("Aa", x=14, y=112, font_size=22, font_weight="bold", fill="white"),
    )


options = {"long_shadow": {"length": 8}}  # a short sweep, so the shadow stays beside its tile
looks = {"none": sample()}
for name in svg.filters.list():
    looks[name] = sample()
    looks[name].filter = svg.filters.get(name)(**options.get(name, {}))
gallery = sheet(looks, 10)
gallery.save("06_filter_gallery.svg")
gallery
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Presets" width="480"></p>

Markers go on line ends and corners, and turn with the line. Give one by name, as in lesson 2.1, and it
takes the line's color.

```python
markers = svg.Document(420, 40 * len(svg.markers.list()) + 10)
for index, name in enumerate(svg.markers.list()):
    y = 25 + index * 40
    markers.text(name, x=10, y=y + 4, font_size=12, fill="#475569")
    markers.path(f"M100 {y} L250 {y - 12} L400 {y}", fill="none", stroke="#334155", stroke_width=2,
                 marker_start=name, marker_mid=name, marker_end=name)
markers.save("06_markers.svg")
markers
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Presets" width="420"></p>

Next: [4.7 Effects](../07_effects/) makes words burn, smoke and snow.
