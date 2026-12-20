# Photo colors

You will build: a strip of five versions of an astronaut's portrait, made by changing its colors in OKLCH:
gray, bolder, softer, hue-turned and one color kept while the rest turns gray.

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

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Photo colors" width="480"></p>

`to_array("oklch")` gives the same pixels as lightness (0 to 1), chroma (how colorful, 0 to about 0.4) and
hue (an angle round the color wheel, in degrees). Those three are much easier to change by hand than red,
green and blue.

```python
lch = astronaut.to_array("oklch")
print("lightness", lch[..., 0].min(), "to", lch[..., 0].max())
print("most colorful pixel:", lch[..., 1].max().round(3))
```

```text
lightness 0.0 to 1.0
most colorful pixel: 0.193
```

`grayscale()` keeps only how light each pixel looks.

```python
gray = astronaut.grayscale()
```

Multiply the chroma to make the colors bolder or softer, then `svg.Image(array, space="oklch")` turns the
numbers back into a picture. Lightness is untouched, so nothing gets darker or brighter.

```python
def with_chroma(factor: float) -> svg.Image:
    """The portrait with its chroma times *factor*."""
    changed = lch.copy()
    changed[..., 1] *= factor
    return svg.Image(changed, space="oklch")


bold, soft = with_chroma(1.8), with_chroma(0.4)
```

Adding to the hue turns every color round the wheel: the orange suit becomes green-blue.

```python
turned = lch.copy()
turned[..., 2] = (turned[..., 2] + 150) % 360
turned = svg.Image(turned, space="oklch")
```

Keep one color: pixels whose hue is near orange keep their chroma, all others lose it.

```python
orange = lch.copy()
distance = np.abs((orange[..., 2] - 55 + 180) % 360 - 180)
orange[..., 1] *= np.clip(1 - (distance - 15) / 20, 0, 1)
only_orange = svg.Image(orange, space="oklch")
```

All five side by side, 192 units wide each, with its name 5 units under it. A `VStack` (module 6) puts a
picture above its name, and an `HStack` lines the five up on a light strip, 10 units apart.

```python
LABEL = {"font_size": 12, "fill": "#334155", "font_family": "Arial, Helvetica, sans-serif"}


def strip_of(pictures: dict[str, svg.Image], width: float, gap: float = 10) -> svg.Document:
    """The pictures in a row, each scaled to *width* and named underneath, *gap* apart."""
    doc = svg.Document()
    doc += svg.HStack(*(svg.VStack(picture.clone().scale(width / picture.shape[1]), svg.text(name, **LABEL), gap=5,
                                   align="center") for name, picture in pictures.items()),
                      gap=gap, padding=gap, fill="#f8fafc")
    return doc


versions = {"gray": gray, "bold": bold, "soft": soft, "hue +150": turned, "only orange": only_orange}
strip = strip_of(versions, 192)
strip
```

<p align="center"><img src="outputs/15-1.png" alt="Figure 2 of Photo colors" width="480"></p>

Save the strip. Next: [4.4 Photo editing](../04_photo_editing/) crops, masks and mixes photos as
arrays of colors.

```python
strip.save("03_photo_colours.svg")
```
