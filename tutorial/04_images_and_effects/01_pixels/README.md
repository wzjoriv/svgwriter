# Pixels

You will build: a generated plasma picture beside vector shapes, then cut, masked and tinted versions of it.

Run it from this folder with ``python pixels.py``, or open ``pixels.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

An `Image` shows a numpy array of colours: rows, then columns, then red, green and blue, each from 0 to 1.
This one is a plasma pattern made from a few sine waves, placed in a 140-unit square and turned slightly.

```python
SIZE = 128
y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE
value = np.sin(10 * x) + np.sin(10 * y + 2) + np.sin(10 * np.hypot(x - 0.5, y - 0.5))
phase = (value - value.min()) / np.ptp(value)
pixels = np.dstack([phase, 1 - phase, 0.5 + 0.5 * np.sin(6 * phase)])

doc = svg.Document(400, 180)
doc.rect(0, 0, 400, 180, fill="#111827")
picture = svg.Image(pixels, 20, 20, 140, 140)
doc += picture.rotate(-6)
doc
```

<p align="center"><img src="outputs/03-1.png" alt="Output of cell 3" width="400"></p>

`picture.alpha` sets how opaque each pixel is, from 0 (clear) to 1 (solid): here 1 in the middle, fading to
0 at the edges, so the square becomes a soft round glow.

```python
picture.alpha = np.clip(1.4 - 2.8 * np.hypot(x - 0.5, y - 0.5), 0, 1)
doc
```

<p align="center"><img src="outputs/05-1.png" alt="Output of cell 5" width="400"></p>

Shapes sit beside the pixels. `to_image()` goes the other way: it turns shapes into a picture made of
pixels, which can be moved and scaled like any element. Here a small copy of the gear sits to its right.

```python
vector = doc.group(stroke="#f9fafb", stroke_width=3, fill="none")
vector.add(svg.circle(240, 90, 50))
vector.add(svg.paths.gear(240, 90, 32, teeth=12, fill="#f59e0b", stroke="none"))
snapshot = vector.to_image()
doc += snapshot.scale(0.4).place(345, 90)
doc
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="400"></p>

## Combining pixels with shapes

Pixels combine with shapes using operators: `&` keeps the pixels inside a shape, `-` cuts the shape out
and `|` lays one on top of the other. A plasma tile is kept inside a circle, cut by a star, and labelled: the
label is text turned into pixels on the tile's grid with `on_grid`, then laid over the tile.

```python
TILE = 96
tile = svg.Image(pixels[:TILE, :TILE], 0, 0, TILE, TILE).pixels

masked = tile & svg.circle(48, 48, 46)
cut = tile - svg.paths.star(48, 48, 40, points=5)
label = svg.text("pixels", font_size=20, font_family="Arial, Helvetica, sans-serif", font_weight="bold",
                 fill="white")
label.center = (TILE / 2, TILE / 2)
labelled = tile.on_grid(label) | tile

board = svg.Document(4 * TILE + 5 * 12, TILE + 24)
board.rect(0, 0, 4 * TILE + 60, TILE + 24, fill="#111827")
for index, result in enumerate((tile, masked, cut, labelled)):
    board += svg.Image(result.rgba(), 12 + index * (TILE + 12), 12, TILE, TILE)
board
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="444"></p>

`composite` mixes a colour into every pixel with a blend mode: `"multiply"` darkens the tile towards amber,
`"screen"` lightens it towards amber. The colour can be a name, a hex string or an `svg.Color`.

```python
amber = "#ffa633"
tinted = tile.composite(amber, "multiply")
screened = tile.composite(amber, "screen")
blends = svg.Document(2 * TILE + 36, TILE + 24)
blends.rect(0, 0, 2 * TILE + 36, TILE + 24, fill="#111827")
blends += svg.Image(tinted.rgba(), 12, 12, TILE, TILE)
blends += svg.Image(screened.rgba(), TILE + 24, 12, TILE, TILE)
blends
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="228"></p>

Save them. Next: [4.2 Photos](../02_photos/) fills words with photos and turns one into a halftone.

```python
doc.save("01_pixels.svg")
board.save("01_compositing.svg")
blends.save("01_blend.svg")
```

```text
WindowsPath('01_blend.svg')
```
