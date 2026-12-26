# Render to pixels

To get the pixels of a drawing, call `rasterize`: svgwriter renders with skia and returns a numpy array of
shape `(height, width, 4)`, RGBA floats from 0 to 1.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
doc.circle(100, 50, 40, fill="teal")

pixels = doc.rasterize()                          # float32 RGBA in 0..1, shape (100, 200, 4)
hires = doc.rasterize(scale=4)                    # (400, 800, 4)
thumb = doc.rasterize(pixels=(64, 64), padding=10)  # exact size, drawing fitted and centered
wide = doc.rasterize(pixels=400)                  # one int is the longer side: shape (200, 400, 4)
flat = doc.rasterize(background="white")          # transparent unless a background is given
print(pixels.shape, hires.shape, thumb.shape, wide.shape, pixels[50, 100])
doc
```

The options are:

| Keyword | Default | What it does |
|---|---|---|
| `scale` | 1 | pixels per user unit |
| `pixels` | the page size times `scale` | an exact `(width, height)`, or one int for the longer side; the drawing is fitted and centered |
| `padding` | 0 | a margin around the content, in user units |
| `background` | transparent | a color painted behind the drawing |

`rasterize` gives an array to compute with. For a file, `doc.export("png", scale=2)` returns PNG bytes and
`doc.save("page.png")` writes one; JPEG, WebP, TIFF and the other raster formats take `dpi=`, `quality=`
and their own options (see the [export guide](export.md#what-each-format-keeps)). For a picture to place
in a drawing, `doc.to_image(scale=2)` returns an `svg.Image` element, and `svg.Image(array)` wraps any
array, so pixels you computed can be placed, saved or rendered again
(see [Images](images.md)):

```python
png = doc.export("png", scale=2)                  # PNG bytes
picture = doc.to_image(scale=2)                   # an <image> element of the page, 200 by 100 units
dimmed = svg.Image(pixels * [1, 1, 1, 0.5])       # pixels you changed, as an element again
svg.show(picture, dimmed)
```

Single elements render on their own, over their stroke-inclusive bounds, with the same options:

```python
star = svg.paths.star(0, 0, 20, fill="gold", stroke="black")
print(star.rasterize(scale=2, padding=2).shape)
star
```

## Animated drawings

`rasterize` draws the drawing as written, without its animation. `svg.ops.rasterize(doc, seconds=1.5)`
renders the moment 1.5 seconds in (the same as `doc.snapshot(1.5).rasterize()`), and also takes SVG text
in place of a document:

```python
clock = svg.Document(60, 60)
hand = clock.rect(29, 8, 2, 22, fill="black", anchor="bottom")
hand.animate.spin(4)
quarter = svg.ops.rasterize(clock, seconds=1)     # the hand a quarter of the way round
svg.show(svg.Image(quarter), clock.snapshot(1))
```

Animated GIF, APNG, WebP and video play every frame; see
[Inspecting and saving](animation.md#inspecting-and-saving) and [Video files](scenes-and-video.md#video-files).

## What the renderer handles

skia's SVG renderer does not load images, draw text or apply `<style>` sheets. svgwriter renders a working
copy of the document in which:

- CSS rules are resolved into attributes,
- every `<text>` is drawn as glyph outlines, one path per styled run,
- embedded images, and images linked to local files (resolved against the document's file and
  `xml:base`), are drawn in paint order with their transforms, aspect ratio, opacity and clip.

The document you pass is never modified. Output is deterministic: the same document gives the same
pixels and the same file bytes.

## Fonts

Text renders with the fonts svgwriter measures with: families registered in `svg.registry.font` first,
then installed ones, with per-character fallback for scripts and emoji the chosen font lacks
(see [Fonts and scripts](text.md#fonts-and-scripts)). `font-family` may list fallbacks
(`"Inter, Arial, sans-serif"`); the first one found wins, and a warning names the substitute when none is
found. For pixels that are the same on every machine, use the bundled DejaVu Sans
([The bundled font](text.md#the-bundled-font)) or register the font files you use.

## Many documents at once

skia holds Python's global lock, so threads do not speed up rendering; processes do.
`svg.ops.rasterize_many(documents, processes=None, dtype=numpy.float32, **options)` renders a batch in
worker processes (each document travels as SVG text) and returns the arrays in order; `options` are those
of `rasterize`, and `dtype=numpy.uint8` returns 0 to 255 values, four times less data to move between
processes. Animated exports take `processes=` too: `doc.save("clip.gif", processes=None)`. Pools start
in about a second, so they pay off for batches of a few dozen non-trivial drawings (smaller batches run in
this process); scripts on Windows and macOS need the usual `if __name__ == "__main__":` guard.

```python
import numpy as np

frames = [clock.snapshot(seconds) for seconds in np.linspace(0, 4, 8, endpoint=False)]
arrays = svg.ops.rasterize_many(frames, processes=1, dtype=np.uint8)   # processes=None: one per CPU
print(len(arrays), arrays[0].dtype, arrays[0].shape)
svg.show(*frames)
```

For thousands of shapes in one drawing rather than many drawings, see [Batches](batches.md).
