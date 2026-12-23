# Colors and images

## Colors

Colors are {class}`~svgwriter.Color` values. The usual ones are sRGB, with red, green, blue and alpha as
floats in `0..1` (as in matplotlib); others keep the channels of their own space: CSS spaces such as
OKLCH, CMYK ink and ICC profile colors (see [Ink and profile colors](#ink-and-profile-colors)).
Anything that takes a color also takes a name, CSS text or a 3/4-tuple or array:

```python
import svgwriter as svg

swatches = svg.Document(185, 50)
swatches.rect(0, 0, 185, 50, fill="#ddd")                     # something behind, so the alpha shows
swatches.rect(5, 5, 40, 40, fill="tomato")
swatches.rect(50, 5, 40, 40, fill="#ff6347cc")
swatches.rect(95, 5, 40, 40, fill="rgba(255, 99, 71, 0.8)")
swatches.rect(140, 5, 40, 40, fill=(1.0, 0.39, 0.28, 0.8))
c = svg.Color.from_uint8(255, 99, 71)          # 0..255 values are explicit
print(c.hex, c.rgba, c.uint8)
print(c.lighten(0.2).hex, c.mix("navy").hex, (c * 0.5).hex)
```

Tuples are always `0..1`; a value above 1 raises and points to `Color.from_uint8`. SVG 1.1 has no alpha
in colors, so a translucent `fill`, `stroke`, `stop-color` or `flood-color` also writes the matching
`*-opacity` attribute:

```python
print(svg.rect(0, 0, 1, 1, fill=(1, 0, 0, 0.5)))     # fill="#ff0000" fill-opacity="0.5"
```

### Named colors

`svg.colors` is the catalog of every CSS color name as a `Color`, so an editor completes them and they can be
adjusted like any color: `svg.colors.tomato`, `svg.colors.rebeccapurple`, `svg.colors.tomato.lighten(0.2)`.
`svg.colors.list()` gives the names, `svg.colors.get(name)` looks one up from a variable (an unknown name suggests
the closest) and `svg.colors.swatches()` is a sheet of them all. Strings keep working: `fill="tomato"` and
`fill=svg.colors.tomato` write the same file.

### CSS Color 4 text

`Color.from_string` (and every color argument) reads the CSS Color 4 functions and converts them to sRGB:

| Syntax | Channels |
| --- | --- |
| `rgb(255 0 0 / 50%)`, `rgba(255, 0, 0, 0.5)` | numbers are 0..255, percentages 0..100% |
| `hsl(120 100% 50%)`, `hsv(...)`, `hwb(120 20% 30%)` | hue (`deg`, `rad`, `grad`, `turn`), then percentages |
| `lab(54.29 80.8 69.89)`, `lch(54.29 106.84 40.85)` | CIE Lab/LCH on a D50 white |
| `oklab(0.628 0.2249 0.1258)`, `oklch(62.8% 0.2577 29.23)` | OKLab/OKLCH |
| `color(display-p3 1 0 0)` | `srgb`, `srgb-linear`, `display-p3`, `a98-rgb`, `rec2020`, `xyz`/`xyz-d65`, `xyz-d50` |
| `device-cmyk(0 1 1 0)` | naive CMYK with no profile |

Comma and space-separated forms both work, `/ alpha` sets the opacity and `none` is a zero channel.
For press-accurate CMYK use an ICC profile: a trailing `icc-color(...)` is kept with the color.

### Wide-gamut colors keep their space

`hex`, `rgba` and the SVG output are always sRGB, so colors outside its gamut (most of Display P3,
Rec. 2020 and high-chroma OKLCH) are clipped there. The color itself is not: a color parsed from
`lab()`, `lch()`, `oklab()`, `oklch()` or `color(<space> ...)` keeps its space and exact channels, and
mixing, tints, shades, differences and `to_css` start from them:

```python
green = svg.Color.from_string("color(display-p3 0 1 0)")
green.hex, green.space, green.in_gamut            # ('#00ff00', 'display-p3', False)
green.to("oklch").channels                        # exact OKLCH channels, unclipped
green.mix("white", 0.5, space="display-p3").to_css("display-p3")   # 'color(display-p3 0.5 1 0.5)'
svg.Color([0.7, 0.3, 145], space="oklch")         # build one directly
```

Spaces are `srgb`, `srgb-linear`, `display-p3`, `a98-rgb`, `rec2020`, `xyz-d65`, `xyz-d50`, `lab`,
`lch`, `oklab` and `oklch`. Colors given in sRGB (names, hex, `rgb()`, `hsl()`, tuples) carry no
`source` and behave exactly as plain sRGB values; conversions are cached.

`to_css(space)` writes CSS text in any of those spaces, plus `hsl` and `hwb`; the default `"srgb"` gives
the name, hex or `rgba(...)`:

```python
c = svg.Color.from_string("tomato")
c.to_css(), c.to_css("oklch", precision=3), c.to_css("display-p3")
# ('tomato', 'oklch(0.696 0.196 32.321)', 'color(display-p3 0.9283 0.4286 0.3199)')
```

### Adjusting colors

```python
c = svg.Color.from_string("#0f766e")
c.lighten(0.1), c.darken(0.1)          # HSL lightness
c.saturate(0.2), c.desaturate(0.2)     # HSL saturation
c.hue_rotate(30), c.complement()        # HSL hue
c.grayscale(), c.invert()              # same perceived lightness; negative
c.tint(0.3), c.shade(0.3)              # mixed with white or black in OKLab
c.mix("white", 0.3, space="oklch")     # mixed in OKLCH (see Mixing spaces below)
c.posterize(4), c.sepia(0.8)           # 4 levels per channel; the CSS sepia() filter
c.gamma(2.2)                           # every channel to a power, as feFuncX type="gamma"
c.contrast("white"), c.is_dark         # WCAG ratio; whether white text reads better
c.readable()                           # black or white, whichever has more contrast on c
c.delta("#0f7a70"), c.delta("#0f7a70", formula="2000")   # OKLab distance; CIEDE2000
```

`lighten` and `darken` move HSL lightness: they reach pure white and black at the ends and keep the hue,
which is what palettes expect. `tint` and `shade` mix with white or black in OKLab instead: white and
black lie on OKLab's neutral axis, so the OKLab hue stays exactly the same and lightness changes in
perceptually even steps.

### Mixing spaces

`mix` interpolates in any space CSS `color-mix()` knows, by the same names (`-` or `_`): `"srgb"` (the
default), `"srgb-linear"`, `"display-p3"`, `"a98-rgb"`, `"rec2020"`, `"lab"`, `"oklab"`, `"xyz"`
(`"xyz-d65"`) and `"xyz-d50"`, and the polar spaces `"hsl"`, `"hwb"`, `"lch"` and `"oklch"`, where the hue
travels round the color wheel. `to_css(space=)` takes the same names. The space changes the colors
in between, not the ends:

```python
spaces = ["srgb", "srgb-linear", "oklab", "lab", "oklch", "lch", "hsl"]
doc = svg.Document(330, 24 * len(spaces))
for row, space in enumerate(spaces):
    doc.text(space, x=0, y=24 * row + 15, font_size=11)
    for step in range(11):
        color = svg.Color.from_string("red").mix("blue", step / 10, space=space)
        doc.rect(90 + 22 * step, 24 * row + 2, 20, 20, fill=color)
doc
```

`"srgb"` averages the channels and dips into a dull purple; `"srgb-linear"` mixes light as it adds
physically, so the middle is brighter; `"oklab"` gives perceptually even steps. Polar spaces keep the
colors saturated because chroma, not the channels, is averaged.

In a polar space, `hue=` picks which way round the wheel the hue goes, as CSS hue interpolation methods
do: `"shorter"` (the default), `"longer"`, `"increasing"` (degrees only go up) or `"decreasing"`:

```python
red = svg.Color.from_string("red")
red.mix("blue", space="hsl").hex                   # '#ff00ff': 0 to 240 degrees the short way, by 300
red.mix("blue", space="hsl", hue="longer").hex     # '#00ff00': the long way, by 120
```

A gray has no hue, so mixing with white, black or a gray keeps the other color's hue and only
changes lightness and chroma, as in CSS.

`delta` is the Euclidean distance in OKLab (about 0.02 is just noticeable); `formula="2000"` is the
CIEDE2000 formula on CIE Lab, the standard in print and color science (about 1 is just noticeable).

### Ink and profile colors

A color for print is ink, not light: `space="cmyk"` holds cyan, magenta, yellow and black, `1` being
full ink, and `profile=` holds the values of a press's ICC profile, with the channel names the profile
gives (a spot ink such as `"PANTONE 185 C"` included). These colors keep their ink values: they are
converted only when you ask with `to()`, and every output that can carry ink writes them as they are.

```python
from lcms2 import Profile

ink = svg.Color([0, 0.6, 0.9, 0], space="cmyk")
black = svg.Color([0, 0, 0, 1], space="cmyk")
print(ink.space, ink["k"], ink.hex)                    # cmyk 0.0 and the sRGB preview
press = Profile("Coated CMYK")                          # or open("press.icc", "rb").read()
proofed = svg.Color([0.1, 0.5, 0.9, 0], profile=press)
print(proofed.space.channels, proofed.to("cmyk").space)
print((black * 0.5).channels, black.lighten(0.2).channels)   # tints stay on the black plate
print(str(ink), ink.svg_value())
```

- Arithmetic (`*`, `+`) works on the ink values themselves and needs both sides in one space; a color
  in another space raises with a hint to convert it first.
- `lighten`, `darken`, `mix` and the other perceptual operations work in OKLab and bring the result
  back into the color's space. A color that is black ink only stays black ink only.
- Equality compares the space and the values (to 9 decimals), so ink equal on screen but on different
  plates is not equal.
- `hex`, `rgb` and the other sRGB properties are the preview: plain `"cmyk"` is shown through the
  built-in "Coated CMYK" press of LittleCMS, and a profile color through its own profile.
- `str(color)` and `to_css()` write the color's own space, such as `device-cmyk(0 0.6 0.9 0)`.
- In SVG the paint holds the sRGB fallback, so every browser draws it, and the ink goes beside it:
  `fill="#f68733" svgwriter:fill-ink="device-cmyk(0 0.6 0.9 0)"`, or `icc-color(name, ...)` with the
  profile embedded once as a `<color-profile>`. Opening the file gives the same colors back. A color in a
  `style` keeps the fallback alone. `save(..., plain=True)` writes the fallback alone.

### Many colors at once

`svg.Color` also holds many colors: pass one argument, a list of colors or an array of channels
`(..., 3)` in a color space (`(..., 4)` with alpha last), and the result has a `shape`, the leading
axes. Alpha is kept apart from the channels, as in images, so `alpha=0.5` stays one float. `to`,
`lighten`, `darken` and `mix` work on the whole array at once and give the same colors as on single
colors; other adjustments run color by color. Single colors broadcast against arrays, and weights
and amounts may be arrays too. Indexing down to one color gives an ordinary `Color`:

```python
import numpy as np

palette = svg.Color(["tomato", "teal", "#ffd70080"])
ramp = svg.colors.red.mix("blue", np.linspace(0, 1, 5), space="oklch")
lab = palette.to("oklab")                   # channels in lab.channels, shape (3, 3)
print(ramp.hex, palette[2].hex, lab.shape, palette.has_alpha)
dots = svg.batch.circles(np.arange(5) * 12, 6, 5, fill=ramp)
faded = svg.Color(np.random.default_rng(0).random((100, 3)), alpha=0.5)
```

`np.asarray(colors)` gives the channels back, with alpha last when there is alpha. `fill=` and other
attributes take one color; batches take a color array as a per-item `fill` or `stroke`.

Gradients take a 1-D color array as their stops (alpha becomes `stop-opacity`), and `at(t)`
samples a gradient, so any gradient works as a color map:

```python
heat = svg.LinearGradient.from_colors(svg.Color(["black", "red", "yellow"]), offsets=[0, 0.4, 1])
values = np.random.default_rng(1).random((32, 48))
heatmap = svg.Image(heat.at(values))       # one color per value
```

### Shapes, channels and alpha

A color array behaves like a numpy array over its leading axes: `shape`, `ndim`, `size` and `len`,
slices, fancy and boolean indexes, `reshape`, `ravel`, `T`, `swapaxes`, `squeeze`, `expand_dims`,
`copy` and `tolist`, and the numpy functions `np.flip`, `np.rot90`, `np.concatenate`, `np.stack`,
`np.where`, `np.tile`, `np.repeat` and `np.broadcast_to` all return colors (joined colors take the
first one's space). Assigning into an index converts the colors into the array's space. `mean` averages
weighted by alpha (hues round the circle) and `unique` lists the distinct colors.

An index that reaches past the leading axes reaches the channels and gives plain numbers:
`colors[..., 0]` reads the first channel and `colors[..., 0] *= 1.2` edits it in place. Channels also go
by name in the array's space (`colors["hue"]` in OKLCH, `colors["r"]` in sRGB), and `colors.channels` is
the whole `(..., 3)` array. Alpha stays apart: one float shared by every color stays a float through
every operation, `colors.alpha[mask] = 0.5` spreads it into an array when needed, and `compact()` folds
a uniform array back into one float.

```python
grid = svg.Color(np.random.default_rng(2).random((40, 60, 3))).to("oklch")
grid[grid["l"] < 0.3] = svg.colors.navy                 # replace the darkest colors
grid["c"] *= 1.3                                        # more chroma everywhere
mirrored = np.flip(grid, axis=1)
average = grid.mean()
```

`image.color` is bound to the image's pixels, so the same statements edit an image in place:
`img.color[..., 2] = 0` removes blue, and `img.color.alpha = 0.5` fades it.

### Arithmetic and compositing

`+`, `-`, `*` and `/` work channel by channel in the left color's space; a color on the right is
converted to that space first. Numbers apply to every channel, an array whose last axis has three
entries applies per channel, and any other array applies per color. Alpha always comes from the left
color. Results may leave the space's range (a brighter-than-white sRGB color, a hue past 360);
`clip()` clamps channels to the space's range and wraps hues, and `to_gamut()` brings colors inside the
sRGB gamut (or another RGB gamut) by reducing OKLCH chroma, as CSS Color 4 does. `in_gamut` tells whether
colors fit sRGB, and `in_gamut_of(gamut)` whether they fit another RGB space or a printer's profile
([Colors the press cannot print](print-and-color.md#colors-the-press-cannot-print)).

```python
warmer = grid + [0, 0, 20]                               # rotate hues by 20 degrees
lighter = (svg.Color(["teal", "tomato"]) * 1.2).clamp()
vivid = svg.Color.from_string("color(display-p3 0 1 0)").to_gamut()
```

`over` draws colors over others (source-over with alpha, and an optional `opacity=`), `composite`
takes any SVG `feComposite` operator (`"over"`, `"in"`, `"out"`, `"atop"`, `"xor"`, `"arithmetic"`
with `k=`), and `blend` any `feBlend` mode (`"normal"`, `"multiply"`, `"screen"`, `"darken"`,
`"lighten"`). They broadcast, so one color paints a whole image:
`svg.colors.red.over(img.color, opacity=0.25)`. Raw arrays are not colors here; wrap them with
`svg.Color(array, space="srgb")` first.

### Colormaps

A `svg.colors.Colormap` places colors along a line of values and blends between them, so it turns numbers into
colors: a temperature scale, a heat map, a brand colormap. `stops=` puts each color at a value in your own units
(evenly from 0 to 1 by default; two equal stops make a hard edge) and `space=` is the color space it blends in,
OKLCH by default so the middle stays vivid. `colormap.at(values)` reads it at a number or a whole array (values
past the ends take the end colors), `colormap.gradient(angle=)` draws it as a linear gradient, and
`rescale(low, high)`, `between(low, high)` and `reverse()` return new colormaps stretched, cut to a part or run
backwards:

```python
heat = svg.colors.Colormap(["#3b4cc0", "#9fe0c8", "#f6e27a", "#d9483b"], stops=[-10, 5, 15, 30])
print(heat.at(15).hex, heat.at([-20, 0, 40]).hex.tolist())
temperatures = np.random.default_rng(4).uniform(-10, 30, (24, 36))
image = svg.Image(heat.at(temperatures))                      # one color per value
bar = svg.rect(0, 0, 240, 14, rx=7, fill=heat.gradient())      # the colormap as a bar
today = svg.rect(0, 20, 240, 14, rx=7, fill=heat.between(4, 22).gradient())  # just today's range
```

The same colormap colors everything that takes one: `svg.batch.colormap(heat, values, vmin=, vmax=)` colors a
[batch](batches.md#colors-and-colormaps) (stretching the colormap to `vmin..vmax`), `svg.gradients.blend(heat)`
is its gradient, `svg.charts.Scatter(..., colormap=heat)` colors dots and `svg.charts.ColorBar(heat)` draws its
key beside a chart or map ([Color bars](charts.md#color-bars)).

The built-in colormaps are in the catalog `svg.colors.colormaps` (`list()` names them, `swatches()` shows them):
perceptual and sequential ones for low to high values (`viridis`, `plasma`, `inferno`, `magma`, `cividis`, `turbo`,
`grays`, and the single-hue `blues`, `greens`, `reds`, `oranges`, `purples`), diverging ones for values either side
of a middle (`red_blue`, `cool_warm`, `brown_teal`, `purple_green`), cyclic ones that end where they start, for
angles and times of day (`phase`, `day_night`), and categorical ones in hard-edged bands, so categories numbered
`0 .. n - 1` take one color each (`categories`, `colorblind`, `pastel`):

```python
change = svg.batch.colormap("red_blue", [-3, 0, 5], vmin=-5, vmax=5)       # red below zero, blue above
kinds = svg.batch.colormap("colorblind", [0, 1, 2, 1])                     # one color per category
```

Register your own under a name with `svg.registry.colormap`, and every place
that takes a colormap takes the name; packages ship them through the `svgwriter.colormap` entry-point group:

```python
svg.registry.colormap(svg.colors.Colormap(["#08306b", "#6baed6", "#f7fbff"]), name="ice")
dots = svg.batch.circles(np.arange(10) * 12, 0, 5, fill=svg.batch.colormap("ice", np.arange(10)))
svg.registry.colormap.unregister("ice")
```

### Your own color spaces and profiles

`svg.registry.color_space` holds every color space by name: the CSS ones and `"cmyk"` are built in, and you
add your own by saying how its three channels convert to and from CIE XYZ with the D65 white. Both
functions take and return numpy arrays with the channels on the last axis, so one call converts a whole
image. The name then works wherever a space is taken: `Color(values, space=)`, `to()`, `mix`, `tint`,
`shade`, `svg.colors.convert_array` and color arrays used as gradient stops.

```python
import numpy as np

YCC = np.array([[0.299, 0.587, 0.114], [-0.169, -0.331, 0.5], [0.5, -0.419, -0.081]])


def ycc_to_xyz(values):
    return svg.colors.convert_array(values @ np.linalg.inv(YCC).T, "srgb", "xyz")


def xyz_to_ycc(values):
    return svg.colors.convert_array(values, "xyz", "srgb") @ YCC.T


svg.registry.color_space("ycc", to_xyz=ycc_to_xyz, from_xyz=xyz_to_ycc, channels=("y", "cb", "cr"),
                  ranges=[(0, 1), (-0.5, 0.5), (-0.5, 0.5)])
skin = svg.Color([0.6, -0.1, 0.12], space="ycc")
print(skin.hex, skin.to_css())                     # to_css() writes oklch(...): CSS cannot name "ycc"
softer = skin.mix("white", 0.3, space="ycc")
```

A space can also come from a 3-channel ICC profile (RGB, Lab, ...): `profile=` takes a path, the bytes,
an `lcms2.Profile` or a registered profile name, and LittleCMS converts it, with the channel names and
ranges the profile gives. Ink profiles such as CMYK are not spaces; register those with
`svg.registry.profile`.

```python
svg.registry.color_space("p3-icc", profile="display-p3")     # or a path such as "camera.icc"
raw = svg.Color([0.8, 0.4, 0.2], space="p3-icc")
```

`hue=` names a channel in degrees, which mixing takes round the wheel, and `css=` the CSS space
`to_css()` writes such a color in (OKLCH unless you choose another). Built-in spaces cannot be
replaced; the `svg.colors.spaces` catalog browses them: `list()` shows them all and `get(name)` gives any space as an
`svg.types.ColorSpaceDefinition` with its `to_xyz`, `from_xyz` and channel names.

`svg.registry.profile` does the same for ICC profiles, browsed as `svg.colors.profiles`. `"srgb"`,
`"display-p3"` and `"coated-cmyk"` are built in; `svg.registry.profile(name, profile)` takes a path, the profile bytes or an `lcms2.Profile`, and a file is read
the first time the name is used (a `.cube` file registers a [look](#color-grading-with-luts)). The name then works for every `profile=` and `icc=`:

```python
from lcms2 import Profile

svg.registry.profile("press", Profile("Coated CMYK"))      # or a path such as "press.icc"
ink = svg.Color("tomato").to(profile="press")
poster = svg.Document(100, 100)
poster.rect(0, 0, 100, 100, fill=ink)
pdf = poster.export("pdf", icc="press", standard="pdf/x-4")   # the press is the output intent
```

`svg.colors.profiles.get(name)` answers with the loaded `lcms2.Profile`, so its `description`, `color_space`,
`metadata` (the free-form name and value pairs of the `meta` tag) and `estimate_gamma()` are at hand, and
`svg.colors.profiles.swatches()` shows a card per profile with its description, space, class and gamma:

```python
press = svg.colors.profiles.get("press")
print(press.description, press.color_space, dict(press.metadata))
print(round(svg.colors.profiles.get("display-p3").estimate_gamma(), 1))     # 2.2
sheet = svg.colors.profiles.swatches()
```

Packages ship spaces and profiles through the `svgwriter.color_space` and `svgwriter.profile` entry
points, as every [registry](../development/registries.md) does.

## Color profiles

SVG 1.1 colors are sRGB, optionally followed by an `icc-color(...)` in an ICC profile declared with
`<color-profile>`. Rendering converts them through the profile; without the profile, the sRGB color
before `icc-color` is drawn:

```python
doc = svg.Document(100, 100)
doc.add(svg.elements.ColorProfile("print", "press.icc", rendering_intent="relative-colorimetric"))
ink = svg.Color.from_string("#2b6cb0 icc-color(print, 0.9, 0.4, 0, 0.1)")
doc.rect(10, 10, 80, 80, fill=ink)
```

`icc-color` works in `fill`, `stroke`, `stop-color`, `flood-color` and `lighting-color`. Browsers paint a
paint value that has `icc-color` text in it black, so a saved document writes the fallback in the paint
and the `icc-color` in `svgwriter:<paint>-ink`. The profile's
`xlink:href` may be a path (relative to the document), a `file:` URL or a `data:` URI. Images use the
`color-profile` property: `auto` (the default) applies the profile embedded in a PNG (`iCCP`) or JPEG
(`APP2`), `sRGB` reads the stored values as sRGB, and a profile name or `url(#id)` assigns one:

```python
doc.add(svg.Image("scan.png", 0, 0, 100, 100, color_profile="print"))
```

`svg.Pixels.decode(data, profile=..., intent=...)` does the same for raw image bytes. To tag the files you export
with a profile (`icc=`), see [Print and color](print-and-color.md#color-profiles).

## Images are numpy arrays

`svg.Image(array)` embeds pixels. They are stored as float32 channels in their own color space, sRGB
`(H, W, 3)` (or `(H, W, 1)` for grayscale) unless another space is given, read with `img.to_array()`, and
`alpha`, which is the scalar `1.0` when the
image is opaque, a float when it is uniform, and otherwise a float32 array that broadcasts against the
pixels, kept in the shape given (a row, column or full grid) with a trailing axis. `img.color` is the
pixels as a `(H, W)` `svg.Color` with their alpha, for color math.

```python
import numpy as np

y, x = np.mgrid[0:64, 0:64] / 63
img = svg.Image(np.dstack([x, y, 1 - x]), 10, 10, 80, 80)        # floats 0..1
img.alpha = np.clip(1.4 - 2 * np.hypot(x - 0.5, y - 0.5), 0, 1)  # (H, W) broadcasts
img.color = img.color.darken(0.2)                                # a (64, 64) Color
print(img.shape, img.color.shape, img.alpha.shape)
data = img.encode("png")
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

uint8 arrays are divided by 255. `Image.open("photo.jpg")` decodes a file; `Image("photo.jpg", ...)`
links to it instead (linked local files are drawn when rendering). Images are written as PNG `data:` URIs.

Any element can become an image: `el.to_image(scale=2)` rasterizes it and places the result where the
element was.

### Color spaces and channels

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

#### Channel names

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
`ch1`, `ch2` and so on. Color arrays hold the same channels, so `img.color["k"]` is the black plate.

`img.color` (the same as `img.pixels.color`) reads the pixels as a `(H, W)` color array with their
alpha, and assigning one in any space writes it back; `np.asarray(img.color)` gives the numbers:

```python
img.color = img.color.to("oklch").mix("white", 0.3, space="oklch")
softer = svg.Image(img.color.lighten(0.1))
```

### Color grading with LUTs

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
shadow = svg.Image(np.zeros((64, 64)), alpha=0.4)
card = photo.pixels | shadow.pixels                         # over, pixel for pixel
glow = photo.pixels.composite(shadow.pixels, "screen")
badge = photo.pixels & svg.circle(32, 32, 32)               # masked by a shape
title = photo.pixels.on_grid(svg.text("hi", x=4, y=20, fill="white")) | photo.pixels   # text over the photo
print(card.shape, svg.Image(badge.rgba()).shape)
scene = svg.Document(80, 80)                                # the shadow offset behind the photo
scene.rect(0, 0, 80, 80, fill="#eee")
scene += [shadow.translate(8, 8), photo.translate(2, 2)]
```

Two pixel grids combine pixel for pixel, so their shapes must broadcast. An element or a whole document
on the other side is first drawn onto the pixels' own grid (one user unit per pixel, origin at the
top-left pixel); `pixels.on_grid(element)` gives that rendering by itself. `svg.Image(pixels.rgba())`
places a result. On
elements the operators keep their other meanings: `img * 2` scales and `img - (dx, dy)` moves.
`svg.ops.composite_rgba` works on raw RGBA arrays that broadcast, so a `(1, 1, 4)` color
composites onto a whole image.
