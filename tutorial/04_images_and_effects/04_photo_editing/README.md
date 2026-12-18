# Photo editing

You will build: a strip of four edits of an astronaut's portrait made by working on it as an array of colours:
a crop with a recoloured suit, a brighter copy, a warm ink wash and a false-colour map.

Run it from this folder with ``python photo_editing.py``, or open ``photo_editing.ipynb``. The photo is a NASA
portrait of astronaut Eileen Collins and is in the public domain; see ``assets/CREDITS.md``.

```python
import numpy as np

import svgwriter as svg

astronaut = svg.Image.open("assets/astronaut.jpg")
```

A small helper from [4.3 Photo colours](../03_photo_colours/) puts pictures in a row, each
named underneath, on a light strip.

```python
LABEL = {"font_size": 12, "fill": "#334155", "font_family": "Arial, Helvetica, sans-serif"}


def strip_of(pictures: dict[str, svg.Image], width: float, gap: float = 10) -> svg.Document:
    """The pictures in a row, each scaled to *width* and named underneath, *gap* apart."""
    doc = svg.Document()
    doc += svg.HStack(*(svg.VStack(picture.clone().scale(width / picture.shape[1]), svg.text(name, **LABEL), gap=5,
                                   align="center") for name, picture in pictures.items()),
                      gap=gap, padding=gap, fill="#f8fafc")
    return doc
```

`svg.Color` holds one colour or a whole grid of them. `astronaut.color` is the portrait as a `(600, 480)`
grid of colours: index it like a numpy array and each item is one `svg.Color`.

```python
colors = astronaut.color
one = svg.Color.from_string("tomato")
print(one.shape, colors.shape, colors[0, 0], colors.mean())
```

```text
() (600, 480) #a5aca5 #87675e
```

`astronaut.color` is tied to the picture, so writing into it edits the photo. Work on a copy to keep the
original: slicing crops, and `to("oklch")` gives channels you can reach by index (`c[..., 0]`) or by name
(`c["l"]`, `c["c"]`, `c["hue"]`). A comparison of channels gives a mask, True where a pixel matches, and
indexing with the mask changes only those pixels. Here the portrait is cropped closer, keeping its shape, the
mask picks the suit (colourful pixels with a hue near orange) and only those turn to a blue hue; the skin,
hair and backdrop are untouched.

```python
portrait = colors[40:490, 60:420].to("oklch")
suit = (portrait["c"] > 0.09) & (np.abs((portrait["hue"] - 50 + 180) % 360 - 180) < 25)
portrait[suit, 2] = 255
blue_suit = svg.Image(portrait)
blue_suit
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="364"></p>

`+`, `-`, `*` and `/` work channel by channel in the left colour's space. Brightening can push values past
what a screen shows, so `clip()` clamps them to the space's range, and `to_gamut()` instead lowers chroma
until each colour fits sRGB.

```python
brighter = (colors * 1.3).clip()
vivid = (colors.to("oklch") * [1.0, 2.5, 1.0]).to_gamut()
print("all inside sRGB:", vivid.in_gamut.all())
```

```text
all inside sRGB: True
```

`over`, `blend` and `composite` lay one colour or one grid on another, broadcasting as numpy does: one warm
colour washes the whole portrait, and `multiply` darkens it like ink.

```python
wash = svg.Color.from_string("#f97316").over(colors, opacity=0.35)
inked = svg.Color.from_string("#93c5fd").blend(wash, "multiply")
```

A gradient takes a 1-D colour array as its stops, and `gradient.at(t)` reads colours off it, so it works
as a colour map: each pixel's lightness picks a colour along the ramp.

```python
ramp = svg.LinearGradient(svg.Color(["#0f172a", "#7c3aed", "#f97316", "#fde68a"]))
false_colour = svg.Image(ramp.at(colors.to("oklab")["l"]))
```

Units take arrays too: `svg.mm(...)` turns millimetres into pixels, here the tile width and gap of a strip
meant for print.

```python
TILE, MARGIN = svg.mm(np.array([50.0, 4.0]))
tiles = {"blue suit": blue_suit, "brighter": svg.Image(brighter), "washed": svg.Image(inked),
         "false colour": false_colour}
maths = strip_of(tiles, TILE, MARGIN)
maths
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="480"></p>

Save it. Next: [4.5 Filters](../05_filters/) adds shadows and glows.

```python
maths.save("04_colour_maths.svg")
```
