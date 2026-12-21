# Project: a photo poster

You will build: a travel poster of Mount Fuji with a warm, framed photo, a dotted band, a title with a shadow
and a word that snows.

Run it from this folder with ``python photo_poster.py``, or open ``photo_poster.ipynb``. The photo is public
domain (CC0): "Mount Fuji from Mount Tonmaku" by Alpsdake on Wikimedia Commons.

Skills from this module: pixel arrays (lesson 1), photos (lesson 2), filters (lesson 4), ready-made patterns
(lesson 5) and effects (lesson 6).

```python
import numpy as np

import svgwriter as svg
```

Open the photo and keep a tall slice from its middle: rows are the first index of the pixel array and
columns the second, as in numpy.

```python
WIDTH, HEIGHT, PHOTO = 400, 600, 440
mountain = svg.Image.open("assets/fuji.jpg")
crop = mountain.to_array(alpha=True)[40:40 + PHOTO, 200:200 + WIDTH].copy()
print(mountain.shape, "->", crop.shape[:2])
svg.Image(crop)
```

```text
(533, 800) -> (440, 400)
```

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Project: a photo poster" width="416"></p>

Pixels are numbers, so you can paint with numpy: the bottom of the photo fades into the poster's ink blue.

```python
INK = np.array([0.06, 0.09, 0.2])
fade = np.clip((np.arange(PHOTO) - 300) / 140, 0, 1)[:, None, None]
crop[..., :3] = crop[..., :3] * (1 - fade) + INK * fade
svg.Image(crop)
```

<p align="center"><img src="outputs/05-1.png" alt="Figure 2 of Project: a photo poster" width="416"></p>

Place the photo on the poster. A vignette filter darkens its edges like an old print, and a warm filter on
the group around it adds a golden light. One element takes one filter, so the group carries the second.

```python
poster = svg.Document(WIDTH, HEIGHT)
poster.rect(0, 0, WIDTH, HEIGHT, fill="#0f1733")
photo = svg.Image(crop, 0, 0, WIDTH, PHOTO)
photo.filter = svg.filters.vignette(0.5)
frame = poster.group(filter=svg.filters.warm(0.4))
frame += photo
poster
```

<p align="center"><img src="outputs/07-1.png" alt="Figure 3 of Project: a photo poster" width="400"></p>

A dotted band from `svg.patterns` along the bottom, for the small print.

```python
band = poster.rect(0, HEIGHT - 70, WIDTH, 70,
                   fill=svg.patterns.dots(gap=8, radius=1.2, color="#334155", background="#0f1733"))
poster.text("JAPAN  ·  HONSHU  ·  3,776 m", font_size=14, letter_spacing=3, fill="#cbd5e1",
            font_family="Arial, Helvetica, sans-serif").center = band.center
poster
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Project: a photo poster" width="400"></p>

The title sits over the bottom of the photo, its foot 10 units below the photo's bottom edge, and gets a drop
shadow so it stands out from the photo.

```python
title = poster.text("FUJI", font_size=96, font_weight="bold", fill="#fef3c7", font_family="Georgia, serif")
title.align(photo, "bottom_center", offset=(0, 10))
title.filter = svg.filters.drop_shadow(0, 4, blur=4, color="black", opacity=0.6)
poster
```

<p align="center"><img src="outputs/11-1.png" alt="Figure 5 of Project: a photo poster" width="400"></p>

The line 16 units under it snows. The effect keeps it as real text and plays in a browser.

```python
line = poster.text("Come for the winter snow", font_size=22, fill="#e2e8f0", font_family="Georgia, serif")
line.below(title, gap=16)
line.effect("snow")
poster
```

<p align="center"><img src="outputs/13-1.png" alt="Figure 6 of Project: a photo poster" width="400"></p>

Save the poster as an SVG and a PNG; `seconds=4` picks the moment of the snow to print.
Next: [5.1 Typography](../../05_text/01_typography/) styles text.

```python
poster.save("08_poster.svg")
poster.save("08_poster.png", scale=2, seconds=4)
```
