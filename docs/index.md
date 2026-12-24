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
doc
```

New here? Start with {doc}`start/installation` and {doc}`start/quickstart`, then the {doc}`tutorial/index`; {doc}`development/key-ideas` explains the ideas the API is built on.
The guides are grouped by task: {doc}`sections/drawing`, {doc}`sections/text`, {doc}`sections/color`,
{doc}`sections/layout`, {doc}`sections/motion`, {doc}`sections/data`, {doc}`sections/output` and
{doc}`guides/extending/index`. Looking for something specific:

- adding, finding, reordering and removing elements (`doc.find`, `el.remove()`): {doc}`guides/documents`
- lines that follow the shapes they join (`doc.line(a, b)`): [Connectors](guides/documents.md#connectors)
- seeing a drawing while you work (`doc.show()`): {doc}`guides/show`
- millimeters, inches, angles and relative lengths such as `"50%"` and `em`: {doc}`guides/units`
- a dark version of a drawing, or one card in another theme (`color_scheme="dark"`): {doc}`guides/themes`
- reusable drawings that save and reopen as themselves: {doc}`guides/components` (`@svg.component`)
- buttons, badges, switches, progress bars, tables and other interface pieces (`svg.ui`): {doc}`guides/ui`
- icons (`svg.icon`), device and window mockups (`svg.mockups`) and 3D (`svg.scene3d`): {doc}`guides/icons`,
  {doc}`guides/mockups`, {doc}`guides/3d`
- shapes, icons, mockups, layouts and components side by side:
  [Shapes, icons, mockups and components](guides/components.md#shapes-icons-mockups-and-components)
- bar, line, pie and other charts: {doc}`guides/charts` (`svg.charts`); graphs and maps: {doc}`guides/diagrams`,
  [Maps and geometry](guides/python-objects.md#maps-and-geometry)
- PowerPoint slides and Word documents: {doc}`guides/office`; files for a print shop: {doc}`guides/print-and-color`
- every class and function: {doc}`reference/index`; the command line: {doc}`development/cli`;
  everything you can register: {doc}`development/registries`

```{toctree}
:caption: Start
:maxdepth: 1

start/installation
start/extras
start/quickstart
demos
```

```{toctree}
:caption: Tutorial
:maxdepth: 2
:glob:

tutorial/index
tutorial/*/index
```

```{toctree}
:caption: Guides
:maxdepth: 2

sections/drawing
sections/text
sections/color
sections/layout
sections/motion
sections/data
sections/output
guides/extending/index
```

```{toctree}
:caption: Development
:maxdepth: 1

development/key-ideas
development/architecture
development/registries
development/formats-and-clipboard
development/cli
API reference <reference/index>
```

```{toctree}
:caption: Project
:maxdepth: 1

contributing
```
