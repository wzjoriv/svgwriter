# Photo colours

You will build: a strip of five versions of an astronaut's portrait, made by changing its colours in OKLCH:
grey, bolder, softer, hue-turned and one colour kept while the rest turns grey.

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

All five side by side, each labelled.

```python
SCALE, GAP = 0.4, 10
width, height = COLUMNS * SCALE, ROWS * SCALE
versions = {"grey": grey, "bold": bold, "soft": soft, "hue +150": turned, "only orange": only_orange}
strip = svg.Document(len(versions) * (width + GAP) + GAP, height + 2 * GAP + 18)
strip.rect(0, 0, strip.root.width, strip.root.height, fill="#0f172a")
for index, (name, picture) in enumerate(versions.items()):
    x = GAP + index * (width + GAP)
    strip += svg.Image(picture.rasterize(scale=SCALE), x, GAP, width, height)
    strip.text(name, x=x + width / 2, y=height + GAP + 16, font_size=12, text_anchor="middle", fill="#e2e8f0",
               font_family="Arial, Helvetica, sans-serif")
strip
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="480"></p>

Save the strip. Next: [4.4 Filters](../04_filters/) adds shadows and glows.

```python
strip.save("03_photo_colours.svg")
```
