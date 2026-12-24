# See your drawing

Look at a drawing while you work: in a notebook cell, in a browser tab a script keeps up to date, or as outlines
that show where every shape really is.

(showing-a-drawing)=

## Show a document or an element

`doc.show()` shows a document now, and `element.show()` any element, component, chart or preset alone in a
page fitted to it. `svg.show(a, b, c)` puts several side by side, and takes anything a document can add too:
figures, numpy arrays, images, colors, themes.
In a notebook a drawing at the end of a cell shows without any call; `show()` is for pictures from the
middle of a cell, from a loop, or from a script.

```python
import svgwriter as svg

doc = svg.Document(200, 120)
doc.circle(100, 60, 40, fill="teal")
doc.show()                                   # a notebook cell's output, or the live tab of a script

for radius in (10, 20, 30):
    svg.circle(0, 0, radius, fill="tomato").show()   # one picture per loop step

svg.show(doc, svg.charts.Bar([3, 1, 2]))     # side by side
```

A row that would grow wider than 960 user units wraps into a grid, each column as wide as its widest
picture. `columns=` sets how many pictures go in each row:

```python
colors = ["tomato", "gold", "teal", "steelblue", "orchid", "slategray"]
svg.show(*(svg.circle(0, 0, 20, fill=color) for color in colors), columns=3)
```

Where the picture goes depends on where the code runs:

- **in a notebook** (Jupyter, VS Code, Colab) it appears in the cell's output, also from the middle of a
  cell or inside a loop;
- **in a script** the first call opens one browser tab served from `127.0.0.1:8765`, and later calls
  update that tab in place. Earlier pictures stay in a strip above the drawing to step back through. Run the
  script again and the open tab picks up the new run instead of a second tab opening; when the script ends
  the tab keeps its last picture. Two scripts running at once take the next free port and get a tab each;
- **without a browser or display** (a server, a container) the address is printed, or the picture is saved
  to a temporary file and its path printed. `show()` never stops a script for want of a screen.

`seconds=` shows one moment of an animation as a still (`doc.show(seconds=1.5)`), the frame
`doc.snapshot(1.5)` draws. `window=True` opens a desktop window with the picture as PNG instead of the browser;
it needs Tk (`python3-tk` on Debian and Ubuntu, `python-tk` on Homebrew) and blocks until the window is
closed. `viewer=` takes any function to hand the shown document to, as tests do:

```python
shown = []
doc.show(viewer=shown.append)
print(len(shown), shown[0].width)
```

`show()` shows a drawing; `element.animate.appear(at=2)` makes an element appear two seconds into its
animation. For controls beside the picture, see {doc}`widgets`.

## Seeing objects in notebooks

In Jupyter, documents display as SVG (`_repr_svg_`) and PNG (`_repr_png_`). Every svgwriter object shows a picture when it is the last line of a notebook cell, and `doc.add(obj)`
draws the same picture, so a sheet of previews is one loop away:

| Object | Picture |
| --- | --- |
| `Color`, `Palette` | a swatch; a chip, name and hex for every color |
| `Theme` (`svg.themes.get("default").dark`) | its palette and a sample of each role, on its own background |
| `Typeface`, a font `Face`, theme `Fonts` | a specimen of each face, size or weight |
| `Ease` | the curve over time, with its name |
| `Length`, unit factories (`svg.mm`) | a ruler of that length |
| `Angle`, unit factories (`svg.deg`) | an arc through the angle |
| `Point`, `BBox`, `ViewBox`, `PageSize` | a labeled dot; a dashed box; the page to scale |
| `Matrix`, `Transform`, `Rotate` and the other operations, a `decompose()` result | a grid before and after |
| `PathData`, a path command, `CenterArc` | the outline |
| filters, gradients, patterns, markers | a sample shape using them |
| `Scene` | the baked animation (or the drawing) |
| registries and catalogs (`svg.registry.effect`, `svg.themes`) | a sheet: each name under a sample, 36 at most |

```python
doc = svg.Document()
doc.add(svg.themes.get("default").dark)
doc.fit_to_content(padding=10)
```

```python
sheet = svg.Document()
for x, ease in enumerate(["linear", "ease-in", "ease-out", (0.3, -0.5, 0.7, 1.5)]):
    sheet.add(svg.Ease(ease)).translate(150 * x, 0)
sheet.fit_to_content(padding=10)
```

The pictures go through the same notebook markup as documents: ids are made unique per drawing, and
viewers that strip styles (GitHub) still see the colors. Pictures are not drawn for objects whose text says
it all (CSS styles, references, keywords, settings) or that live in a drawing already (`el.animate`,
characters of a text).

## Seeing the geometry

`doc.wireframe()` (and `el.wireframe()`) returns a copy drawn as thin outlines: no fills, filters,
masks or opacity, images as their box, text at its real size. `bounds=True` adds each shape's bounding
box, dashed, which helps when something lands in the wrong place; `stroke=` and `stroke_width=` set the
outline. The original is not changed.

```python
doc = svg.Document(width=200, height=80)
doc.rect(10, 10, 80, 60, rx=8, fill="teal", filter=svg.filters.drop_shadow())
doc.circle(140, 40, 25, fill="gold").rotate(20)
wire = doc.wireframe(bounds=True)        # the original is unchanged
svg.show(doc, wire)
```

## When show complains

| Message | Fix |
| --- | --- |
| `TypeError: show() needs something to show, such as show(doc) or show(shape, other_shape)` | pass the drawings |
| `TypeError: show() draws documents, elements, components, charts and other objects with a picture; got list` | unpack a list: `svg.show(*items)` |
| `ValueError: show(columns=) takes 1 or more pictures per row, got 0` | one or more |
| `ImportError` with `window=True` | Python has no Tk; the message says what to install |

The [show reference](../reference/show.md) lists `show`, `wireframe` and the notebook pictures.
