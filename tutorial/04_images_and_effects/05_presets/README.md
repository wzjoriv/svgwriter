# Presets

You will build: picture sheets of every ready-made pattern, gradient, filter and marker, to pick from.

Run it from this folder with ``python presets.py``, or open ``presets.ipynb``.

```python
import svgwriter as svg
```

`svg.patterns`, `svg.gradients`, `svg.filters` and `svg.markers` hold ready-made looks; `__all__` lists the
names in each. `sheet` lays out one labelled cell per name. Patterns are fills, such as
`fill=svg.patterns.stripes(angle=45, gap=6)`; without a `color=` they follow the theme.

```python
CELL, GAP, LABEL = 96, 16, 16


def sheet(names: list[str], columns: int, background: str = "white") -> tuple[svg.Document, list[tuple[float, float]]]:
    """A document with a labelled cell per name, and the top-left corner of each cell."""
    rows = -(-len(names) // columns)
    width, height = columns * (CELL + GAP) + GAP, rows * (CELL + GAP + LABEL) + GAP
    doc = svg.Document(width, height)
    doc.rect(0, 0, width, height, fill=background)
    corners = []
    for index, name in enumerate(names):
        x = GAP + index % columns * (CELL + GAP)
        y = GAP + index // columns * (CELL + GAP + LABEL)
        doc.text(name, x=x + CELL / 2, y=y + CELL + LABEL - 2, font_size=12, text_anchor="middle", fill="#475569")
        corners.append((x, y))
    return doc, corners


patterns, corners = sheet(svg.patterns.__all__, 5)
for name, (x, y) in zip(svg.patterns.__all__, corners, strict=True):
    patterns.rect(x, y, CELL, CELL, rx=10, fill=getattr(svg.patterns, name)(), stroke="#cbd5e1")
patterns.save("05_patterns.svg")
patterns
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="480"></p>

Gradients blend colours smoothly, so `blend("red", "blue")` stays vivid through the middle.

```python
gradients, corners = sheet(svg.gradients.__all__, 7)
for name, (x, y) in zip(svg.gradients.__all__, corners, strict=True):
    gradients.rect(x, y, CELL, CELL, rx=10, fill=getattr(svg.gradients, name)())
gradients.save("05_gradients.svg")
gradients
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

Filters go straight onto a shape: `card.filter = svg.filters.long_shadow()`.

```python
filters, corners = sheet(svg.filters.__all__, 6, background="#eef2ff")
for name, (x, y) in zip(svg.filters.__all__, corners, strict=True):
    if name == "goo":
        with filters.group() as blobs:
            for cx in (x + 30, x + 52, x + 70):
                filters.circle(cx, y + CELL / 2, 15, fill="#0f766e")
        blobs.filter = svg.filters.goo()
        continue
    card = filters.rect(x + 18, y + 18, CELL - 36, CELL - 36, rx=8, fill="#f59e0b", stroke="#78350f")
    card.filter = getattr(svg.filters, name)()
filters.save("05_filters.svg")
filters
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="480"></p>

The same sample under every filter, to compare looks: a little landscape (a photo stand-in), a shape and text.

```python
TILE, TILE_GAP = 120, 12


def sample(doc: svg.Document, x: float, y: float) -> svg.Group:
    """A sunset landscape with a badge and a word on it, *TILE* units square, at (*x*, *y*)."""
    with doc.group() as tile:
        doc.rect(x, y, TILE, TILE, fill=svg.gradients.sunset())
        doc.circle(x + 84, y + 46, 16, fill="#fde68a")
        doc.path(f"M{x} {y + 86} Q{x + 30} {y + 60} {x + 60} {y + 82} T{x + TILE} {y + 76} V{y + TILE} H{x} Z",
                 fill="#166534")
        doc.rect(x + 12, y + 14, 34, 34, rx=6, fill="#2563eb", stroke="white", stroke_width=2)
        doc.text("Aa", x=x + 14, y=y + 112, font_size=22, font_weight="bold", fill="white")
    return tile


names = ["none", *svg.filters.__all__]
options = {"long_shadow": {"length": 8}}  # a short sweep, so the shadow stays beside its tile
columns = 10
width = columns * (TILE + TILE_GAP) + TILE_GAP
height = -(-len(names) // columns) * (TILE + TILE_GAP + LABEL) + TILE_GAP
gallery = svg.Document(width, height)
gallery.rect(0, 0, width, height, fill="white")
for index, name in enumerate(names):
    x = TILE_GAP + index % columns * (TILE + TILE_GAP)
    y = TILE_GAP + index // columns * (TILE + TILE_GAP + LABEL)
    tile = sample(gallery, x, y)
    if name != "none":
        tile.filter = getattr(svg.filters, name)(**options.get(name, {}))
    gallery.text(name, x=x + TILE / 2, y=y + TILE + LABEL - 2, font_size=12, text_anchor="middle", fill="#475569")
gallery.save("05_filter_gallery.svg")
gallery
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="480"></p>

Markers go on line ends and corners, and turn with the line. Give one by name, as in lesson 2.1, and it
takes the line's colour.

```python
markers = svg.Document(420, 40 * len(svg.markers.__all__) + 10)
for index, name in enumerate(svg.markers.__all__):
    y = 25 + index * 40
    markers.text(name, x=10, y=y + 4, font_size=12, fill="#475569")
    markers.path(f"M100 {y} L250 {y - 12} L400 {y}", fill="none", stroke="#334155", stroke_width=2,
                 marker_start=name, marker_mid=name, marker_end=name)
markers.save("05_markers.svg")
markers
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="420"></p>

Next: [4.6 Effects](../06_effects/) makes words burn, smoke and snow.
