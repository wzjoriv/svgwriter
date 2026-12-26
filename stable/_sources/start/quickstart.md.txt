# Quickstart

## A document and some shapes

```python
import svgwriter as svg

doc = svg.Document(200, 120)                       # width, height and a matching viewBox
sky = doc.rect(0, 0, 200, 120, fill="ivory")
sun = doc.circle(160, 30, 18, fill="gold")
hill = doc.ellipse(60, 120, 90, 40, fill="seagreen")
title = doc.text("Hello", font_size=24)
title.center = sky.center                          # centered on the background, whatever its size
doc.save("hello.svg")
doc
```

Every SVG element is a class (`svg.Circle`) with a lowercase alias (`svg.circle`). Documents and groups
have shortcuts (`doc.circle(...)`) that build, add and return the element. Keyword arguments are SVG
attributes in Python spelling: `stroke_width` is `stroke-width`, `class_` is `class`, `view_box` is `viewBox`
(an SVG spelling such as `viewBox=` raises a `TypeError` naming the keyword to use). Points such as
`sky.center` or `sun.top_left` place one element relative to another.

## Move things

```python
sun.translate(-20, 10)          # move
sun.scale(1.5)                  # about its center (the anchor)
hill.rotate(-5)                 # 5 degrees counter-clockwise (positive turns clockwise on screen)
print(sun.position)             # where its center is now
doc
```

Geometry attributes (`cx`, `x`, `d`, ...) stay as written; placement goes through the element's
`matrix` (its transform). See {doc}`../guides/geometry`.

## Combine and measure

```python
ring = svg.circle(0, 0, 40) - svg.circle(0, 0, 25)    # boolean difference, a <path>
print(ring.length, ring.contains(30, 0))
doc += ring.place(100, 60).update(fill="tomato", opacity=0.7)
doc
```

## Render and export

```python
pixels = doc.rasterize(scale=2)       # numpy float32 RGBA, shape (240, 400, 4)
doc.save("hello.png", scale=2)
doc.save("hello.pdf")                 # vector PDF
doc.save("hello.tex")                 # TikZ
```

## Read it back

```python
again = svg.Document.open("hello.svg")
print(again[0].tag, len(again))       # top-level content by index
again
```

## Start a project

For a design with its own theme, components and outputs, start a project folder from a preset and let
the command line build it:

```console
$ svgwriter new my-poster --preset poster      # or: blank, slides, animation (--notebook for main.ipynb)
$ cd my-poster
$ svgwriter preview                            # a browser page that reloads on every save
$ svgwriter build                              # PDF, SVG and PNG into output/
```

Named sizes work in any document: `svg.Document(size="a4")` draws in millimeters. See
{doc}`../guides/projects`.

## Seeing your drawing

`doc.show()` shows the drawing now: in a Jupyter notebook as the cell's output, and from a plain script in
a browser tab that later calls update in place. `svg.explore(fn)` adds sliders and pickers beside it.
`doc.save("hello.svg")` (or `.png`, `.pdf`) writes the file next to the script. In a project,
`svgwriter preview` shows it live. See {doc}`../guides/show`.

## Next steps

- The {doc}`course <../tutorial/index>`: a course of short lessons in twelve modules, from a first drawing to animation, 3D,
  PowerPoint and fonts, each a script with a notebook of pictures and each module ending in a project.
- {doc}`../guides/show` and {doc}`../guides/widgets`: pictures in notebooks and browser tabs, `svg.explore` sliders and the live preview.
- {doc}`../guides/layout` to place things in rows, grids and pages; {doc}`../guides/geometry` to move, rotate and align.
- {doc}`../guides/text` for type, {doc}`../guides/colors` for colors, {doc}`../guides/themes` for themes and roles, {doc}`../guides/animation` to make things move.
- {doc}`../guides/components` to turn a drawing into a reusable piece (`@svg.component`), and
  {doc}`../guides/charts` for bar, line and pie charts (`svg.charts`).
- {doc}`../guides/presets` for the built-in patterns, filters and effects, and {doc}`../guides/extending/index` to register your own.
- {doc}`../guides/icons` for `svg.icon(...)`, {doc}`../guides/mockups` for device, window and code mockups and
  {doc}`../guides/3d` for 3D worlds; {doc}`../guides/clipboard` to copy a drawing into another application.
- {doc}`../guides/export` for every file format (`save`, `Document.open`, `export`); {doc}`../guides/documents` for
  `doc.add`, `doc.find`, drawing order (`z_index`), connectors (`doc.line(a, b)`), links and `doc.defaults()`;
  {doc}`../guides/python-objects` for `Document.from_object`, `doc.to_object` and `doc.draw_on` with matplotlib,
  PIL and other objects.
- {doc}`../guides/projects` for `svgwriter new`, `preview` and `build`.
- `svg.types` names every input form the API accepts (`svg.types.PointLike`, `svg.types.ColorLike`, ...), for
  annotating your own helpers; see {doc}`../guides/geometry`.
