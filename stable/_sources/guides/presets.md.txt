# Presets: patterns, gradients, markers and effects

Paint a shape with stripes or a sunset, end a line with an arrowhead, or give text a fire or glass look in
one call. svgwriter ships catalogs of ready-made looks: patterns and gradients to paint with, filters, line
markers and effects. Each catalog is a module of functions that build an ordinary element, so the
result is plain SVG you can inspect and edit, and each is open to presets of your own.

| Catalog | Use it as | Builds |
| --- | --- | --- |
| `svg.patterns` | `fill=svg.patterns.hatch()` | `<pattern>` |
| `svg.gradients` | `fill=svg.gradients.sunset()` | `<linearGradient>`, `<radialGradient>` or a `<pattern>` of blends |
| `svg.filters` | `el.filter = svg.filters.glow(4)` | `<filter>` |
| `svg.markers` | `marker_end=svg.markers.arrow()` | `<marker>` |
| `svg.effects` | `shape.effect("neon")`, `text[4:9].effect("fire")` | looks combining paint, a filter and an animation on any element, text staying text; every filter works here too |

Every definition goes into the document's `<defs>` when an element refers to it; you never add it there
yourself. The singular names (`svg.pattern`, `svg.filter`, `svg.marker`) stay the element classes; the
plural catalogs are what you browse and use, and `svg.registry.<kind>` is what you add your own to.

Every catalog browses the same way as `svg.colors` and `svg.themes`: `svg.filters.list()` names the
entries, `svg.filters.get(name)` looks one up from a variable (an unknown name suggests the closest) and
`svg.filters.swatches()` is a sheet of them all, shown in a notebook. `svg.paths` and `svg.path_effects` do
the same; `svg.interactions` has `list()` and `get()`.

## Patterns

```python
import svgwriter as svg

doc = svg.Document(220, 80)
doc.rect(10, 10, 60, 60, fill=svg.patterns.stripes(angle=45, gap=6))
doc.rect(80, 10, 60, 60, fill=svg.patterns.dots(gap=5, color="crimson", background="mistyrose"))
doc.rect(150, 10, 60, 60, fill=svg.patterns.noise(seed=7, density=0.4))
doc
```

```{svg-figure} pattern_catalog
:alt: Every built-in pattern
```

