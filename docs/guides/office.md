(office-files)=

# PowerPoint, Word and Excel

Save a drawing as a `.pptx`, `.docx` or `.xlsx` file and it opens in Office as shapes, text boxes and
connectors you can edit, not as a picture. Opening those files gives a drawing back:

```python
import svgwriter as svg

doc = svg.Document(320, 180)
card = doc.rect(20, 20, 140, 80, rx=10, fill="teal")
doc.text("Quarterly", font_size=18, fill="white").place(card.bbox.center)
dot = doc.circle(30, fill="gold").right_of(card, gap=60)
doc.line(card, dot, stroke="black", marker_end=svg.markers.arrow())   # a connector glued to both
doc.save("figure.pptx")                  # one slide
doc.save("figure.docx")                  # shapes floating in a Word page
doc.save("figure.xlsx")                  # shapes on the first sheet
svg.show(doc, svg.Document.open("figure.pptx"))
```

`pip install "pysvgwriter[office]"` adds the three formats; without the extra they raise an `ImportError`
that names the install command. The writers take two options: filters and masks have no Office shape, so
an element with one is drawn as a picture at `dpi=` (192 by default), or kept as shapes without the effect
with `fallback="drop"` (see [Pictures where an effect has no shape](export.md#pictures-where-an-effect-has-no-shape)).
What each Office format keeps of every feature is in the [export guide's table](export.md#what-each-format-keeps),
and a list of documents makes a deck ([Pages and slides](export.md#pages-and-slides)).

## PowerPoint

`.pptx` gets one slide per drawing (a list gives a deck), each outline an editable PowerPoint shape
(curves, solid or gradient fill, solid or gradient outline with dashes, dash offset, caps and joins,
transparency, hyperlink), text as editable text boxes (with their outline), images as pictures and
SMIL as slide effects, all in the drawing's paint order. Groups of several shapes and every
`svg.Layer` become PowerPoint groups named like the element (its `label`, else its `id`), and a hidden
layer stays in the deck as a hidden group you can show from the selection pane. Shapes take the same
names, their `<title>` and `<desc>` become their title and alt text, and the drawing's own `<title>`
and `<desc>` become the file's title and comments. Pictures keep their turn, mirror, clip path,
`slice` crop and opacity as PowerPoint picture settings (a skewed picture is drawn upright into its
box). Connectors are native connectors
glued to the shapes at their ends and kept in drawing order; their arrowheads, dots and diamonds become
PowerPoint line ends (sized small, medium or large, whichever is nearest) when they are the line's color,
and other markers are drawn as shapes. Horizontal and vertical guides become the slide's guides, with
their labels and colors.

Reading a deck gives the shapes, pictures, text boxes and effects of a slide as native SVG elements and
presets, with the same paints and links. `slide=` picks one, counted from 0 (the first by default);
`svg.Document.open_all("deck.pptx")` reads every slide, and a slide past the end raises `IndexError`
(`the deck has 2 slides, not slide 2`). Groups come back as groups (moved, resized, turned and
flipped as PowerPoint shows them), shapes keep their flips, names (as `label`), titles, alt text and
hidden state, and freeforms keep their arcs and PowerPoint's even-odd fill.

Preset shapes read back as paths, adjust handles included: rectangles, rounded rectangles, ellipses,
lines, triangles, diamonds, parallelograms, trapezoids, pentagons, hexagons, chevrons, arrows, stars,
plus, clouds, the rectangle, rounded rectangle, ellipse and cloud callouts (the cloud callout's bubbles
are approximate), and the flowchart shapes (process, alternate process, decision, terminator, document,
multiple documents, data, predefined process, manual input, preparation, connector, off-page connector,
delay, display, merge, extract, sort, collate, or, summing junction, magnetic disk, punched card and
punched tape). Any other preset warns and keeps its box. Theme colors (`schemeClr` with `lumMod`,
`lumOff`, `tint` and `shade`) resolve through the deck's theme.

Text boxes read as wrapping text blocks the size of the box: lines wrap at the box width minus its
insets (unless the box is set not to wrap), sit at its top, middle or bottom, and keep each
paragraph's alignment, line spacing, space before and after, indent level and bullets or numbers.
Runs keep their own font, size, color, bold and italics. A box set to shrink text on overflow uses
the scale PowerPoint saved, or shrinks the text until it fits when none was saved; a box set to
resize to its text grows to fit it.

On the way out, an `svg.TextBlock` (and a text box read from a deck) becomes one editable PowerPoint
text box with the same wrap, insets, anchor, autofit and paragraphs, so a deck read and written again
keeps text you can edit and reflow in PowerPoint:

```python
import svgwriter as svg

doc = svg.Document(480, 270)
doc.add(svg.TextBlock("Reef fish gather where the current brings plankton past the coral heads.",
                      width=200, padding=8, font_size=16)).align(doc, "top_left", offset=(20, 20))
doc.export("pptx")   # one wrapping text box, 8 px insets
doc
```

## Word

`.docx` gets the drawing as native Word shapes floating in one paragraph as tall as the drawing,
with the same outlines, paints, text outlines, pictures, names, alt text and links as the PowerPoint
export. A list of documents is not a Word format: save each drawing on its own. A drawing wider or taller than the page's text area gets a page that fits it (landscape when
it is wider than tall).

Reading a Word file gives paragraphs, headings (`Title`, `Heading 1`-`6`), bulleted and numbered lists and line breaks laid out top to
bottom like Markdown, with each run's bold, italics, underline, strike-through, size, color and
font as a styled `<tspan>`. Inline pictures and shapes take their place in the flow; floating ones
keep their position, and their text boxes come back as text. Shape and text colors taken from the
document's theme (with tint, shade or luminance changes) are resolved through it. Table cells are read as paragraphs.
A file svgwriter wrote comes back as the drawing in place, as tall as the drawing and as wide as its
rightmost shape (Word records no width for it). Hyperlinks in text and on shapes come back as links,
and shapes and pictures keep their turn, flips, clip, names and alt text.

## 3D models

An [`svg.Model3D`](3d.md#models-on-the-page) becomes a 3D model in PowerPoint and Word: the reader turns it
with its handle and resizes it like one inserted there, and it looks as the drawing does until turned. The
model goes in as a GLB part (the very bytes it was read from when it came from an unchanged GLB file) with
the drawing as its picture, which programs without 3D models show. A painted background stays a shape behind
it. `view3d="model"` makes every `scene3d.View3D` a 3D model too; the default, `"picture"`, keeps them as
shapes.

```python
from svgwriter import scene3d

doc = svg.Document(480, 270)
crate = doc.add(svg.Model3D(scene3d.box(material=scene3d.Lambert("tomato")), width=240, height=200))
doc.text("Turn me", font_size=16).below(crate, gap=6)
doc.save("crate.pptx")
back = svg.Document.open("crate.pptx")   # the model comes back as a Model3D, seen the same way
doc
```

Reading a deck or document gives each 3D model as a `Model3D` with the camera it is seen through, whether
svgwriter or PowerPoint and Word wrote it; a model whose file cannot be read comes back as its picture.

## Excel

`.xlsx` gets the drawing as editable Excel shapes on the first sheet: the same shapes, text boxes,
pictures, equations, links and named groups as a PowerPoint slide, gathered in one group anchored at
cell A1 at the drawing's natural size. Slide effects and guides have no place on a sheet and are left
out (and reported).

Reading a workbook gives the shapes, pictures and text boxes drawn on a sheet
(`svg.Document.open("book.xlsx", sheet=1)`, counted from 0; a sheet past the end raises `IndexError`), read
as from a slide and placed by their cell anchors with the sheet's column widths and row heights. Cell values
are not read; for a chart of cell data, read the cells with a spreadsheet library and draw it with
{doc}`charts`.

## Equations

Formulas made with `svg.math` (LaTeX, MathML or AsciiMath) remember their source, so the
PowerPoint and Word exports write them as native, editable Office equations instead of outlines.
The LaTeX goes through MathML (`latex2mathml`) to Office Math: fractions, scripts, roots, sums and
integrals, accents, bars, limits, `\left`/`\right` delimiters, matrices, text and Greek letters.
Each equation is centered on the box the formula occupied, in Cambria Math at the drawn size; in Word
it floats over the shapes, or becomes an equation paragraph when the drawing holds nothing else.
LaTeX with no Office equivalent stays as outlines. Reading a deck back typesets each equation again
from its structure, as a `svg.latex` formula at the same size and place; without a math engine it
comes back as its characters.

```python
import svgwriter as svg

slide = svg.Document(320, 120)
slide.add(svg.latex(r"\int_0^1 x^2\,dx = \frac{1}{3}", display=True)).scale(2).align(slide)
slide.save("formula.pptx")      # an editable equation, not shapes
slide
```

## Slide effects

PowerPoint keeps SMIL as slide effects that start with the slide, each at its own `begin` (no clicks
needed), and reading a deck turns them back into `element.animate` presets:

| SMIL (preset) | PowerPoint effect |
| --- | --- |
| opacity 0 to 1, 1 to 0 (`fade_in`, `fade_out`) | Fade entrance, Fade exit |
| `set visibility` (`appear`, `disappear`) | Appear, Disappear |
| translate or `animateMotion` (`translate`, `place`, `slide_in`, `follow`, `bounce`, `shake`) | custom motion path |
| rotate (`rotate`, `spin`) | Spin |
| scale (`scale`, `grow`, `shrink`, `pulse`) | Grow/Shrink |
| fill or stroke color (`tween("fill", ...)`, two-color `color_cycle`) | color change of the fill or the line |

`begin`, `duration`, `repeat`, `freeze` and there-and-back values (`pulse`, `color_cycle`) carry over; an
ease becomes PowerPoint's accelerate and decelerate fractions, so curves are approximated. Shapes with
an entrance effect are drawn in their visible state, since PowerPoint hides them until the effect.
PowerPoint spins and scales about the shape's center, so a named or custom pivot (`about=`, `anchor`)
other than the center is not kept, and motion paths are followed without turning. Anything else
(`morph`, `draw`, `create`, `write`, `wipe`, `typewriter`, `skew`, `blink`, sync-based `begin`) is
dropped, and listed in the export's one report (see
[Pictures where an effect has no shape](export.md#pictures-where-an-effect-has-no-shape)).
