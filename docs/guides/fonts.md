# Make a font

Turn your drawings into a font file: a handwritten alphabet, an icon font for a web page, a set of color
badges. `svg.FontBuilder` makes letters from paths, strokes or text outlines, icons on private-use code
points, color glyphs from colored drawings and kerning pairs, and writes OpenType (`.otf`), TrueType (`.ttf`)
and web formats (`.woff`, `.woff2`). The font is usable in svgwriter at once, so text, measurement, PNG and
PDF output draw with it. Setting text in fonts you already have is in [Text](text.md#typography).
Compiling needs the `fonts` extra; without it, compiling raises an `ImportError` naming the install command:

::::{tab-set}
:sync-group: installer
:::{tab-item} pip
:sync: pip

```console
$ pip install "pysvgwriter[fonts]"
```
:::
:::{tab-item} uv
:sync: uv

```console
$ uv add "pysvgwriter[fonts]"
```
:::
::::

## Letters

```python
import svgwriter as svg

fb = svg.FontBuilder(family="My Hand", style="Regular", weight=400, scale=10)
pen = {"fill": "none", "stroke": "black", "stroke_width": 7, "stroke_linecap": "round"}
fb.glyph("l", svg.path("M5 -70 C3 -40 3 -15 10 0", **pen), left=60, right=60)
fb.glyph("o", svg.circle(17, -20, 17, **pen), left=60, right=60)
fb.glyph(" ", advance=300)
fb.kern("l", "o", -30)
fb.save("MyHand.otf")
fb.cheatsheet()                                       # every glyph on a sheet, to check the drawing
```

The coordinate convention follows svgwriter, not the font file:

- Drawings keep y pointing down. The drawing's `y=0` is the baseline, so letters sit at negative y and
  descenders reach positive y. `baseline=` moves it, for a drawing made elsewhere.
- One drawing unit is `scale` font units (builder-wide, or per glyph with `scale=`). A font has
  `units_per_em` units per em (1000 by default), with `ascent` above the baseline and `descent` below it.
- The outline is shifted so its left edge sits `left` units after the glyph origin. The advance width
  defaults to the outline's width plus `left` and `right`; `advance=` sets it outright, and an empty glyph
  such as a space needs it.
- Fills and strokes both become outline (a stroke turns into the area it paints, with its caps and
  joins), groups merge their children, and overlaps are removed, so hand-drawn strokes may cross freely.
  Text works too: `svg.text("Ж", font_size=1000)` brings a glyph from another font.

`cap_height=`, `x_height=` and `line_gap=` fill the font's metrics, and `version=` the version string
font managers show. `family`, `style` and `weight` are what font matching reads, so a bold font built with
`weight=700` and the same family joins the regular one as its bold face. `fb.kern(left, right, value)` takes
characters or icon names; negative values pull the pair together. `fb.advance(char)` reads a glyph's advance
width back in font units.

Mistakes raise at once, saying what to do:

| Call | Error |
| --- | --- |
| `fb.glyph(" ")` without `advance=` | `ValueError`: the glyph has no outline; give it an advance |
| `fb.glyph("ab", ...)` | `ValueError`: `glyph()` takes one character |
| `fb.kern("a", "z", -10)` before both glyphs exist | `KeyError`: add the glyph with `glyph()` or `icon()` first |
| `fb.save("font.svgfont")` | `ValueError`: unknown font format; expected otf, ttf, woff or woff2 |

## Using the font at once

```python
hand = fb.typeface()                                  # svg.Typeface.from_files(fb.to_bytes(".otf"))
doc = svg.Document(400, 100)
doc.text("hello", x=20, y=70, font_family=hand, font_size=64)
doc.embed_fonts()                                     # the SVG carries the font
doc
```

`fb.to_bytes(".ttf")` returns the file's content without writing it. Characters the font has no glyph for
fall back to other fonts, as in any text, which is why "hello" shows above with only `l` and `o` drawn.

To reach the font by name everywhere, register the file (or its bytes) as a font preset; a plugin can
ship it through the `svgwriter.font` entry-point group (see [Typography](text.md#registering-fonts-by-name)):

```python
[family] = svg.registry.font(fb.to_bytes(".ttf"), name="My Hand", replace=True)
svg.text("lo", x=0, y=70, font_family=family, font_size=64).to_path()
```

## Formats

The suffix picks the format:

| Suffix | Outlines | Notes |
|---|---|---|
| `.otf` | cubic (CFF) | drawn curves are kept exactly |
| `.ttf` | quadratic (TrueType) | cubic curves are converted within one font unit |
| `.woff` | cubic (CFF) | zlib-compressed web font |
| `.woff2` | cubic (CFF) | Brotli-compressed web font; needs `brotli` (part of the extra) |

## Icon fonts

```python
icons = svg.FontBuilder(family="Icons")
icons.icon("rocket", svg.path("M12 2 C16 5 17 10 16 16 H8 C7 10 8 5 12 2 Z"))
icons.icon("star", svg.paths.star(12, 12, 10))
icons.save("Icons.woff")                             # .woff2 with brotli installed
icons.save_css("icons.css", font="Icons.woff")
sheet = icons.cheatsheet()
sheet.save("icons.svg")
sheet
```

Each icon gets the next private-use code point from U+E000 in the order it is added, and adding a name
again keeps its code point, so pages that use the font stay valid. The drawing may use any coordinates: it
is scaled to fit the em (ascent plus descent, or `size=`) and centered in a square advance. `icon()` returns
the character, and `icons.icons` maps every name to its character. `char=` puts an icon on a character of
your own instead, such as an emoji, so text that types it shows the drawing:
`icons.icon("tiger", tiger_face, char="\U0001f42f")`. A character is drawn by one glyph, so a second icon or
glyph for it raises a `ValueError`.

`save_css` writes an `@font-face` rule and one class per icon:

```css
.icon-rocket::before { content: "\e000"; }
```

so `<i class="icon-rocket"></i>` shows the rocket; `prefix=` changes `icon`. `to_css()` returns the same text.
`cheatsheet(columns=)` returns a document with every glyph drawn with its name and code point, color glyphs
in their colors.

`tutorial/05_text/04_making_fonts/fonts.py` in the repository builds a small handwritten alphabet and a four-icon font with its
stylesheet and cheatsheet.

## Color glyphs

A drawing that uses a gradient or more than one color becomes a color glyph: each filled or stroked shape is
a layer with its own paint, written as `COLR` and `CPAL` tables. Solid colors give a version 0 table, which
every color-font renderer reads; linear and radial gradients need version 1.

```python
badge = svg.FontBuilder(family="Badges")
sun = svg.RadialGradient(svg.Stop(0, "#fde68a"), svg.Stop(1, "#f97316"))
disc = svg.circle(0, 0, 10, fill=sun)
badge.icon("sun", svg.group(disc, svg.circle(0, 0, 4, fill="#fff7ed")))
badge.glyph("A", svg.text("A", font_size=900, fill="navy"), color=True)   # one color, kept on purpose
badges = badge.typeface()
layers = svg.fonts.emoji(badge.icons["sun"], size=96, font=badges)       # the layers back as shapes
svg.show(layers, badge.cheatsheet())
```

`color=None` (the default) decides from the drawing; `color=True` keeps even a one-color drawing in its
color, and `color=False` makes a plain glyph that takes the text's color. Each color glyph also keeps the
union of its layers as its plain outline, for programs that read no color tables. Opacity is kept per
layer; gradient spread methods are kept, `gradientTransform` and object-bounding-box units are baked in.

## Limits

Glyphs have no hinting or variable axes; color glyphs use one palette and no sweep gradients or blend
modes; kerning is pair kerning (no classes or contextual features).
