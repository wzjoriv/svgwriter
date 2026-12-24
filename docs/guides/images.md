# Images and pixels

Put photos and pixel arrays into a drawing, size and crop them, and work on their pixels as numpy arrays:
read, grade, recolor and combine them. Patterns turn into tiles of pixels and back. Colors themselves are in
{doc}`colors`.

## Put a picture in a drawing

`svg.Image.open(path)` reads a PNG, JPEG, WebP, GIF or BMP file and embeds it, so the SVG carries the picture.
Give one side and the other follows the picture's shape; give both and `preserve_aspect_ratio=` says how it
fits the box: `"xMidYMid meet"` shows all of it, letterboxed (SVG's default), `"xMidYMid slice"` fills the box
and crops the rest, `"none"` stretches it:

```python
import numpy as np
from pathlib import Path

import svgwriter as svg

y, x = np.mgrid[0:1:90j, 0:1:160j]                  # a 160 x 90 stand-in for a photo
Path("photo.jpg").write_bytes(svg.Image(np.dstack([0.2 + 0.6 * x, 0.4 + 0.4 * y, 0.9 - 0.5 * x])).encode("jpeg"))

photo = svg.Image.open("photo.jpg", width=120)      # height 67.5, from the picture's shape
square = {"width": 80, "height": 80}
fitted = svg.Image.open("photo.jpg", **square, preserve_aspect_ratio="xMidYMid meet")    # all of it
cropped = svg.Image.open("photo.jpg", **square, preserve_aspect_ratio="xMidYMid slice")  # fills, cropped
print(photo.height, photo.shape, photo.channels)    # 67.5 (90, 160) 3: rows and columns of pixels, channels
row = svg.Document()
row += svg.HStack(photo, svg.Overlay(svg.rect(0, 0, 80, 80, fill="#e2e8f0"), fitted), cropped, gap=12, padding=6)
row
```

- **Embed or link.** `Image.open` embeds; `svg.Image("photo.jpg", x, y, width, height)` only links to the
  file, so the SVG stays small but needs the file beside it. Rendering and export read linked local files. A
  linked image has no pixels in Python: `encode()`, `to_array()`, `grayscale()` and the pixel operations raise
  a `TypeError` that says to use `Image.open()`.
- **File size.** Embedded pixels are written as PNG. A JPEG opened with `Image.open` keeps its own bytes until
  you edit its pixels; `format="jpeg", quality=` writes any opaque image as JPEG, far smaller for photos.
- **Pixel art.** `image_rendering="pixelated"` keeps pixels square when the picture is scaled up instead of
  blurring them.
- **Placing.** An image is an element like any other: `place`, `align`, `fit`, layouts, clipping
  ([Clipping and masking](paths.md#clipping-and-masking)) and filters all work on it.

Every format keeps images except TikZ and the CAD and plotter formats (DXF, HPGL, G-code); see
[What each format keeps](export.md#what-each-format-keeps).

## Images are numpy arrays

`svg.Image(array)` embeds pixels. They are stored as float32 channels in their own color space, sRGB
`(H, W, 3)` (or `(H, W, 1)` for grayscale) unless another space is given, read with `img.to_array()`, and
`alpha`, which is the scalar `1.0` when the
image is opaque, a float when it is uniform, and otherwise a float32 array that broadcasts against the
pixels, kept in the shape given (a row, column or full grid) with a trailing axis. `img.color` is the
pixels as a `(H, W)` `svg.Color` in their space with their alpha, for color math. `img.shape` is that
`(H, W)` pixel grid: unlike a numpy array it leaves out the channels, whose count changes with the space
(`img.channels`, and `img.to_array().shape` is the full `(H, W, C)`).

```python
y, x = np.mgrid[0:64, 0:64] / 63
img = svg.Image(np.dstack([x, y, 1 - x]), 10, 10, 80, 80)        # floats 0..1
img.alpha = np.clip(1.4 - 2 * np.hypot(x - 0.5, y - 0.5), 0, 1)  # (H, W) broadcasts
img.color = img.color.darken(0.2)                                # a (64, 64) Color
print(img.shape, img.color.shape, img.alpha.shape)
data = img.encode("png")
img
```

Alpha is any shape that broadcasts against the pixel grid: a row `(W,)` fades left to right, a column
`(H, 1)` fades top to bottom, and only that row or column is stored:

```python
import numpy as np

doc = svg.Document(200, 100)
doc.rect(0, 0, 200, 100, fill="white")
doc.text("behind", x=100, y=58, font_size=28, text_anchor="middle")
color = np.ones((60, 80, 3)) * (0.06, 0.46, 0.43)
across = doc.add(svg.Image(color, 10, 20, alpha=np.linspace(0, 1, 80)))      # row (W,)
down = doc.add(svg.Image(color, 110, 20, alpha=np.linspace(1, 0, 60)[:, None]))  # column (H, 1)
print(across.alpha.shape, down.alpha.shape)  # (1, 80, 1) (60, 1, 1)
doc
```

uint8 arrays are divided by 255. Without a width and height an embedded image is one user unit per pixel.
`img.encode(format)` gives the file bytes (`"png"`, `"jpeg"`, `"webp"`, `"bmp"`, `"gif"` or `"ppm"`).

Any element can become an image: `el.to_image(scale=2)` rasterizes it and places the result where the
element was.

## Color spaces and channels

Arrays can come in any CSS color space or as CMYK: `svg.Image(array, space="oklch")` keeps them in that
space, `img.to_array()` reads them back as stored, and `img.to_array("srgb")` or any other space converts.
Drawing, encoding and filters use the sRGB view. Channels use their CSS units (Lab lightness `0..100`,
OKLab/OKLCH lightness `0..1`, hues in degrees, HSL and HWB `0..1`), and an extra last channel is alpha.
Colors outside the sRGB gamut (a vivid Display P3 red, a boosted chroma) are kept as values below 0 or
above 1 and only clipped when the image is encoded, so a round trip through another space loses nothing:

```python
import numpy as np

y, x = np.mgrid[0:64, 0:64] / 63
img = svg.Image(np.dstack([x, y, 1 - x]) * 0.6 + 0.2)
lch = img.to_array("oklch")               # (64, 64, 3): lightness, chroma, hue
lch[..., 1] *= 1.8                        # more vivid, same lightness
vivid = svg.Image(lch, space="oklch")
gray = vivid.grayscale()                  # one channel, alpha kept
print(vivid.channels, gray.channels, img.to_array("cmyk", alpha=True).shape)
svg.show(img, vivid, gray)
```

`space="cmyk"` takes four channels with `1` as full ink and reads them as ink on a coated press (the
built-in "Coated CMYK" profile of LittleCMS, close to ISO 12647-2 PC1), so pure black pixels come back as
`0, 0, 0, 1` and the first conversion takes a few seconds while that profile is built. For the real
press pass the printer's ICC profile instead, which goes through LittleCMS:
`svg.Image(ink, profile=open("press.icc", "rb").read())` and `img.to_array(profile=...)`. CMYK pixels stay
ink: `img.color["k"] *= 0.9` changes the black plate alone, `img.encode("tiff")` writes the ink with its
profile, and a CMYK TIFF opens with its plates and profile. A PDF holds the ink too, with or without
`icc=`, and reopens with it. Add alpha by
assigning `img.alpha`, and remove it with `img.alpha = 1.0`. `svg.colors.convert_array(values, "srgb",
"lab")` converts any `(..., 3)` array between the CSS spaces.

## Channel names

Every channel goes by name, in any case. The short names come from the color space itself (`r g b`,
`l a b`, `l c h`, `h w b`, `x y z`, and `c m y k` for CMYK); the CSS long spellings work too
(`"lightness"`, `"chroma"`, `"hue"`, `"saturation"`, `"whiteness"`). `to_array(..., channel=...)` returns
one plane instead of all channels, and a wrong name lists the ones to write:

```python
black = img.to_array("cmyk", channel="k")          # (H, W): the black ink
hue = img.to_array("oklch", channel="hue")
# img.to_array("cmyk", channel="x") raises KeyError: 'cmyk' has no channel 'x'; it has ['c', 'm', 'y', 'k']
```

With a press profile the names come from the profile: a DeviceN (nCLR) profile that lists its inks
gives `channel="PANTONE 185 C"`, matched without regard to case. A profile without ink names has
`ch1`, `ch2` and so on. Ink values run `0..1` (`1` is full ink), and a wrong channel count in
`svg.Image(array, space="cmyk")` says which channels it expects. Color arrays hold the same channels, so
`img.color["k"]` is the black plate.

`img.color` (the same as `img.pixels.color`) reads the pixels as a `(H, W)` color array with their
alpha, and assigning one in any space writes it back: the image takes the color's channels and its space,
so it looks the same and later edits happen in that space. `np.asarray(img.color)` gives the numbers:

```python
img.color = img.color.mix("white", 0.3, space="oklch")      # mixed in OKLCH, kept in sRGB
img.color = img.color.to("oklch")                           # same look, now stored as OKLCH
print(img.color.space, img.to_array().shape)                # oklch (64, 64, 3)
softer = svg.Image(img.color.lighten(0.1))
svg.show(img, softer)
```

## Color grading with LUTs

A look, the color grade of a film or a photo preset, travels as a `.cube` file: a 3D lookup table that maps
every RGB color to its graded color. `img.grade(look)` applies one to an image's pixels and returns the graded
copy (`svg.Pixels` has the same method); `amount=` mixes the look with the original. `svg.colors.to_cube(look,
path)` writes a look of your own: a function that takes a color array and returns the graded colors, sampled on
a `size` cubed grid (33 by default), so any color math in this guide becomes a LUT that image and video editors
read too:

```python
import numpy as np


def teal_and_orange(colors):
    lch = colors.to("oklch")
    warm = lch.mix("#ff9a3c", 0.25, space="oklch")
    cool = lch.mix("#1b6f7a", 0.25, space="oklch")
    return svg.Color(np.where((lch["l"] > 0.55)[..., None], warm.channels, cool.channels), space="oklch")


svg.colors.to_cube(teal_and_orange, "teal-orange.cube", size=17, title="Teal and orange")
v, u = np.mgrid[0:48, 0:64] / 63
still = svg.Image(np.dstack([u, v * 0.8 + 0.1, 1 - u * 0.7]), 0, 0, 64, 48)
graded = still.grade("teal-orange.cube")
subtle = still.grade("teal-orange.cube", amount=0.4)
print(graded.to_array().shape, graded.x)
svg.show(still, graded, subtle)
```

The look is applied to the sRGB view of the pixels, clipped to `0..1` as a LUT covers that range, and alpha
is kept; a file is read once and reused until it changes. `look` may also be the bytes of a `.cube` file, an
ICC device link (a file or an `lcms2.Profile` from RGB to RGB, such as `lcms2.Profile.from_cube(...)`), or a
name: `svg.registry.profile("teal-orange", "teal-orange.cube")` registers the look, and
`still.grade("teal-orange")` uses it. `svg.colors.to_cube` resamples any of these at another `size`. A LUT
changes pixels only: shapes and text keep their colors, and an SVG filter has no 3D lookup to carry a look
into the file.

## Patterns

A `<pattern>` repeats a tile. It converts both ways:

```python
dots = svg.Pattern(svg.circle(5, 5, 3, fill="crimson"), width=10, height=10, pattern_units="userSpaceOnUse")
tile = dots.to_image(scale=4)                 # one tile as pixels
again = svg.Pattern.from_image(tile)          # pixels as a pattern
badge = svg.circle(30, 30, 25, fill=dots, stroke="black")
plain = badge.expand_pattern()                # tiles clipped to the circle: plain vector graphics
view = svg.Document(200, 70)                  # the tile enlarged beside the pattern it makes
tile.x, tile.y, tile.width, tile.height = 5, 5, 60, 60
view += [tile, svg.rect(75, 5, 120, 60, fill=again)]
svg.show(dots, badge, plain, view)
```

`expand_pattern()` is for targets without pattern support (plotters, cutters, some editors);
`pattern.tiles(area)` gives the tile copies on their own.

## Compositing images

An image's pixels combine with the Porter-Duff operators of `feComposite`: on `Pixels`, `a | b` is
*a* over *b*, `a & b` keeps *a* where *b* is opaque, `a - b` keeps *a* where *b* is not, and `a ^ b`
keeps whatever is not shared. `a * b` is the multiply blend. `a.composite(b, operator)` takes any
`feComposite` operator or `feBlend` mode by name: `"over"`, `"in"`, `"out"`, `"atop"`, `"xor"`,
`"arithmetic"` (with `k=(k1, k2, k3, k4)`), `"multiply"`, `"screen"`, `"darken"`, `"lighten"`.

```python
photo = svg.Image(np.dstack([x, y, 1 - x]))                 # 64 x 64
shade = svg.Image(np.zeros((64, 64)), alpha=0.4)            # 40% black
dimmed = shade.pixels | photo.pixels                        # the shade over the photo, pixel for pixel
light = photo.pixels.composite(svg.Image(np.full((64, 64), 0.5)).pixels, "screen")   # lightened by mid gray
badge = photo.pixels & svg.circle(32, 32, 32)               # masked by a shape
title = photo.pixels.on_grid(svg.text("hi", x=4, y=20, fill="white")) | photo.pixels   # text over the photo
print(dimmed.shape, svg.Image(badge.rgba()).shape)
results = [svg.Image(result.rgba()) for result in (dimmed, light, badge, title)]   # each result as an image
row = svg.Document()
row += svg.HStack(photo, *results, gap=10, padding=6, fill="#e2e8f0")
row
```

Two pixel grids combine pixel for pixel, so their shapes must broadcast. An element or a whole document
on the other side is first drawn onto the pixels' own grid (one user unit per pixel, origin at the
top-left pixel); `pixels.on_grid(element)` gives that rendering by itself. `svg.Image(pixels.rgba())`
places a result. On
elements the operators keep their other meanings: `img * 2` scales and `img - (dx, dy)` moves.
`svg.ops.composite_rgba` works on raw RGBA arrays that broadcast, so a `(1, 1, 4)` color
composites onto a whole image.
