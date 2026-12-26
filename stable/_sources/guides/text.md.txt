# Text

Write labels, titles and running text, style words inside them, set text along a curve, and measure or
outline it, with every font installed or shipped with the drawing. Text stays real, selectable text in the
SVG; it becomes outlines only when you ask. Text that wraps to a width is `svg.TextBlock`
([Wrapped text](layout.md#wrapped-text)); building a font of your own is [Make a font](fonts.md).

## Text, runs and styles

```python
import svgwriter as svg

doc = svg.Document(300, 80)
title = doc.text("Hello ", x=10, y=50, font_size=32, font_family="Georgia, serif")
title.span("world", fill="crimson", font_weight="bold")
print(title.characters)          # 'Hello world'
doc
```

`x` and `y` are where the text's baseline starts. `doc.text(...)` adds the text to the document and returns
it; `span(text, **style)` appends a `<tspan>` run with its own style.

Fonts come from the computed style: attributes on the text and its `tspan`s, inherited values from
ancestors, and CSS from `<style>` elements all apply, as in a browser. Whitespace follows SVG's
`xml:space` rules, so a newline in the string is dropped, not a line break: for several lines use
`svg.TextBlock` or one text per line in a `svg.VStack` ([Layout](layout.md#wrapped-text)).

## Placing and spacing text

The usual CSS text properties work as keywords on any text, span or group:

```python
lines = [
    svg.text("letter_spacing=4", font_size=16, letter_spacing=4),
    svg.text("word_spacing=12 between words", font_size=16, word_spacing=12),
    svg.text("text_decoration='underline'", font_size=16, text_decoration="underline"),
    svg.text("line-through", font_size=16, text_decoration="line-through"),
]
note = svg.text("H", font_size=16)
note.span("2", baseline_shift="sub", font_size=11)       # raised or lowered: "sub", "super" or a length
note.span("O and x", font_size=16)
note.span("2", baseline_shift="super", font_size=11)
upright = svg.text("縦書き", font_size=18, writing_mode="vertical-rl")   # top to bottom, as in Japanese
sheet = svg.Document()
sheet += svg.HStack(svg.VStack(*lines, note, gap=8, align="start"), upright, gap=30, padding=10)
sheet
```

`text_anchor` (`"start"`, `"middle"`, `"end"`) says which end of the text sits on `x`, and
`dominant_baseline` (`"middle"`, `"hanging"`, `"central"`, ...) which line of it sits on `y`. To put text
beside other elements without working out coordinates, place it by its named points: `baseline_left`,
`baseline_center` and `baseline_right` lie on its baseline, and `right_of(..., align="baseline")` sets two
texts on one line ([Placing and aligning](geometry.md#placing-and-aligning)). Measurement, outlines and PNG
output apply all of these, and `svg.ops.text_width` and `svg.ops.text_outline` take `letter_spacing=` and
`word_spacing=` too, so a measured string matches the spaced text drawn.

## Titles, headings and body text

`doc.title`, `doc.heading` and `doc.body` add text with the theme role of what it is: `title`,
`heading.1` to `heading.6` (sized by the theme's [type scale](themes.md#type-scale)) and `body`. They
take the same keywords as `doc.text`, and changing `doc.theme` restyles them all.

```python
import svgwriter as svg

doc = svg.Document(320, 158, theme="paper", background=True)
doc.title("Quarterly report", x=16, y=38)
doc.heading("Revenue", level=2, x=16, y=74)
doc.body("Up 12% on the last quarter.", x=16, y=98)
doc.heading("Outlook", level=3, x=16, y=126)
doc.body("Steady.", x=16, y=144)
doc
```

The `<title>` element that screen readers announce is `doc.accessible_title("...")`; a longer
`<desc>` is `doc.accessible_description("...")`.

## Characters as handles

`text[i]` is a live {class}`~svgwriter.model.elements.text.Character` and `text[a:b]` a `CharacterRange`. Moving and
rotating them edits SVG's per-character `dx`/`dy`/`rotate` lists, so the result is still real,
selectable text. Indexes count user-perceived characters (grapheme clusters): `"é"` written as `e` plus a combining
accent, a ZWJ emoji family, a flag or a keycap is one character. Runs in complex scripts (Arabic joining, Hebrew,
Indic conjuncts, Thai, ...) are shaped; Latin text keeps glyph-by-glyph layout. In a shaped run the first
character of each cluster carries its glyphs.

```python
wavy = svg.Document(300, 60)
t = wavy.text("wavy text", x=10, y=40, font_size=36)
for i, glyph in enumerate(t):
    glyph.translate(0, (-1) ** i * 3)
t[5:].rotate(-10)
print(len(t), t[0].char, t[0].position)
wavy
```

Setting a presentation attribute on a range wraps it in a `<tspan>`:

```python
note = svg.text("Status: OK", x=0, y=20)
note[8:].fill = "green"
note[0:6].wrap(font_weight="bold")
print(note)
note
```

A list of positions, a mask with one bool per character, or a stepped slice picks several runs at
once as a `CharacterSelection`; setting an attribute styles every run:

```python
word = svg.text("Mississippi", x=0, y=20)
word[[c == "s" for c in word.characters]].fill = "crimson"   # every s
word[[0, -1]].font_weight = "bold"                           # first and last letters
print(word[::2].chars)
word
```

Ranges and selections take the same accessors as elements. `effect`, `animate` and `interact` move the
characters onto a layer of their own, a copy of the text placed just above it that shows only them
(`text[a:b].isolate()`), so a filter, an animation or a hover style reaches exactly those characters while
everything stays live text. The same range reuses its layer, and a text that is not in a document yet keeps
the layer and places it beside itself when it joins one. The layer's anchor is the middle of the characters
it shows, so `spin`, `grow`, `pulse` and the wipes turn, scale or uncover the range about itself rather than
about the whole line. `path_effect` reshapes the characters' outlines
into a new `<path>` and leaves the text as it is.

```python
banner = svg.Document(320, 60)
line = svg.text("into the cold night", x=10, y=40, font_size=28)
line[9:13].effect.ice(animate=False)              # before the text joins the document
banner.add(line)
line[9:13].animate.fade_in(1)                     # the same layer, now animated
line[14:19].interact.hover(fill="crimson")        # only "night" reacts to the pointer
line[[0, 1, 2, 3]].animate.spin(4)                # turns about "into", not the line
scribble = line[0:4].path_effect.roughen(seed=1)  # a new <path>
svg.show(banner, scribble)
```

Scaling or skewing one character has no SVG text form; those calls raise and point to
`text.glyphs()`, which returns one outline `<path>` per character, styled like its run:

```python
outlines = svg.text("BIG", x=0, y=40, font_size=40).glyphs()
outlines[1].scale(1.5)
outlines
```

## Outlines and measurement

```python
word = svg.text("Outline", x=0, y=40, font_size=36)
path = word.to_path()                       # glyph outlines as a <path>
path.update(fill="none", stroke="crimson", stroke_width=1.5)      # drawn as outlines only
print(word.exact_bbox)
print(svg.ops.text_width("Outline", font_family="sans-serif", font_size=36))
svg.show(word, path)
```

`role=` measures in a theme role's font: its family, size, weight and style in the theme in effect, or
in `theme=`. Font arguments given win over the role's, so components size boxes around their labels
with the same font the theme draws them in. Without `role=` or `font_family=`, text is measured in the
theme's `fonts.family`, the family plain text is drawn in.

```python
print(svg.ops.text_width("Revenue", role="chart.title"))
print(svg.ops.text_width("Revenue", role="chart.title", theme="paper", font_weight="normal"))
print(svg.ops.text_width("REVENUE", role="chart.title", letter_spacing="0.1em"))  # tracked capitals
```

Text takes part in boolean operations (`rect - text`) and clipping (`art.clip(text)`) through its
outlines. `text.run_outlines()` gives one outline path per styled run (decoration lines included),
`text.glyphs()` one per character (below), and `text.glyph_boxes()` the box and position of every
character, for drawing behind or under single letters.

Measurement, outlines and every export apply the font's pair kerning, as browsers do, so `AV` and `To`
sit closer than their plain advances and measured widths match what a browser draws. The CSS property
`font-kerning: none` (`font_kerning="none"` on any element) turns it off for the element and what it holds; `text_width`, `text_outline` and
`layout_glyphs` take `font_kerning="none"`.

```python
tight = svg.text("AVATAR", x=0, y=40, font_size=36)
loose = svg.text("AVATAR", x=0, y=80, font_size=36, font_kerning="none")
print(svg.ops.text_width("AVATAR", font_size=36) < svg.ops.text_width("AVATAR", font_size=36, font_kerning="none"))
svg.show(tight, loose)
```

Ligatures join letters such as `fi`, `ffl` and `ff` into one glyph in fonts that have them (Calibri,
for example). They are drawn when `font_variant_ligatures` asks for them: `"normal"` draws the
font's common and contextual ligatures, and a list of the CSS keywords picks each kind
(`["common-ligatures", "discretionary-ligatures"]`). Text without the property is laid out letter
by letter, without ligatures, in measurement and every export (browsers showing the SVG apply
common ligatures by default). PNG and PDF draw the ligature glyphs (a PDF still copies the letters),
Word gets its ligature setting, EPS in the standard PostScript fonts and PowerPoint draw the letters
one by one at the same width; `text_width` and `text_outline` take the keyword too.

```python
plain = svg.text("office affine fluffy", x=0, y=40, font_family="Calibri", font_size=36)
joined = svg.text("office affine fluffy", x=0, y=80, font_family="Calibri", font_size=36,
                  font_variant_ligatures="normal")
svg.show(plain, joined)
```

## Text along a path

`svg.text_path(...)` inside a text sets its characters along a path: each letter sits on the curve, turned to
follow it. `href=` is the path element (it gets an id by itself), `start_offset=` where along the path the
text starts (a length or a percentage of the path's length), and `text_anchor="middle"` with
`start_offset="50%"` centers the text on the path:

```python
doc = svg.Document(300, 120)
arc = doc.path("M20 100 Q150 0 280 100", fill="none", stroke="#cbd5e1")
label = doc.text(svg.text_path("Text that follows a curve", href=arc, start_offset="50%"),
                 font_size=18, text_anchor="middle", fill="#0f766e")
print(label.bbox)                          # measured along the curve
doc
```

The path stays an ordinary element: draw it, or give it `stroke="none"` and only the text shows. Measurement,
outlines (`to_path()`) and PNG and PDF output follow the path. `method=` (`"align"` or `"stretch"`) and
`spacing=` are SVG's own `<textPath>` options.

## Fonts and scripts

`font_family` names are looked up among the registered and installed fonts; it takes one name, a CSS
list (`"Inter, 'Segoe UI', sans-serif"`) or a Python list of names and typefaces
(`["Inter", stickers, "sans-serif"]`). When the chosen font has no glyph for a character, layout falls
back per character, as browsers do: first to the later families of the list, so an emoji or symbol font
listed after a text font draws its own characters, then to a system font that has one, so Hindi,
Bengali, Urdu, Chinese, Japanese and other scripts render with any family; `xml:lang` (for example
`"zh"` or `"ja"`) steers that choice for shared CJK characters.

A family that is neither registered nor installed warns and uses the system's sans-serif instead
(`UserWarning: font 'Brand' not found; using 'Segoe UI'`): register the font files
([Registering fonts by name](#registering-fonts-by-name)) or install them. `svg.fonts.list()` names the
registered families, `svg.fonts.get(name)` gives one as a typeface and `svg.fonts.swatches()` shows them.

### The bundled font

svgwriter ships one font family, DejaVu Sans in regular and bold, cut down to Latin, Greek, punctuation,
arrows, currency, math and geometric symbols, with its kerning and ligatures kept. It is a built-in entry
of `svg.registry.font`, so `font_family="DejaVu Sans"` draws the same glyphs on Windows, macOS, Linux and
in the browser. Use it for output that must not depend on the fonts a machine has installed, such as
tests, image comparisons or files built on several machines. Text without a `font_family` is set in the
theme's `fonts.family` (Helvetica, then Arial, then DejaVu Sans in the `default` theme), and `sans-serif`
still uses the system's sans-serif. The font files are read the first time text uses the family.

```python
label = svg.text("Total: 42 °C", x=0, y=40, font_family="DejaVu Sans", font_size=32)
print(label.bbox.width > 0)
label
```

In the browser no fonts are installed, so DejaVu Sans is the default there: it draws unstyled text,
generic names (`sans-serif`, `serif`, `monospace`) and families that are not registered, and it is the
first fallback for characters a registered family lacks. A family loaded with `await svg.fonts.fetch(url)`
is used wherever its name is given. Characters outside the bundled set (Cyrillic, Arabic, CJK, emoji)
need a font that has them, registered or fetched.

DejaVu Sans is free to use, change and redistribute under the Bitstream Vera license with the DejaVu
and Arev changes; the license text ships in the package next to the font files.

## Emoji

Emoji come from the system's color emoji font (Segoe UI Emoji on Windows, Apple Color Emoji on
macOS, Noto Color Emoji on Linux). Sequences such as skin tones (👍🏽), families joined with ZWJ
(👨‍👩‍👧), keycaps (1️⃣) and flags (🇯🇵) are shaped as one user-perceived character, drawn as the
single glyph the font provides.

Any font that draws in color counts, not only the system emoji font: COLR, sbix, CBDT and SVG color
fonts are all shaped per grapheme cluster. A cluster that asks for emoji presentation (variation
selector 16, a keycap, a ZWJ join or a skin tone) picks the color font even when the text's own family
has the base character, so 1️⃣ stays one color glyph.

### Emoji as shapes

`svg.fonts.emoji()` draws emoji as editable shapes: each color layer becomes a path filled with its
color or gradient, which you can recolor, move or delete like any other path.

```python
import svgwriter as svg

doc = svg.Document(240, 120)
card = doc.rect(0, 0, 240, 120, rx=16, fill="#fef3c7")
fox = doc.add(svg.fonts.emoji("🦊", size=72)).place(card.center, at="center")
fox[0].set("fill", "#94a3b8")                     # recolor one layer
label = doc.text("fox", font_size=14).place(fox.bottom_center + (0, 4), at="top_center")
doc
```

What a layer becomes depends on the font's color table:

| Font table | Shapes |
| --- | --- |
| COLR version 0 | One path per layer in its palette color. |
| COLR version 1 | Paths with solid colors, linear and radial gradients; transforms, reused glyphs and clips applied. Sweep gradients become wedges of color (90 per turn); composite modes are drawn with outline operations (`SRC_IN` cuts the source to the backdrop, blend modes draw the source on top). |
| SVG | The glyph's own SVG elements. |
| sbix, CBDT (bitmaps) | An image: right look, but not vector-editable. |

Layers drawn in the text color take `color=` (or the group's inherited `color`). With `font=None` the
installed emoji font is used when it draws vectors (Segoe UI Emoji does). Otherwise, on macOS, where
Apple Color Emoji is a bitmap font, and on Linux without an emoji font, svgwriter downloads Noto
Color Emoji once (COLRv1, about 5 MB, SIL Open Font License 1.1) into its cache folder;
`svg.fonts.emoji_font()` fetches it ahead of time and returns it as a typeface. Once it is cached,
text also uses it for emoji that no installed font draws in color. Text never downloads by itself.
Drawing layers as shapes needs fontTools (the `fonts` extra).

`text.glyphs()` gives the same layers for every emoji of a text, next to the outline paths of its
other characters.

### Emoji in each format

| Format | Emoji |
| --- | --- |
| SVG, SVGZ, HTML | Kept as text; the viewer's emoji font draws them. |
| PNG, JPEG, WebP, GIF, ICO, video and other rasters | Drawn in color from the emoji font. |
| PDF | Drawn in color as one glyph each; copy and search give the emoji's characters. |
| EPS | Embedded as masked images (PostScript level 3). |
| TikZ | Drawn as their color layers (gradients become TikZ shadings); bitmap emoji as small filled pixel cells. |
| PowerPoint, Excalidraw | Kept as text; the application draws them. |
| DXF, HPGL, G-code | Drawn as their color layers, each layer an outline in its color. |

`to_path()`, `text_outline()`, boolean operations and clipping use each emoji's silhouette, the union
of its layers' outlines (bitmap emoji have none). A text's `bbox` covers its emoji. Without fontTools,
outlines leave emoji out with a warning.

## Typography

`font_family` takes names of installed fonts. For a family you ship with the drawing, or to measure and
embed one, make an `svg.Typeface`: a font family made of faces (regular, bold, italic, condensed, or one
variable font covering a whole range). It works like a CSS `@font-face` family.

```python
import svgwriter as svg

sans = svg.Typeface("sans-serif")      # an installed family; generic names pick an installed one
# inter = svg.Typeface.from_files("Inter-Regular.ttf", "Inter-Bold.ttf", "Inter-Italic.ttf")
# brand = svg.Typeface.from_folder("assets/fonts", "Inter")
# custom = svg.Typeface("Brand", {(400, "normal"): "brand.ttf", (700, "italic"): "brand-heavy.ttf"})

doc = svg.Document(240, 60)
doc.text("Regular", x=10, y=25, font_family=sans, font_size=18)
doc.text("Bold italic", x=10, y=50, font=sans, font_size=18, font_weight="bold", font_style="italic")
doc
```

`from_files` reads each face's family, weight (OS/2 weight class), style and width from inside the
file, never from its name: the typographic family comes first, so "Inter SemiBold" files join "Inter",
and `face.subfamily` keeps the style name ("SemiBold Italic"). Sources may be paths, bytes, binary
streams or `data:` URIs; collections (`.ttc`) add every face. A mapping of `(weight, style)` to files
states the descriptors instead. A variable font covers its `wght`, `wdth`
and `slnt` ranges, listed in `face.axes`. Faces loaded from files are registered at once, so layout,
measurement, outlines and rendering use them without installing anything.

Text picks a face with the CSS font matching rules: the style first (italic, then oblique, then
upright), then the nearest weight, looking heavier for weights above 500, lighter below 400, and up to
500 first in between. A variable face is set to the exact weight asked for.

```python
bold = sans.face(weight=700)
metrics = bold.metrics.at(18)           # ascent, descent, x_height, cap_height at size 18
width = bold.measure("Total", font_size=18)       # shaped advance width
sans.measure("Total", font_size=18, weight=700) == width
```

Measure with the face, then draw with the family: `measure` uses the same shaping and fallback as layout.

### Variable fonts

A variable font has axes: weight (`wght`), width (`wdth`), slant (`slnt`), optical size (`opsz`) and
any the designer added, such as grade (`GRAD`) or casual (`CASL`). `font_weight` and `font_style` already
move the standard axes. `font_variation_settings` sets any axis directly, as the CSS property of that name
does: give a mapping of tags to values, or the CSS text `'"wght" 650, "GRAD" 50'`. A setting wins over
`font_weight` for the same axis. Axes a font does not have are ignored, and values are clamped to each
axis's range.

`font_optical_sizing` is `"auto"` by default, as in browsers: the `opsz` axis follows the font size, so
small text gets the sturdier shapes made for it. `"none"` keeps the font's default optical size, and an
`opsz` value in `font_variation_settings` wins over both.

```python
import svgwriter as svg

family = "'Roboto Flex', Bahnschrift, 'Segoe UI Variable Text', sans-serif"
doc = svg.Document(340, 100)
doc.text("Regular", x=10, y=30, font_family=family, font_size=22)
doc.text("Bold and narrow", x=10, y=60, font_family=family, font_size=22,
         font_variation_settings={"wght": 700, "wdth": 80, "GRAD": 50})
doc.text("Caption at its own optical size", x=10, y=85, font_family=family, font_size=9)
doc.text("Caption with the default optical size", x=170, y=85, font_family=family, font_size=9,
         font_optical_sizing="none")
doc
```

Both properties inherit and cascade like the other font properties: set them on a group, a `tspan`
(`text[0:4].wrap(font_variation_settings={"wght": 800})`), a theme role or a CSS rule. Layout,
measurement, outlines and PNG and PDF output all draw the requested instance (PDF embeds a static copy
of the font at that position). SVG output keeps them as CSS in the `style` attribute, where browsers
read them. PowerPoint and Word name fonts but cannot set axes, so text there keeps its measured width
and position but shows the font's default instance.

A face takes axis values too, for measuring before drawing. `face.axes` lists each axis as
`(minimum, default, maximum)`; asking for an axis the face lacks raises `ValueError`:

```python
sans = svg.Typeface("sans-serif")
face = sans.face()
narrow = face.at(axes={"wdth": face.axes["wdth"][0]}) if "wdth" in face.axes else face
narrow.measure("Total", font_size=18) <= face.measure("Total", font_size=18)
```

`Typeface.face(weight, style, axes={...})` and `Typeface.measure(..., axes={...})` take the same mapping,
and `face.variation` holds the values a face is set to.

Making a static copy of a variable font for PDF takes a while for large fonts, so each copy is kept: in
memory for the session and as a file in svgwriter's user cache folder (`%LOCALAPPDATA%\svgwriter\Cache`
on Windows, `~/Library/Caches/svgwriter` on macOS, `~/.cache/svgwriter` elsewhere), named after the font's
contents and the axis values. A changed font file gets new copies; delete the `font-instances` folder to
clear the cache.

### Embedding fonts

An SVG file names its fonts; viewers without them substitute others. `doc.embed_fonts()` adds a
`<style>` with an `@font-face` rule per face the text actually uses, the font file inside as a data URI,
so browsers draw the file with its own fonts. Each font is cut down to the glyphs its text needs (both
cases of every character, plus the ligatures and alternates the font reaches from them), so a title in a
system font adds kilobytes rather than the megabyte of the whole file. `subset=False` embeds whole files,
for text a script or the reader edits later; `face.subset(text)` gives the cut file itself.
`doc.used_faces()` lists the faces and `typeface.to_css()` gives the rules of a whole family (`text=`
subsets it too); `typeface.to_css(embed=False)` refers to the fonts instead (`local(...)` for installed
faces, the file path for file faces), for SVG kept next to its fonts.

```python no-picture
page = svg.Document(240, 40)
page.text("Embedded", x=10, y=28, font_family=sans, font_size=18)
print([face.family for face in page.used_faces()])   # the faces the text uses
page.embed_fonts()                                    # one @font-face rule per face, just its glyphs
print(page.to_string().count("@font-face"), len(page.to_string()) < 100_000)
```

Embed only fonts whose license allows it. For output that needs no fonts at all, convert text to
outlines with `text.to_path()`.

### Themes and projects

A theme's `fonts.family` and `fonts.monospace` take a `Typeface`, and in a theme file a family name or
a list of font files relative to the file:

```toml
[fonts]
family = ["fonts/Inter-Regular.ttf", "fonts/Inter-Bold.ttf"]
```

Projects register every file in `assets/fonts` when they build, so those families are usable by name.

### Registering fonts by name

`svg.registry.font` is the registry of font families every renderer and exporter consults: measuring,
outlines, PNG and PDF text, and `embed_fonts`. Give it font files, folders of them, their contents,
`{(weight, style): file}` mappings or typefaces; faces group by the family stored in each file unless
`name=` is given, and the call returns the family names. A registered family wins over an installed one
of the same name, and every `Typeface` made from files registers itself here. One family is built in,
DejaVu Sans (see [the bundled font](#the-bundled-font)).

```python
data = svg.Typeface("sans-serif").faces[0].data          # any .ttf/.otf path, folder or bytes
[family] = svg.registry.font(data, name="Brand Sans")
print(svg.ops.text_width("Hello", font_family=family, font_size=32) > 0)
outlined = svg.text("Hello", x=0, y=40, font_family=family, font_size=32).to_path()   # outlines: any viewer shows them
svg.registry.font.unregister("Brand Sans")
outlined
```

A viewer draws text by family name, so a registered font that the viewer's machine lacks shows in its
fallback font. Embed it (above) or convert the text to outlines when the file leaves your machine.

Packages ship fonts through the `svgwriter.font` entry-point group: the object is a path, a list of
paths or a function returning them, registered under the entry point's name when a family is first
looked up.

```toml
[project.entry-points."svgwriter.font"]
"Brand Sans" = "brand_fonts:files"
```

`svg.Typeface` is not `svg.elements.Font`. `svg.elements.Font` is the SVG 1.1 `<font>` element, which defines glyphs as
paths inside the document; browsers no longer draw SVG fonts, so svgwriter keeps the element for reading
and writing such files. A `Typeface` is a real font family (TrueType or OpenType files) that text is set in.