Patterns are in user units, so stripes keep their spacing on any shape. Without `color=` the shapes take
the theme role `pattern` (the palette's primary color) and follow the document theme; `role=` picks
another role and `background=` fills behind. `noise` is seeded: equal seeds give equal tiles.

The catalog holds plain repeats (`stripes`, `dots`, `grid`, `checker`, `hatch`, `crosshatch`, `crosses`,
`triangles`, `zigzag`, `waves`, `scales`), tilings (`bricks`, `honeycomb`, `herringbone`, `argyle`, `plaid`) and
textures (`noise`, `grain`, `paper`, `marble`, `wood`, `clouds`, `turbulence`).

## Gradients

```python
sky = svg.gradients.sunset()
brand = svg.gradients.theme()                    # primary to accent of the current theme
heat = svg.gradients.blend("navy", "crimson", "gold", angle=90)

bars = svg.Document(180, 90)                     # the three as bars, stacked
bars += svg.VStack(*(svg.rect(0, 0, 160, 22, rx=4, fill=gradient) for gradient in (sky, brand, heat)),
                   gap=4, padding=10)
bars
```

```{svg-figure} gradient_catalog
:alt: Every built-in gradient
```

Besides `blend`, `mesh` and `theme`, the catalog has ready looks: `sunset`, `sunrise`, `sky`, `aurora`, `ocean`,
`forest`, `fire`, `neon`, `pastel`, `metallic`, `glass`, `iridescent` and `radial`.

A blend between distant colors in sRGB, the space SVG interpolates in, turns gray in the middle. The
gradient presets sample extra stops in OKLCH, so `blend("red", "blue")` passes through a clear violet.
`angle=` sets the direction (0 left to right, 90 top to bottom). Gradients are in bounding-box units and
stretch to the shape; `mesh` layers a radial blend from each corner. Stop colors are numbers, so theme
defaults come from the current theme when the gradient is built (`with svg.themes.get("default").dark:`).

### Gradients of your own

For colors of your own, build the gradient directly. `svg.LinearGradient.horizontal(*colors)` and
`.vertical(*colors)` space the colors evenly, `from_stops` takes `(offset, color)` or
`(offset, color, opacity)` tuples, and `from_colors(colors, offsets=)` takes a list or a color array.
A linear gradient runs from `(x1, y1)` to `(x2, y2)` and a radial one from its focus `(fx, fy)` out to the
circle `(cx, cy, r)`, all in fractions of the shape's box unless `gradient_units="userSpaceOnUse"`.
`spread_method="reflect"` or `"repeat"` continues the colors past the ends:

```python
fades = {
    "horizontal": svg.LinearGradient.horizontal("navy", "gold"),
    "vertical": svg.LinearGradient.vertical("#0ea5e9", "#f0f9ff"),
    "from_stops": svg.LinearGradient.from_stops([(0, "crimson"), (0.5, "crimson", 0.2), (1, "crimson")]),
    "radial, focus": svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "teal"), fx=0.3, fy=0.3),
    "reflect": svg.LinearGradient(svg.Stop(0, "tomato"), svg.Stop(1, "gold"), x2=0.25, spread_method="reflect"),
}
chips = [svg.rect(0, 0, 70, 50, rx=6, fill=gradient) for gradient in fades.values()]
sheet = svg.Document()
sheet += svg.Grid(*chips, *(svg.text(name, font_size=10) for name in fades), columns=5, gap=(10, 6), padding=6,
                  justify="center")
sheet
```

Gradients are colors in a line of values, so a gradient also works as a colormap (`gradient.at(t)`), and a
`svg.colors.Colormap` draws as one (`colormap.gradient()`; see [Colormaps](colors.md#colormaps)). A pattern of
your own is `svg.Pattern(*shapes, width=, height=, pattern_units="userSpaceOnUse")`
([Patterns](images.md#patterns)), or a registered preset ([Your own pattern](#your-own-pattern)).

## Filters

```python
doc = svg.Document(120, 100)
doc.rect(0, 0, 120, 100, fill="#c7d2fe")
card = doc.rect(10, 10, 60, 40, rx=6, fill="white")
card.filter = svg.filters.drop_shadow(2, 3, blur=3)

with doc.group(fill="teal") as blobs:
    doc.circle(30, 60, 12)
    doc.circle(52, 60, 12)
blobs.filter = svg.filters.goo()                 # the circles melt together
doc
```

```{svg-figure} filter_catalog
:alt: Every built-in filter
```

Every filter, its options and the gallery of each one on the same sample are in
[Ready-made filters](filters.md#ready-made-filters).

```{svg-figure} goo
:alt: Gooey blobs
```

## Markers

```python
doc = svg.Document(220, 90)
doc.path("M10 70 L110 20 L210 70", fill="none", stroke="black", stroke_width=2,
         marker_start=svg.markers.dot(), marker_mid=svg.markers.diamond(), marker_end=svg.markers.arrow())
doc
```

A marker can be given by its preset name (`marker_end="arrow"`; an unknown name suggests the closest), and equal definitions are written once: three lines with `marker_end=svg.markers.arrow()` share one `<marker>`. The same holds for equal gradients, patterns and filters; ones that differ, or that you gave an `id=`, stay separate.

```{svg-figure} marker_catalog
:alt: Every built-in marker
```

The catalog: `arrow`, `open_arrow`, `hollow_arrow`, `swept_arrow` and `harpoon` heads, `dot`, `ring`, `square`,
`diamond`, `hollow_diamond`, `bar` and `cross` ends, and `crow_foot` for the "many" end of a diagram link.

Markers are sized in stroke widths, so a thicker line gets a larger head (`size=` sets how many, 5 by
default for `arrow`), and turn with the line (`orient="auto"`). They take the theme role `arrow.head` unless you pass `color=`. An arrowhead covers
the end of its line, butt or round, so the line never shows beside the narrowing tip; the tip reaches
about one stroke width past the line's end. At the start of a line the arrowheads point backwards,
away from the line. A marker given by name (`marker_end="arrow"`) is drawn in the line's stroke color
as it is when the document is written, so a stroke changed later, or by an effect, is followed.

Any drawn element is a marker too: `marker_end=svg.icon("heart")` (or a shape, a group, text) wraps it in a
`<marker>` centered on the vertex, five stroke widths across and turning with the line. It takes the line's stroke color where it
has no paint of its own: a shape without a `fill`, and an icon without a `color=`, and the same or equal
elements share one `<marker>` per document. `svg.Marker(element, anchor=, size=)` makes one by hand: `anchor`
is the point put on the vertex (`"center"`, a box point such as `"top_left"`, `"start"` or `"end"` along the
line, or a point), `size` the longer side in stroke widths.

```python
doc = svg.Document(220, 60)
doc.path("M10 50 C60 0 120 60 200 14", fill="none", stroke="#be123c", stroke_width=2,
         marker_start=svg.circle(0, 0, 1), marker_end=svg.icon("heart", filled=True))
tip = svg.Marker(svg.polygon([(0, 0), (6, 3), (0, 6)], fill="teal"), anchor="end", size=4, orient="auto")
doc.line(10, 56, 200, 56, stroke="teal", stroke_width=1.5, marker_end=tip)
doc
```

## Effects

```python
doc = svg.Document(700, 90)
doc.rect(0, 0, 700, 90, fill="#0f172a")
line = doc.text("A bitter Wind carried sparks", x=15, y=60, font_size=44, fill="white")
line[9:13].effect("wind")
svg.effects.fire(line[22:28])               # the same, by function
doc.save("sparks.gif")
doc
```

```{svg-figure} effects
:alt: Smoke, metal, wind, fire and snow on one sentence
```

`fire`, `ice`, `smoke`, `metal`, `wind`, `snow` and `neon` each set a gradient or color, a
filter and a small SMIL animation (`animate=False` leaves it still), on any element: a shape, group, image
or text (`svg.circle(0, 0, 20).effect.neon()`, or `.effect("neon")` when the name is data). The glyphs of a text are never turned into outlines: the
text stays selectable and searchable, and keeps its font. Effects size themselves to the element (a text to
its glyph height, anything else to the shorter side of its bounding box), so the same effect looks the same
at any size.

On a whole text the effect styles it directly. On a range the characters move onto a copy of the text
placed just above it (`text[a:b].isolate()`): the copy hides every other character and the original
hides the range, both with `visibility="hidden"` so every character keeps its place. Filters then reach
exactly the range. The text has to be in a document or group first, so the copy has somewhere to go.

### Filters and effects

Filters are building blocks; effects are looks that may combine several things. Any filter works as an
effect of the same name that just sets it (`el.effect.glow(4)` is `el.filter = svg.filters.glow(4)`, and
`el.effect.glitch()` is the animated `glitch` filter), including plugin filters and ones registered later.
Where both exist (`neon`), the effect builds on the filter of that name, adds its paint and flicker, and wins.

`glass`, `embossed_metal`, `sticker`, `retro_print` and `spotlight_sweep` show what combining buys: each sets paint, a
stroke, a filter made of filter presets and an animation together, sized to the element, with colors from the
theme roles (`tint=`, `base=`, `ink=`, `color=` override them). `hologram` (drifting iridescent foil with scan
lines), `crt` (an old screen's fringes, glow, scan lines and flicker on the element's own colors),
`paper_cutout` (fibrous colored paper lifted on a fluttering shadow) and `rainbow` (scrolling bands of color)
are built the same way.

```python
looks = svg.Document(640, 120)
looks.rect(0, 0, 640, 120, fill=svg.gradients.blend("#7c3aed", "#db2777", "#f59e0b", angle=20))
for column, look in enumerate(["glass", "embossed_metal", "sticker", "retro_print", "spotlight_sweep"]):
    looks.rect(16 + column * 125, 20, 108, 80, rx=12, fill="#0ea5e9").effect(look)
looks
```

```{svg-figure} effect_looks
:alt: Glass, embossed metal, sticker, retro print and spotlight sweep
```

| Effect | Combines |
| --- | --- |
| `glass` | a translucent gradient of the surface color, a bright rim, a soft `drop_shadow` and a gliding sheen |
| `embossed_metal` | a `metallic` gradient, `bevel >> grain` and a swinging light |
| `sticker` | a thick border painted under the fill, a `drop_shadow` and a lift now and then |
| `retro_print` | a halftone `dots` pattern on paper, `posterize >> grain` and flickering grain |
| `spotlight_sweep` | a `spot_light` over a dark stage, sweeping across and back |

## Exporting

Every preset renders to PNG and the raster formats through skia, and animated ones to GIF and video.
PDF keeps patterns, gradients, markers and text and draws filtered elements as images. PowerPoint keeps
gradients and the text itself, draws patterns and markers as shapes and filtered elements as pictures, and
drops animations, with a warning naming what changed. The feature-by-format table is in
[What each format keeps](export.md#what-each-format-keeps).

## Presets of your own

Add your own with the kind's registry decorator (`@svg.registry.pattern`, `.gradient`, `.marker`, `.filter`,
`.effect`); it joins the catalog under its function's name, or under `name=`. The function takes keyword
options with defaults, and the catalog calls it: `svg.patterns.pavers()` below runs your `pavers()`. Each catalog
(`svg.patterns`, `svg.gradients`, `svg.markers`, `svg.filters`, `svg.effects`) lists what is there with
`list()`, and `svg.registry.<kind>.unregister(name)` removes an entry again. A taken name raises `ValueError`
unless you pass `replace=True`. The design is in {doc}`Registries <../development/registries>`, and a package
ships presets through the `svgwriter.pattern`, `svgwriter.gradient`, `svgwriter.marker`, `svgwriter.filter`
and `svgwriter.effect` entry-point groups (see [Write an extension](extending/packages.md)).

### Your own pattern

```python
@svg.registry.pattern
def pavers(*, size: float = 12, color: str = "firebrick") -> svg.Pattern:
    mortar = svg.rect(0, 0, size, size / 2, fill=color, stroke="white")
    return svg.Pattern(mortar, width=size, height=size / 2, pattern_units="userSpaceOnUse")


wall = svg.Document(120, 60)
wall.rect(10, 10, 100, 40, fill=svg.patterns.pavers(color="slategray"))
print("pavers" in svg.patterns.list())
svg.registry.pattern.unregister("pavers")
wall
```

### Your own effect

An effect receives the element (for a range, the copy holding the range's characters) and styles it in
place; registering it makes it work on every element and on ranges. An effect that only suits some
elements raises `TypeError` for the others.

```python
@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    element.fill = svg.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = svg.filters.glow(3, color=color)


sheet = svg.Document(240, 70)
title = sheet.text("still warm", x=10, y=50, font_size=44)
title[6:].effect("ember")
print("ember" in svg.effects.list())
svg.registry.effect.unregister("ember")
sheet
```

### Your own gradient

```python
@svg.registry.gradient
def dusk(*, top: str = "#312e81", bottom: str = "#f97316") -> svg.LinearGradient:
    return svg.LinearGradient(svg.Stop(0, top), svg.Stop(1, bottom), x1=0, y1=0, x2=0, y2=1)


sky = svg.Document(60, 60)
sky.rect(5, 5, 50, 50, fill=svg.gradients.dusk())
print("dusk" in svg.gradients.list())
svg.registry.gradient.unregister("dusk")
sky
```

### Your own marker

```python
@svg.registry.marker
def target(*, color: str = "black") -> svg.Marker:
    return svg.Marker(svg.circle(3, 3, 2, fill="white", stroke=color), ref_x=3, ref_y=3,
                      marker_width=6, marker_height=6, marker_units="strokeWidth")


link = svg.Document(120, 40)
link.line(10, 20, 100, 20, stroke="black", marker_end=svg.markers.target(color="crimson"))
print("target" in svg.markers.list())
svg.registry.marker.unregister("target")
link
```

Filters are registered the same way; see [Your own filter](filters.md#your-own-filter).

Interactions (`@svg.registry.interaction`) are functions of an element too: they add hover styles and
event-started animations, and answer as `el.interact.<name>()` (see the [animation guide](animation.md#started-by-a-click-or-hover)).
`svg.registry.marker.get("arrow")` looks a marker up by name. The functions are documented in the [preset reference](../reference/presets.md).
