"""# Photos

You will build: a word filled with a night city, a knockout poster of Mount Fuji, a photo in a soft heart,
a duotone print and a halftone made of real circles.

Run it from this folder with ``python photos.py``, or open ``photos.ipynb``. The two photos in this folder are
public domain (CC0); see ``CREDITS.md``.
"""

import numpy as np

import svgwriter as svg

# %% [markdown]
# `Image.open` reads a JPEG or PNG into pixels. Both photos are 800 pixels wide, so their pixel grids line up
# with an 800-unit document. Photos make large SVGs, so each result is shown here as a half-size picture.

# %%
city = svg.Image.open("tokyo.jpg")
mountain = svg.Image.open("fuji.jpg")
ROWS, COLUMNS = city.shape
print(city.shape, mountain.shape)
svg.Image(city.rasterize(scale=0.5))

# %% [markdown]
# ## A word filled with a photo
#
# `image.pixels & shape` keeps the pixels inside the shape. The shape can be anything you can draw, here bold
# text, so the city shows only through the letters.

# %%
BOLD = {"font_family": "Arial, Helvetica, sans-serif", "font_weight": "bold", "text_anchor": "middle"}
word = svg.text("TOKYO", x=COLUMNS / 2, y=ROWS / 2 + 70, font_size=200, **BOLD)

filled = svg.Document(COLUMNS, ROWS)
filled.rect(0, 0, COLUMNS, ROWS, fill="#0b1020")
filled += svg.Image(city.pixels & word)
svg.Image(filled.rasterize(scale=0.5))

# %% [markdown]
# ## A knockout poster
#
# `-` cuts the text out of the mountain, and `|` lays what is left over the city, so the city shows through
# the holes. The mountain photo is a little taller, so only its top rows, as many as the city has, are kept.

# %%
sky = svg.Image(mountain.rgba()[:ROWS]).pixels
title = svg.text("FUJI", x=COLUMNS / 2, y=ROWS - 40, font_size=210, **BOLD)
poster = svg.Document(COLUMNS, ROWS)
poster += svg.Image((sky - title) | city.pixels)
svg.Image(poster.rasterize(scale=0.5))

# %% [markdown]
# ## A photo with a soft edge
#
# The shape that cuts the photo can carry a filter. A blurred heart has soft edges, and `&` turns that blur
# into a gradual alpha, so the city fades out instead of stopping at a hard line.

# %%
heart = svg.paths.heart(COLUMNS / 2, ROWS / 2 + 10, 400, fill="black", filter=svg.filters.blur(12))
framed = svg.Document(COLUMNS, ROWS)
framed.rect(0, 0, COLUMNS, ROWS, fill="#f5efe6")
framed += svg.Image(city.pixels & heart)
svg.Image(framed.rasterize(scale=0.5))

# %% [markdown]
# ## Duotone
#
# Turn the mountain grey and stretch it to the full range, then `composite` it with two colours: `"multiply"`
# tints the light parts coral and `"screen"` lifts the shadows to deep violet.

# %%
grey = mountain.color.mean(axis=2, keepdims=True)
grey = (grey - grey.min()) / np.ptp(grey)
coral = np.array([[[1.0, 0.55, 0.45, 1.0]]])
violet = np.array([[[0.12, 0.1, 0.35, 1.0]]])
duotone = svg.Image(np.repeat(grey, 3, axis=2)).pixels.composite(coral, "multiply").composite(violet, "screen")
print_ = svg.Document(*mountain.shape[::-1])
print_ += svg.Image(duotone)
svg.Image(print_.rasterize(scale=0.5))

# %% [markdown]
# ## Halftone
#
# `rasterize` turns any element into a numpy array; at `scale=1/8` each value is the average of an 8 by 8
# block of the photo. Each block becomes one circle whose area grows with how dark the block is, drawn as a
# single batch.

# %%
STEP = 8
blocks = mountain.rasterize(scale=1 / STEP)
light = blocks[..., :3] @ [0.3, 0.59, 0.11]
low, high = np.percentile(light, [2, 99])
dark = 1 - np.clip((light - low) / (high - low), 0, 1)
rows, columns = dark.shape
y, x = (np.mgrid[0:rows, 0:columns] + 0.5) * STEP

halftone = svg.Document(columns * STEP, rows * STEP)
halftone.rect(0, 0, columns * STEP, rows * STEP, fill="#f8f4ec")
halftone.add(svg.batch.circles(x.ravel(), y.ravel(), 0.6 * STEP * np.sqrt(dark).ravel(), fill="#1e293b"))
print(len(halftone[-1]), "circles")
svg.Image(halftone.rasterize(scale=0.5))

# %% [markdown]
# Save them. This is the last step of the learning path; the [demos](../../demos/) show whole projects.

# %%
filled.save("28_filled.svg")
poster.save("28_poster.svg")
framed.save("28_heart.svg")
print_.save("28_duotone.svg")
halftone.save("28_halftone.svg")
