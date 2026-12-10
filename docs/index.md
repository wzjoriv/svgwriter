# svgwriter

**svgwriter** builds, edits and renders vector graphics in Python with a complete SVG 1.1 object model.
Shapes move, rotate and scale through one transform; geometry has boolean operations and measurement;
text, images and colors are first-class and numpy-backed; documents render with skia and export to PNG,
PDF, TikZ, DXF, G-code, Excalidraw, icons and more.

```python
import svgwriter as svg

doc = svg.Document()
doc.rect(0, 0, 160, 60, rx=12, fill=svg.LinearGradient.horizontal("gold", "tomato"))
title = doc.text("svgwriter", x=88, y=36, font_size=18, text_anchor="middle")
title[3:].fill = "navy"
doc += svg.paths.star(0, 0, 10, fill="navy").place(30, 30).rotate(15)
doc.save("badge.png", scale=3)
```

New here? Start with {doc}`start/installation` and {doc}`start/quickstart`, then the {doc}`start/tutorial`.
Looking for something specific:

- reusable drawings that save and reopen as themselves: {doc}`guides/components` (`@svg.component`, `svg.Component`)
- bar, line, pie and other charts: {doc}`guides/charts` (`svg.charts`)
- millimetres, inches, angles and relative lengths such as `"50%"` and `em`: {doc}`guides/units`
- adding, moving and removing elements (`el.remove()`): {doc}`guides/documents`
- every class and function: {doc}`reference/index`; the command line: {doc}`reference/cli`

```{toctree}
:caption: Start
:maxdepth: 1

start/installation
start/quickstart
start/tutorial
demos
```

```{toctree}
:caption: Drawing
:maxdepth: 1

guides/geometry
guides/paths
guides/text
guides/fonts
guides/colors-and-images
guides/filters
guides/presets
guides/units
guides/layout
guides/components
guides/charts
```

```{toctree}
:caption: Documents & output
:maxdepth: 1

guides/documents
guides/themes
guides/projects
guides/rendering
guides/export
guides/batches
guides/print-and-colour
guides/diagrams-and-office
guides/inkscape
guides/logos
```

```{toctree}
:caption: Motion
:maxdepth: 1

guides/animation
guides/scenes-and-video
guides/widgets
```

```{toctree}
:caption: Extending
:maxdepth: 1

guides/extending
guides/extensions
```

```{toctree}
:caption: Explanation
:maxdepth: 1

explanation/design
explanation/architecture
explanation/conformance
```

```{toctree}
:caption: Reference
:maxdepth: 1

API <reference/index>
Command line <reference/cli>
```

```{toctree}
:caption: Contributing
:maxdepth: 1

contributing
development/tools
development/api-policy
```
