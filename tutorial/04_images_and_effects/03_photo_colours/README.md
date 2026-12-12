# Photo colours

You will build: a strip of five versions of an astronaut's portrait, made by changing its colours in OKLCH:
grey, bolder, softer, hue-turned and one colour kept while the rest turns grey. Then a second strip that
works on the photo as colours: a tinted crop, a masked edit, a warm wash and a false-colour map.

Run it from this folder with ``python photo_colours.py``, or open ``photo_colours.ipynb``. The photo is a NASA
portrait of astronaut Eileen Collins and is in the public domain; see ``assets/CREDITS.md``.

```python
import numpy as np

import svgwriter as svg
```

Open the photo. Like every picture, it is a grid of red, green and blue values.

```python
astronaut = svg.Image.open("assets/astronaut.jpg")
ROWS, COLUMNS = astronaut.shape
print(astronaut.shape, astronaut.channels, "channels")
astronaut
```

```text
(600, 480) 3 channels
```

<p align="center"><img src="outputs/03-1.png" alt="Output of cell 3" width="480"></p>

`to_array("oklch")` gives the same pixels as lightness (0 to 1), chroma (how colourful, 0 to about 0.4) and
hue (an angle round the colour wheel, in degrees). Those three are much easier to change by hand than red,
green and blue.

```python
lch = astronaut.to_array("oklch")
print("lightness", lch[..., 0].min(), "to", lch[..., 0].max())
print("most colourful pixel:", lch[..., 1].max().round(3))
```

```text
lightness 0.0 to 1.0
most colourful pixel: 0.193
```

`grayscale()` keeps only how light each pixel looks.

```python
grey = astronaut.grayscale()
grey
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="480"></p>

Multiply the chroma to make the colours bolder or softer, then `svg.Image(array, space="oklch")` turns the
numbers back into a picture. Lightness is untouched, so nothing gets darker or brighter.

```python
def with_chroma(factor: float) -> svg.Image:
    """The portrait with its chroma times *factor*."""
    changed = lch.copy()
    changed[..., 1] *= factor
    return svg.Image(changed, space="oklch")


bold, soft = with_chroma(1.8), with_chroma(0.4)
bold
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="480"></p>

Adding to the hue turns every colour round the wheel: the orange suit becomes green-blue.

```python
turned = lch.copy()
turned[..., 2] = (turned[..., 2] + 150) % 360
turned = svg.Image(turned, space="oklch")
turned
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="480"></p>

Keep one colour: pixels whose hue is near orange keep their chroma, all others lose it.

```python
orange = lch.copy()
distance = np.abs((orange[..., 2] - 55 + 180) % 360 - 180)
orange[..., 1] *= np.clip(1 - (distance - 15) / 20, 0, 1)
only_orange = svg.Image(orange, space="oklch")
only_orange
```

<p align="center"><img src="outputs/13-1.png" alt="Output of cell 13" width="480"></p>

All five side by side, each with its name centred 5 units under it.

```python
SCALE, GAP = 0.4, 10
width, height = COLUMNS * SCALE, ROWS * SCALE
versions = {"grey": grey, "bold": bold, "soft": soft, "hue +150": turned, "only orange": only_orange}
strip = svg.Document(len(versions) * (width + GAP) + GAP, height + 2 * GAP + 18)
strip.rect(0, 0, strip.root.width, strip.root.height, fill="#0f172a")
for index, (name, picture) in enumerate(versions.items()):
    shown = strip.add(svg.Image(picture.rasterize(scale=SCALE), GAP + index * (width + GAP), GAP, width, height))
    strip.text(name, font_size=12, fill="#e2e8f0",
               font_family="Arial, Helvetica, sans-serif").top_center = shown.bottom_center + (0, 5)
strip
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="480"></p>

Save the strip.

```python
strip.save("03_photo_colours.svg")
```

```text
WindowsPath('03_photo_colours.svg')
```

## The photo as colours

`svg.Color` holds one colour or a whole grid of them. `astronaut.color` is the portrait as a `(600, 480)`
grid of colours: index it like a numpy array and each item is one `svg.Color`.

```python
colors = astronaut.color
one = svg.Color.parse("tomato")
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

<p align="center"><img src="outputs/21-1.png" alt="Output of cell 21" width="364"></p>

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
wash = svg.Color.parse("#f97316").over(colors, opacity=0.35)
inked = svg.Color.parse("#93c5fd").blend(wash, "multiply")
svg.Image(inked)
```

<p align="center"><img src="outputs/25-1.png" alt="Output of cell 25" width="480"></p>

A gradient takes a 1-D colour array as its stops, and `gradient.at(t)` reads colours off it, so it works
as a colour map: each pixel's lightness picks a colour along the ramp.

```python
ramp = svg.LinearGradient(svg.Color(["#0f172a", "#7c3aed", "#f97316", "#fde68a"]))
false_colour = svg.Image(ramp.at(colors.to("oklab")["l"]))
false_colour
```

<p align="center"><img src="outputs/27-1.png" alt="Output of cell 27" width="480"></p>

Units take arrays too: `svg.mm(...)` turns millimetres into pixels, here the tile size and gap of a strip
meant for print.

```python
TILE, MARGIN = svg.mm(np.array([50.0, 4.0]))
tiles = {"blue suit": blue_suit, "brighter": svg.Image(brighter), "washed": svg.Image(inked),
         "false colour": false_colour}
maths = svg.Document(len(tiles) * (TILE + MARGIN) + MARGIN, TILE * ROWS / COLUMNS + 2 * MARGIN + 18)
maths.rect(0, 0, maths.root.width, maths.root.height, fill="#0f172a")
for index, (name, picture) in enumerate(tiles.items()):
    tall = TILE * picture.shape[0] / picture.shape[1]
    shown = maths.add(svg.Image(picture.rasterize(scale=TILE / picture.shape[1]), MARGIN + index * (TILE + MARGIN),
                                MARGIN, TILE, tall))
    label = maths.text(name, font_size=12, fill="#e2e8f0", font_family="Arial, Helvetica, sans-serif")
    label.top_center = (shown.center.x, TILE * ROWS / COLUMNS + MARGIN + 5)
maths
```

<p align="center"><img src="outputs/29-1.png" alt="Output of cell 29" width="480"></p>

Save it. Next: [4.4 Filters](../04_filters/) adds shadows and glows.

```python
maths.save("03_colour_maths.svg")
```

```text
WindowsPath('03_colour_maths.svg')
```
