# Filters

Blur, shadows, glows, lighting and photo looks: use a ready-made filter ([Ready-made filters](#ready-made-filters)),
chain and tune them, or build your own from SVG filter primitives. Effects that combine a filter with paint and
animation are in the [Presets guide](presets.md#effects).

A filter is a value you give an element's `filter`:

```python
import svgwriter as svg

doc = svg.Document(220, 80)
card = doc.rect(15, 15, 80, 50, rx=8, fill="white", filter=svg.filters.drop_shadow(2, 3))
badge = doc.circle(0, 0, 22, fill="gold").right_of(card, gap=30)
badge.filter = svg.filters.glow(4, color="orange")      # or set it afterwards
doc
```

The `<filter>` goes into `<defs>` by itself, and equal filters are written once. `el.filter = None` removes
it. A preset's name works too: `filter="glow"` draws `svg.filters.glow()` with its defaults, as
`marker_end="arrow"` draws the arrow preset, and an unknown name suggests the closest. CSS filter functions
(`filter="blur(2px)"`) and references (`url(#id)`) are written as they are.

Filters are pixels at heart: SVG viewers, PNG and PDF draw them, while PowerPoint, Word, EPS and the other
vector formats draw a filtered element as a picture, and TikZ and the plotter formats drop the filter (see
[What each format keeps](export.md#what-each-format-keeps) and
[Pictures where an effect has no shape](export.md#pictures-where-an-effect-has-no-shape)).

## Ready-made filters

`svg.filters` holds ready-made filters, each callable with no arguments and tuned by a leading amount and
keyword options; patterns, gradients, markers and effects sit beside them in the [Presets guide](presets.md). Every
filter is also an effect of the same name: `el.effect.glow(4)` sets `el.filter = svg.filters.glow(4)` (see
[Filters and effects](presets.md#filters-and-effects)).
The gallery shows each one on the same sample, a small landscape standing in for a photo with a shape and
text on it ([4.6 Presets](https://github.com/wzjoriv/svgwriter/blob/main/tutorial/04_images_and_effects/06_presets/presets.py) builds it):

```{svg-figure} filter_gallery
:alt: Every filter on the same sample
```

| Group | Filters |
|---|---|
| Color, as in CSS `filter` | `grayscale`, `sepia`, `saturate`, `hue_rotate`, `brightness`, `contrast`, `invert`, `opacity` |
| Image looks | `sharpen`, `posterize`, `threshold`, `solarize`, `mosaic`, `halftone`, `scanlines`, `vignette`, `noise`, `grain`, `paper`, `duotone`, `tint` |
| Photo and art looks | `faded`, `warm`, `cool`, `noir`, `chromatic_aberration`, `sketch`, `cartoon`, `frosted`, `neon`, `watercolor`, `vintage`, `night_vision`, `thermal` (any `colors=` list makes a gradient map), `xray` |
| Distortions | `wave`, `ripple`, `displace`, `dilate`, `erode`, `blur` |
| Light | `point_light`, `spot_light`, `bevel`, `relief`, `emboss`, `engrave` (pressed in), `bloom`, `soft_focus` |
| Shadows and edges | `drop_shadow`, `elevation`, `inner_shadow`, `long_shadow`, `glow`, `inner_glow`, `outline`, `goo` |
| Motion | `glitch` (animated, `animate=False` keeps it still) |

The leading arguments are the main amounts (`glow(4)`, `drop_shadow(2, 3)`, `long_shadow(45, 24)`); the
less obvious options (`color`, `opacity`, `blur`, `seed`, `frequency`, `wavelength`, `role`, ...) are
keyword-only, so `svg.filters.glow(4, color="gold")` works and `glow(4, "gold")` raises.

Filter regions are enlarged so blurs and shadows are not clipped, and colors are computed in sRGB.
Shadows and outlines take their `flood-color` from the theme roles `filter.shadow` and `filter.ink` unless
you pass a color, so they restyle with the document theme. `bevel`, `relief`, `point_light` and
`spot_light` are lighting presets; `duotone` maps brightness onto two colors; `grain` and `noise` mix seeded
noise into the shape.

The color filters follow the CSS functions of the same names, computed in sRGB like CSS, and take the same
values: `grayscale`, `sepia` and `invert` a fraction where 1 is the full effect, `saturate`, `brightness`,
`contrast` and `opacity` a factor where 1 changes nothing, `hue_rotate` an angle in degrees (or an
`svg.Angle`, or text such as `"0.5turn"`). Where the CSS default would change nothing, the preset's default
is a visible amount instead (`saturate(2)`, `brightness(1.5)`, `hue_rotate(90)`, ...).

```python
looks = {"none": None, "sepia()": svg.filters.sepia(), "hue_rotate('0.25turn')": svg.filters.hue_rotate("0.25turn"),
         "vintage()": svg.filters.vintage()}
tiles = [svg.rect(0, 0, 60, 40, fill=svg.gradients.sunset(), filter=look) for look in looks.values()]
photo = svg.Document()
photo += svg.Grid(*tiles, *(svg.text(name, font_size=10) for name in looks), columns=4, gap=(16, 6), padding=8,
                  justify="center")
photo
```

They combine with the operators above: `svg.filters.sepia() >> svg.filters.grain()` is an old print and
`svg.filters.noir().strength(0.5)` keeps half the color. A few have limits worth knowing:

- `mosaic` samples one point per cell (SVG has no averaging primitive), so details between samples can
  drop out; cells start at the element's top left corner, as do the dots of `halftone` and the lines of
  `scanlines`.
- `point_light`, `spot_light`, `vignette` and `vintage` place their light and shading in fractions of the element's
  box, so they fit any element; the noise-based filters (`noise`, `grain`, `paper`, `night_vision`, `wave`,
  `ripple`, `displace`, `frosted`, `watercolor`) take a `seed=` for a different but repeatable pattern.
- `sharpen`, `sketch` and `cartoon` use a pixel kernel, which browsers run on screen pixels, so their strength shifts a
  little with zoom.

## Build a filter from primitives

A filter is a small graph of `fe*` primitives, the SVG 1.1 set under `svg.elements`: `FeGaussianBlur`,
`FeOffset`, `FeFlood`, `FeMerge`, `FeBlend`, `FeComposite`, `FeColorMatrix`, `FeComponentTransfer` (with
`FeFuncR`, `FeFuncG`, `FeFuncB`, `FeFuncA`), `FeConvolveMatrix`, `FeMorphology`, `FeTurbulence`,
`FeDisplacementMap`, `FeImage`, `FeTile`, and the lighting primitives `FeDiffuseLighting` and
`FeSpecularLighting` with `FeDistantLight`, `FePointLight` or `FeSpotLight`. Each primitive reads an input
(`in_=`, and `in2=` for the two-input ones) and produces a result. Pass the primitive itself as an input and svgwriter names
the results for you; keywords such as `"SourceAlpha"` and `"SourceGraphic"` work too.

Keyword choices (`in_=`, `type=`, `mode=`, `operator=`, `edge_mode=`, channel selectors, ...) take the Python
spelling or the SVG one, and the file gets the SVG keyword: `in_="source_alpha"` writes `in="SourceAlpha"`,
`type="fractal_noise"` writes `type="fractalNoise"`. An unknown keyword raises a `ValueError` listing the choices.

```python
blur = svg.elements.FeGaussianBlur(3, in_="SourceAlpha")
shadow = svg.elements.FeOffset(2, 2, in_=blur)
drop = svg.Filter(svg.elements.FeMerge(shadow, "SourceGraphic"))   # blur and offset come along
print([p.tag for p in drop.primitives])

doc = svg.Document(80, 60)
doc.rect(10, 10, 50, 30, fill="gold", filter=drop)       # the filter lands in <defs>
doc
```

`Filter(...)` collects every primitive its primitives read, in dependency order, so you only name the
last step.

The filter draws inside its region, by default the element's box grown by 10% on each side, so a blur or
shadow that reaches further is cut off at the edge. Grow it with `x=`, `y=`, `width=` and `height=`
(fractions or percentages of the element's box, such as `x="-20%", width="140%"`), or
`filter_units="userSpaceOnUse"` for user units. The ready-made filters size their regions themselves. `a >> b` wires `b` to read `a` and returns `b`, which reads left to right:

```python
step = svg.elements.FeGaussianBlur(2, in_="SourceAlpha") >> svg.elements.FeOffset(3, 3)
glow = svg.Filter(svg.elements.FeMerge(step, "SourceGraphic"))

lit = svg.Document(80, 60)
lit.rect(0, 0, 80, 60, fill="#334155")
lit.rect(10, 10, 50, 30, fill="gold", filter=glow)
lit
```

SVG 1.1 gives an element a single `filter`, so effects stack by chaining whole filters: `f1 >> f2` is
one filter that applies `f1`, then `f2` to its result.

```python
soft = svg.Filter(svg.elements.FeGaussianBlur(1))
stacked = soft >> drop
print(len(stacked.primitives))

blurred = svg.Document(80, 60)
blurred.rect(10, 10, 50, 30, fill="gold", filter=stacked)       # blur first, then the shadow
svg.show(soft, blurred)
```

## Combining filters

Filters combine with operators, and every operator returns a new filter, leaving its operands as they
were. Primitives work as operands too, standing for the filter of their graph, and an empty `svg.Filter()`
stands for the element itself.

| Operator | Meaning | SVG |
|---|---|---|
| `f >> g` | chain: `g` runs on `f`'s result | `g`'s `SourceGraphic` reads `f`'s output |
| `f + g` | layer: both run on the element, `g`'s result over `f`'s | one `feMerge` |
| `f \| g` | blend: both run on the element, `g` blended onto `f` with `screen` | one `feBlend` |
| `f.blend(g, mode=)` | blend with any mode (`"multiply"`, `"overlay"`, `"soft-light"`, ...) | one `feBlend` |
| `f += g`, `f \|= g` | the same, in place | |
| `f.strength(amount)` | mix the result with the element, 0..1 | arithmetic `feComposite` |
| `svg.Filter.from_image(source)` | a picture or element as a filter | one `feImage` |

`+` stacks: each operand runs on the element and the later result goes on top. A blurred copy moved
to the right goes under the crisp element with `ghost + element` and over it with `element + ghost`.
`+` is associative, so `a + b + c` is one flat stack, and its region covers the regions the operands set.

```python
element = svg.Filter()                       # an empty filter stands for the element itself
ghost = svg.Filter(svg.elements.FeGaussianBlur(3), svg.elements.FeOffset(14, 0), x="-20%", y="-20%", width="200%", height="140%")
layered = svg.Document(240, 60)
layered.rect(0, 0, 240, 60, fill="#1e293b")
layered.circle(30, 30, 16, fill="gold", filter=ghost + element)
layered.circle(110, 30, 16, fill="gold", filter=element + ghost)
layered.circle(190, 30, 16, fill="gold", filter=svg.filters.drop_shadow(4, 4, blur=2) + ghost + element)
svg.show(element, ghost, layered)
```

`|` blends instead of stacking. Its mode is `screen`, which only lightens and gives the same picture
in either order, so a glow or a light texture brightens what it falls on; plain stacking is already
`+`. `.blend(g, mode=)` takes any `feBlend` mode, with `-` or `_` in the name. The stripes are a
picture turned into a filter (see [Images as sources](#images-as-sources)).

```python
import numpy as np

stripes = np.zeros((8, 8, 3))
stripes[::2] = (1.0, 0.6, 0.1)
lines = svg.Filter.from_image(stripes, x=0, y=0, width=1, height=1, preserve_aspect_ratio="none")
blended = svg.Document(240, 60)
blended.rect(0, 0, 240, 60, fill="#f1f5f9")
blended.rect(10, 10, 60, 40, fill="#2563eb", filter=element | lines)
blended.rect(90, 10, 60, 40, fill="#2563eb", filter=element.blend(lines, mode="multiply"))
blended.rect(170, 10, 60, 40, fill="#2563eb", filter=element.blend(lines, mode="color_dodge"))
svg.show(lines, blended)
```

`f.strength(amount)` dials an effect down: a new filter mixing its result with the unfiltered
element, from 0 (no effect) to 1 (the full effect).

```python
dialed = svg.Document(240, 60)
dialed.rect(0, 0, 240, 60, fill="#1e293b")
for x, amount in [(40, 0.25), (120, 0.5), (200, 1.0)]:
    dialed.circle(x, 30, 16, fill="gold", filter=svg.filters.blur(5).strength(amount))
dialed
```

Operators build filters; elements take them with `el.filter = f` (in place) or `el.filtered(f)`
(a new element, the original untouched). Adding a filter to an element (`rect + f`) raises a
`TypeError` that says so, and other operators (`-`, `&`, `*`, `@`, ...) raise one naming `>>`, `+`
and `|`.

```python
card = svg.rect(10, 10, 60, 40, fill="gold")
softened = card.filtered(svg.filters.blur(2))   # card itself stays sharp
print(card.get("filter"), softened.get("filter").element.tag)
svg.show(card, softened)
```

## Images as sources

`svg.Filter.from_image(source)` is a filter whose output is a picture: an `svg.Image`, a pixel array, a
local file (embedded) or URL (linked), or any element. Layer, blend or chain it like any other filter.
The picture fills the filter region; `x=0, y=0, width=1, height=1` lays it exactly over the element.

```python
ramp = np.zeros((16, 16, 3))
ramp[..., 0] = np.linspace(0, 1, 16)
ramp[..., 2] = np.linspace(1, 0, 16)[:, None]
backdrop = svg.Filter.from_image(ramp, x=0, y=0, width=1, height=1, preserve_aspect_ratio="none")
dot = svg.Filter.from_image(svg.circle(200, 30, 12, fill="white"))

pictured = svg.Document(240, 60)
pictured.rect(10, 10, 60, 40, fill="gold", filter=backdrop)                                  # the picture
pictured.circle(120, 30, 18, fill="gold", filter=backdrop + element)                         # element on top
pictured.rect(170, 10, 60, 40, fill="gold", filter=(backdrop + dot) >> svg.filters.blur(1))  # then blurred
svg.show(dot, pictured)
```

Embedded pictures render in every viewer and in PNG/PDF export. An element source is referenced from
`<defs>`: PNG/PDF export and Chromium draw it, Firefox does not.

## Your own filter

Register a function that returns an `svg.Filter` with `@svg.registry.filter`. It joins `svg.filters` and
`el.effect` under its name, and its options are the keyword arguments you give it.

```python
@svg.registry.filter
def haze(amount: float = 2) -> svg.Filter:
    return svg.Filter(svg.elements.FeGaussianBlur(amount))


scene = svg.Document(120, 60)
scene.circle(40, 30, 20, fill="#0ea5e9", filter=svg.filters.haze(1))
scene.circle(90, 30, 20, fill="#0ea5e9").effect.haze(3)
print("haze" in svg.filters.list())
svg.registry.filter.unregister("haze")
scene
```

A taken name raises `ValueError` unless you pass `replace=True`. Packages ship filters through the
`svgwriter.filter` entry-point group (see [Write an extension](extending/packages.md)); [Registries](../development/registries.md) explains how every registry works.
