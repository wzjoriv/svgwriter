# Print at real size and in press colors

How a drawing keeps its real size on paper, and how its colors are written for a screen or a press.
Saving and the formats themselves are in [Export and import](export.md); ink colors inside a drawing are in
[Ink and profile colors](colors.md#ink-and-profile-colors), and the ink channels of CMYK and press images by
name in [Channel names](images.md#channel-names).

## Physical size

A user unit is a CSS pixel, 96 to the inch, so a point is 4/3 of a unit and a millimeter is
96/25.4. Formats with a physical page keep the document's true size: a
`svg.Document(210 * svg.mm, 297 * svg.mm)` exports as a 595.28 × 841.89 pt A4 PDF page and EPS
bounding box, and as a 7560000 × 10692000 EMU PowerPoint slide, and an 8.5 × 11 inch document as a
612 × 792 pt Letter page. TikZ pictures are drawn at 0.75 bp per unit, Word drawings at 9525 EMU
per unit, and DXF, HPGL and G-code at 25.4/96 mm per unit. A raster has no physical size: `dpi=`
sets how many pixels an inch of the document becomes (96 is `scale=1`), and `pixels=` asks for an
exact pixel size instead.

```python
import svgwriter as svg

a4 = svg.Document(210 * svg.mm, 297 * svg.mm)   # user units are millimeters through the viewBox
band = a4.rect(20, 30, 170, 30, fill="tomato")
a4.text("A4", font_size=20, fill="white").align(band, "center_left", offset=(10, 0))
a4.save("a4.pdf")                               # prints at 100% on A4
a4
```

Readers work the other way: a PDF or EPS point reads as 4/3 of a unit and a TikZ `1cm` as
96/2.54, so a file made elsewhere opens at its real size and an exported file reads back at the
same size with every shape in the same place, measured in user units (a millimeter document comes
back as 793.7 × 1122.5 units with no `viewBox` scaling).

A drawing made in plain numbers is in CSS pixels, so a 144-unit-wide figure prints 1.5 inches wide.
When the numbers are meant as points (one unit, one point, as in many plotting tools), pass
`units_per_inch=72` to `pdf`, `eps`, `tikz` or, together with `dpi=`, to a raster format; sizes in `mm`, `cm`, `in`, `pt` or `pc` stay as they are:

```python
chart = svg.Document(144, 72)                     # meant as 2 x 1 inches
chart.rect(0, 0, 144, 72, fill="aliceblue", stroke="black")
chart.text("2 × 1 in", font_size=18, text_anchor="middle").align(chart)
chart.save("chart.pdf", units_per_inch=72)          # 144 x 72 pt
chart.save("chart.pdf")                          # 108 x 54 pt: CSS pixels
chart
```

## Color profiles

This section is about the files you write; for ink and ICC colors inside a drawing, see
[Ink and profile colors](colors.md#ink-and-profile-colors). Exports draw in sRGB, except that ink
and profile colors keep their values where the format can hold them (see
[Ink colors in exports](#ink-colors-in-exports)). `icc=`
attaches an ICC profile, converting the pixels when it is not sRGB (LittleCMS does it in one pass and
profiles are parsed once):

```python
swatch = svg.Document(80, 40)
swatch.rect(0, 0, 80, 40, fill="#00c853")        # a saturated green: it shifts most between profiles
swatch.save("swatch.png", icc="srgb")               # tagged sRGB, pixels unchanged
swatch.save("swatch.png", icc="display-p3")         # pixels converted to Display P3, profile in iCCP
swatch.save("swatch.jpg", icc="display-p3")         # profile in APP2 segments
swatch
```

Wide-gamut colors (`oklch(...)`, `color(display-p3 ...)`) keep their own space through theme
palettes, theme expressions, mixing and gradient stops, so they are never clipped before they are
combined. The pixels, though, are drawn by skia's SVG renderer, which paints in sRGB: a color outside
sRGB is clipped to it when drawn, and `icc="display-p3"` then converts those sRGB pixels. The PNG is a
correctly tagged Display P3 image of the sRGB rendering, not one that reaches the extra P3 gamut.

| Format | `icc=` |
|---|---|
| PNG, APNG, JPEG | `"srgb"`, `"display-p3"` or RGB profile bytes; the pixels are converted and the profile embedded |
| TIFF | the same, or CMYK profile bytes: the file is CMYK, flattened on white since ink has no alpha |
| PDF | `"srgb"` keeps sRGB and adds an sRGB output intent (as PDF/A expects); a CMYK profile makes a CMYK print file (see [Printing](#printing)) |

`icc=` takes a profile name, the profile's bytes or an `lcms2.Profile`. Three names are built in: `"srgb"`,
`"display-p3"` and `"coated-cmyk"`, a standard coated press (ISO 12647-2). `svg.registry.profile(name,
"press.icc")` registers a profile file under a name of your own, read the first time it is used, and
`svg.colors.profiles.list()` lists the names (see
[Your own color spaces and profiles](colors.md#your-own-color-spaces-and-profiles)). Other raster formats have
no place for a profile, and `icc=` there raises a `ValueError` naming the formats that take one (`bmp cannot
embed an ICC profile; use one of png, jpeg or tiff`); vector formats other than PDF have no `icc=` option.

## Printing

A print shop asks for CMYK: the four inks of the press, not the red, green and blue of a screen. Ask
the shop for its ICC profile (or use the standard one it names, such as FOGRA39 for coated paper in
Europe or GRACoL in North America), register it by name and pass the name as `icc=`. The built-in
`"coated-cmyk"` stands in for it here; its first use takes a few seconds to build:

```python
press = "coated-cmyk"            # or svg.registry.profile("press", "press.icc"), then press = "press"

card = svg.Document(size="business-card")
card.rect(0, 0, 3.5, 2, fill="#0b3d91")
card.rect(0.2, 0.2, 3.1, 1.6, fill=svg.LinearGradient(svg.Stop(0, "gold"), svg.Stop(1, "tomato")))
card.text("Ada Lovelace", x=0.3, y=1.1, font_size=0.3, fill="white")
card.save("card.pdf", icc=press)                      # CMYK PDF, ready for the press
card.save("card.tif", icc=press, dpi=300)             # CMYK TIFF at print resolution
preview = card.proof(press, gamut_warning=True)       # what the paper will show, unprintable colors in magenta
preview.save("card-proof.png")
svg.show(card, preview)
```

The PDF is written in the press's ink: every fill, stroke and gradient becomes CMYK values, images are
converted to CMYK pixels, and the profile is attached as the PDF/X output intent, so the shop's RIP
prints the values as they are. Text stays text, links stay links and the page keeps its exact size.
Pure black (black text, black rules) is written as black ink only, `0 0 0 100`, so small type prints
from a single plate instead of a muddy four-ink mix; any other color is separated by the profile.

`intent=` chooses how colors the press cannot reach (vivid greens, saturated blues, the brightest
screen colors) are brought into its range; the same option works for the PDF, the TIFF and the proof:

| `intent=` | Use it for |
|---|---|
| `"relative-colorimetric"` (default) | Most work: colors the press can print stay exact, the rest move to the nearest printable color. Black point compensation maps the darkest black to the press's darkest ink. |
| `"perceptual"` | Photos and smooth gradients full of vivid color: the whole range is compressed, so differences between colors survive. |
| `"saturation"` | Charts and diagrams, where vivid separate colors matter more than exact ones. |
| `"absolute-colorimetric"` | Proofs that imitate another paper, including its tint. |

`doc.proof(icc)` shows the result on screen before anything is printed: it renders the page on white
paper, converts it to the press's ink and back, and returns a document of the same size holding that
preview. `gamut_warning=True` paints every color the press cannot reproduce in flat magenta (or
pass a color), so you can adjust them while they are still yours to choose; `dpi=` renders it at
print resolution (or `scale=` multiplies the screen size), and `intent=` is the one the print will use.

Photos keep their print data. An image opened with `svg.Image.open` from a CMYK JPEG and left
unedited goes into the PDF as the original file: its ink values reach the press unchanged, with its
own profile attached when it came from another press. An unedited JPEG with its own RGB profile
(Adobe RGB, Display P3) is converted from that profile directly, so none of its colors are
squeezed through sRGB on the way. Editing the pixels turns the image into ordinary pixels again.

### Colors the press cannot print

`doc.proof(gamut_warning=True)` shows where a page leaves the press's gamut; two checks find the colors
themselves, before anything is rendered. `color.in_gamut_of(icc)` answers for one color or a whole palette,
and `doc.out_of_gamut(icc)` lists every paint of a document the press cannot reach, as `(element, property,
color)`, including gradient stops and paints in `style`:

```python no-picture
brand = svg.Color(["#0b3d91", "gold", "#00c853", "tomato"])
print(brand.in_gamut_of("coated-cmyk").tolist())          # [False, True, False, True]
for element, name, color in card.out_of_gamut(press):
    print(element.tag, name, color.hex, "->", color.to_gamut("srgb").to(profile=press).hex)   # rect fill #0b3d91 -> #2e4391
```

The test is the one the proof paints in magenta: each color goes to the press's ink and back, and it fits
when it comes back within a just-visible difference (CIEDE2000 2) in chroma and hue. Lightness is left out,
since black point compensation maps every black to the press's darkest ink, and pure black fits a CMYK
press, which prints it as black ink only. `in_gamut_of` takes an RGB space name too (`"display-p3"`,
`"rec2020"`), checked exactly as `in_gamut` checks sRGB. Pixels of images are not checked; proof the page
for those.

### PDF/X

Most print shops ask for PDF/X-4, the print standard that keeps transparency live. Add
`standard="pdf/x-4"` to a CMYK export and the file carries everything a preflight check looks for:
the press profile as its output intent, the standard's version keys and matching XMP metadata, a
title (and `author=` when given), a trim and bleed box on every page and a file identifier.

```python
card.save("card.pdf", icc=press, standard="pdf/x-4", title="Business card")
```

The page is the finished size: the trim and bleed boxes are both the document's page, with no bleed
beyond it, so a design printed to the edge of the paper needs its bleed agreed with the shop. PDF/X requires a title, so a file saved without one is titled
`"Untitled"`. The dates come from `SOURCE_DATE_EPOCH` when it is set (else 1 January 1980), so two
builds of the same drawing are byte for byte the same. `standard=` without a CMYK `icc=` raises a
`ValueError`, since the standard is defined by the press it is printed on.

### Ink colors in exports

Colors you choose as ink (`space="cmyk"` or `profile=`) reach the press unchanged. Pure ink stays on its
plates: `svg.Color([0, 0, 0, 1], space="cmyk")` is black ink only, at every tint.

```python
plates = svg.Document(60, 30)
plates.rect(0, 0, 30, 30, fill=svg.Color([0, 0.6, 0.9, 0], space="cmyk"))
plates.rect(30, 0, 30, 30, fill=svg.Color([0, 0, 0, 0.4], space="cmyk"))   # a 40% black tint
plates.save("plates.pdf", icc=press)                   # written as 0 0.6 0.9 0 k and 0 0 0 0.4 k
plates.save("plates-screen.pdf")                       # DeviceCMYK on screen too
plates
```

| Output | Ink and profile colors |
|---|---|
| PDF with a CMYK `icc=` | `"cmyk"` colors and colors in that press profile are written as ink directly; other profiles are converted to the press keeping black on its plate; spot inks get a `DeviceN` (or `Separation`) space with their profile as the alternate; CMYK images keep their ink |
| PDF without `icc=` | `"cmyk"` as `DeviceCMYK`, profile colors in an `ICCBased` space holding their profile, spot inks as `DeviceN`; CMYK images keep their ink the same way (`DeviceCMYK`, or `ICCBased` in their profile) |
| TIFF with a CMYK `icc=` | wherever an ink color alone covers a pixel, the pixel holds that ink; a CMYK image placed one image pixel to one page pixel keeps its exact ink wherever nothing covers or fades it; edges, blends and scaled or rotated images are separated |
| EPS | `setcmykcolor` for ink colors, including gradients whose stops are all ink |
| TikZ | `\definecolor{...}{cmyk}{...}` for ink colors |
| SVG | the sRGB fallback in the paint, and `device-cmyk(...)` or `icc-color(...)` in `svgwriter:<paint>-ink`; `plain=True` keeps the fallback |
| PNG, JPEG, WebP, GIF, PPTX, DOCX, DXF, HPGL, G-code, HTML | the sRGB preview: these formats have no ink |

Gradients blend ink when all their stops are in one ink space; a gradient that mixes ink with other
colors, and anything under a filter or mask (which is composited as pixels), uses the sRGB preview.

Gradients with `spreadMethod="reflect"` or `"repeat"` are separated like any other: each period
becomes ordinary stops over the area the gradient paints, so their ink is exact and repeating edges
stay sharp. Soft masks hold coverage, not ink, so they are written in gray of the same brightness and
the file holds no RGB at all.
