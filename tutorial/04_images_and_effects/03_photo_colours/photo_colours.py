"""# Photo colours

You will build: a strip of five versions of an astronaut's portrait, made by changing its colours in OKLCH:
grey, bolder, softer, hue-turned and one colour kept while the rest turns grey.

Run it from this folder with ``python photo_colours.py``, or open ``photo_colours.ipynb``. The photo is a NASA
portrait of astronaut Eileen Collins and is in the public domain; see ``assets/CREDITS.md``.
"""

import numpy as np

import svgwriter as svg

# %% [markdown]
# Open the photo. Like every picture, it is a grid of red, green and blue values.

# %%
astronaut = svg.Image.open("assets/astronaut.jpg")
ROWS, COLUMNS = astronaut.shape
print(astronaut.shape, astronaut.channels, "channels")
astronaut

# %% [markdown]
# `to_array("oklch")` gives the same pixels as lightness (0 to 1), chroma (how colourful, 0 to about 0.4) and
# hue (an angle round the colour wheel, in degrees). Those three are much easier to change by hand than red,
# green and blue.

# %%
lch = astronaut.to_array("oklch")
print("lightness", lch[..., 0].min(), "to", lch[..., 0].max())
print("most colourful pixel:", lch[..., 1].max().round(3))

# %% [markdown]
# `grayscale()` keeps only how light each pixel looks.

# %%
grey = astronaut.grayscale()
grey

# %% [markdown]
# Multiply the chroma to make the colours bolder or softer, then `svg.Image(array, space="oklch")` turns the
# numbers back into a picture. Lightness is untouched, so nothing gets darker or brighter.

# %%
def with_chroma(factor: float) -> svg.Image:
    """The portrait with its chroma times *factor*."""
    changed = lch.copy()
    changed[..., 1] *= factor
    return svg.Image(changed, space="oklch")


bold, soft = with_chroma(1.8), with_chroma(0.4)
bold

# %% [markdown]
# Adding to the hue turns every colour round the wheel: the orange suit becomes green-blue.

# %%
turned = lch.copy()
turned[..., 2] = (turned[..., 2] + 150) % 360
turned = svg.Image(turned, space="oklch")
turned

# %% [markdown]
# Keep one colour: pixels whose hue is near orange keep their chroma, all others lose it.

# %%
orange = lch.copy()
distance = np.abs((orange[..., 2] - 55 + 180) % 360 - 180)
orange[..., 1] *= np.clip(1 - (distance - 15) / 20, 0, 1)
only_orange = svg.Image(orange, space="oklch")
only_orange

# %% [markdown]
# All five side by side, each labelled.

# %%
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

# %% [markdown]
# Save the strip. Next: [4.4 Filters](../04_filters/filters.py) adds shadows and glows.

# %%
strip.save("03_photo_colours.svg")
