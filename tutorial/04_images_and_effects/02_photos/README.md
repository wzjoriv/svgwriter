# Photos

You will build: a word filled with a night city, a knockout poster of Mount Fuji,
a duotone print and a halftone made of real circles.

Run it from this folder with ``python photos.py``, or open ``photos.ipynb``. The two photos in this folder are
public domain (CC0); see ``assets/CREDITS.md``.

```python
import numpy as np

import svgwriter as svg
```

`Image.open` reads a JPEG or PNG into pixels. Both photos are 800 pixels wide, so their pixel grids line up
with an 800-unit document. An image shows itself, like any element.

```python
city = svg.Image.open("assets/tokyo.jpg")
mountain = svg.Image.open("assets/fuji.jpg")
ROWS, COLUMNS = city.shape
print(city.shape, mountain.shape)
city
```

```text
(471, 800) (533, 800)
```

<p align="center"><img src="outputs/03-1.png" alt="Output of cell 3" width="480"></p>

## A word filled with a photo

`image.pixels & shape` keeps the pixels inside the shape. The shape can be anything you can draw, here bold
text, centred on the photo, so the city shows only through the letters.

```python
BOLD = {"font_family": "Arial, Helvetica, sans-serif", "font_weight": "bold"}
word = svg.text("TOKYO", font_size=200, **BOLD)
word.center = city.center

filled = svg.Document(COLUMNS, ROWS)
filled.rect(0, 0, COLUMNS, ROWS, fill="#0b1020")
filled += svg.Image(city.pixels & word)
filled
```

<p align="center"><img src="outputs/05-1.png" alt="Output of cell 5" width="480"></p>

## A knockout poster

`-` cuts the text out of the mountain, and `|` lays what is left over the city, so the city shows through
the holes. The mountain photo is a little taller, so only its top rows, as many as the city has, are kept.

```python
sky = svg.Image(mountain.rgba()[:ROWS]).pixels
title = svg.text("FUJI", font_size=210, **BOLD)
title.bottom_center = city.bottom_center - (0, 36)
poster = svg.Document(COLUMNS, ROWS)
poster += svg.Image((sky - title) | city.pixels)
poster
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="480"></p>

## Duotone

Turn the mountain grey and stretch it to the full range, then `composite` it with two colours: `"multiply"`
tints the light parts coral and `"screen"` lifts the shadows to deep violet. A colour goes in as it is, by
name or hex, and lies under every pixel.

```python
grey = mountain.to_array().mean(axis=2, keepdims=True)
grey = (grey - grey.min()) / np.ptp(grey)
duotone = svg.Image(np.repeat(grey, 3, axis=2)).pixels.composite("#ff8c73", "multiply").composite("#1f1a59", "screen")
print_ = svg.Document(*mountain.shape[::-1])
print_ += svg.Image(duotone)
print_
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="480"></p>

## Halftone

`rasterize` turns any element into a numpy array; at `scale=1/8` each value is the average of an 8 by 8
block of the photo. Each block becomes one circle whose area grows with how dark the block is, drawn as a
single batch.

```python
STEP = 8
blocks = mountain.rasterize(scale=1 / STEP)
light = blocks[..., :3] @ [0.3, 0.59, 0.11]
low, high = np.percentile(light, [2, 99])
dark = 1 - np.clip((light - low) / (high - low), 0, 1)
rows, columns = dark.shape
y, x = (np.mgrid[0:rows, 0:columns] + 0.5) * STEP

halftone = svg.Document(columns * STEP, rows * STEP)
halftone.rect(0, 0, columns * STEP, rows * STEP, fill="white")
halftone.add(svg.batch.circles(x.ravel(), y.ravel(), 0.6 * STEP * np.sqrt(dark).ravel(), fill="#1e293b"))
print(len(halftone[-1]), "circles")
halftone
```

```text
6700 circles
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>

Save them. Next: [4.3 Photo colours](../03_photo_colours/) changes a photo's colours in OKLCH.

```python
filled.save("02_filled.svg")
poster.save("02_poster.svg")
print_.save("02_duotone.svg")
halftone.save("02_halftone.svg")
```

```text
WindowsPath('02_halftone.svg')
```
