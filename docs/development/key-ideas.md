# Key ideas

The main ideas behind the API:

**Geometry is local; placement is a transform.** SVG coordinates are written as given and never rewritten
by moves. A single immutable affine matrix, `el.matrix`, places each element, and the writer turns it into the
shortest equivalent `transform` text. Rewriting `cx` on every move would not work for paths, groups or
images and could not express rotation.

**Operators keep two meanings apart.** Element operands are structural (`a + b` groups, `a - b` subtracts
areas); numbers, pairs and matrices transform a copy (`el + (dx, dy)`, `el * 2`, `el @ 30`, `M @ el`).
Nothing bakes coordinates implicitly.

**Values are numeric and broadcastable.** Colors are 0-1 floats with alpha, images are numpy arrays with
a separate alpha that is a scalar when opaque, point lists and path nodes are `(N, 2)` arrays, and
matrices map arrays in one step.

**Keep the model, render at the end.** Elements hold only the properties needed to draw them. Shaping
text, bounding boxes, 3D visibility and rasterizing happen when an export, a preview or a measurement asks
for them, and edits invalidate cached results. Rasterizing is an optional last step, never a storage format.

**Everything is built from paths, images and groups.** Charts, math, components and 3D views write
ordinary SVG out of those three, so every exporter, theme and editor handles them without special cases.
Higher-level objects keep their parameters in svgwriter's XML namespace, so a saved file reopens as the same
live object; a file edited elsewhere reopens as a plain group, with a warning.

**Everything converts, or says why not.** Every graphics element can become a path, a group, an image
or pixels; impossible conversions raise a `TypeError` that names the alternative.

**One renderer, extended where skia stops.** skia's SVG renderer draws vectors; svgwriter adds images,
text, CSS and linked files around it on the same canvas, and uses the same painter for PDF.

**Registries over branches.** Exporters and importers, renderers for animation and composite shapes are
registered by name, so third-party code plugs in the same way the built-ins do. Themes are registered
the same way, and the catalogs (`svg.themes`, `svg.filters`, ...) are where you browse them.

**Themes name roles, CSS applies them.** Elements say what they are (`as_role("box")`), a `Theme` says
how each role looks, and the document writes one CSS rule per role in use. The output is ordinary SVG
that any viewer or editor can restyle by changing the sheet, and every svgwriter renderer and exporter
already resolves CSS, so no separate code path exists for themed drawings. A theme is an immutable value:
variants come from `replace`, derived colors are plain functions over typed `Color` methods rather than
an expression language, and the default theme is a context variable set by `with theme:`, not a mutable
module setting, so concurrent code cannot change another's drawings. Theme files hold literals and
`{palette.name}` references only, so loading one never runs code.

**Everything previews.** Every public object that can be shown has a picture (`_repr_svg_`,
`_repr_png_`, or `__svgwriter__` returning a drawing), so notebooks, `svg.show` and the docs display it
without extra code.

**Pay only for what you use.** `import svgwriter` loads the core model; numpy, text shaping, animation,
math, 3D, charts and the raster backend load on first use. Optional features live behind extras.
