# svgwriter

[![Tests](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml/badge.svg)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![Docs](https://github.com/wzjoriv/svgwriter/actions/workflows/docs.yml/badge.svg)](https://wzjoriv.github.io/svgwriter)
[![PyPI](https://img.shields.io/pypi/v/pysvgwriter)](https://pypi.org/project/pysvgwriter/)
[![Python](https://img.shields.io/pypi/pyversions/pysvgwriter)](https://pypi.org/project/pysvgwriter/)
[![CPython 3.10-3.15](https://img.shields.io/badge/CPython-3.10%E2%80%933.15-blue)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![Linux · Windows · macOS](https://img.shields.io/badge/OS-Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-blue)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Build, edit and render vector graphics in Python with a complete SVG 1.1 object model. Shapes move,
rotate and scale through one transform; geometry has boolean operations and measurement; text, images
and colors are first-class (numpy-backed); documents render with skia and export to PNG, PDF, TikZ, DXF
and more. Python 3.10+, `pip install pysvgwriter` (brings skia-python, numpy, uharfbuzz and tomlkit), then `import svgwriter`.

```python
import svgwriter as svg

doc = svg.Document()                                    # sized to its content when saved or shown
doc.rect(0, 0, 160, 60, rx=12, fill=svg.LinearGradient.horizontal("gold", "tomato"))
doc.circle(30, 30, 18, fill=(1, 1, 1, 0.8))             # colors: names, CSS, or 0-1 tuples (alpha too)
title = doc.text("svgwriter", x=104, y=35, font_size=15.3, text_anchor="middle")
title[3:].fill = "navy"                                  # style a character range (becomes a <tspan>)

star = svg.paths.star(0, 0, 10, points=5, fill="navy")
doc += star.place(30, 30).rotate(15)                    # placement and rotation go through `t`

doc.save("badge.svg")                                    # also .png .pdf .tex .eps .dxf .ico ...
pixels = doc.rasterize(scale=2)                          # numpy float32 RGBA, shape (rows, cols, 4)
```

<img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/readme.png" alt="The badge drawn by the code above" width="320">

## Feature overview

| Area | What you get |
| --- | --- |
| Elements | Every static SVG 1.1 element as a class with a lowercase alias (`svg.Circle` / `svg.circle`); every attribute readable and writable by its Python name (`el.stroke_width`, `el.view_box`) |
| Placement | `el.matrix` is one affine `Matrix`; `translate`, `rotate`, `scale`, `skew`, `flip_x`/`flip_y` (parent or `local=True` frame) about an `anchor` (bounding-box centre unless pinned); `place(x, y)`, `position`, `bbox`; points and edges as attributes (`a.center = b.center`, `a.top = b.bottom + 4`); `doc.wireframe(bounds=True)` to see the geometry |
| Operators | `el + (dx, dy)`, `el * 2`, `el @ 30` (rotate), `M @ el`; `a \| b`, `a & b`, `a - b`, `a ^ b` boolean ops on shapes, text, groups and `<use>` |
| Paths | Fluent `svg.path().move_to(0, 0).line_to(10, 0).arc_to(5, 5, 10, 10).close()`; `path.nodes` as an `(N, 2)` array; `length`, `at_length`, `contains`, `bbox_exact`, `stroked`, `simplify`; path effects baked into geometry (`roughen`, `dash`, `stamp`, brush strokes with `taper`, your own with `@svg.registry.path_effect`); ready-made shapes in `svg.paths` (`star`, `gear`, `heart`, `spiral`, `wave`, `callout`, ...) ([Paths](https://wzjoriv.github.io/svgwriter/guides/paths.html#ready-made-shapes)) |
| Conversions | `to_path()` (text via glyph outlines, groups merged, clips flattened), `to_image()`, `rasterize()`, `to_group()`, `clone(linked=True)` for `<use>`; clear errors when impossible |
| Clipping | `art.clip(svg.circle(50, 50, 40))` on any element; `flatten_clip()` |
| Text | `text[i]` / `text[a:b]` move, rotate or style characters while staying real text; `tspan` layout, CSS and inherited fonts; `text.glyphs()` for free-form outlines |
| Colors and images | `Color` in 0-1 floats with alpha (auto `*-opacity`); `Image(numpy_array)` with color channels and broadcastable alpha; `Image.open("photo.png")`; Porter-Duff compositing `a \| b` (over), `a & b` (in), `a - b` (out), `a ^ b`, `a * b` (multiply), `a.composite(b, "screen")` |
| Documents | `doc[0]`, `doc["logo"]`, `for el in doc`; auto-size to content; definitions land in `<defs>` when referenced; `doc.add(x)` takes elements, documents, matplotlib figures and anything with `__svgwriter__`, `_repr_svg_`, `_repr_png_` or `_repr_jpeg_` (see [Adding other objects](#adding-other-objects)); notebook display; drawing order with `el.to_front()` and `group.sort(key="z")`; gradients, filters and patterns shared live between documents; `doc.to("pil" / "numpy" / "skia" / "matplotlib")` out and `Document.from_object(x)` in; every object (colors, themes, easings, filters, registries, ...) previews as a picture ([Documents](https://wzjoriv.github.io/svgwriter/guides/documents.html)) |
| Themes | `svg.Theme` palettes, fonts and role styles; `el.as_role("box")` marks elements, the document writes one CSS rule per role so the SVG stays restylable; eleven built-in themes (light, dark, paper, print, mono, noir, brutalist, dracula, ...); `=` expressions in theme files; `theme.replace(...)` variants, TOML theme files, `with theme:` defaults |
| Presets | Catalogues of ready-made looks, each open to your own with a decorator: `fill=svg.patterns.hatch()` (stripes, dots, checker, grid, waves, seeded noise, ...), `svg.gradients.sunset()` and OKLCH blends, `el.filter = svg.filters.long_shadow()` (shadows, glow, outline, the CSS color functions, photo looks, distortions, lighting, ...; combine them with `f >> g` to chain, `f + g` to layer, `f | g` to blend and `f.strength(0.5)` to dial down, see [Filters](https://wzjoriv.github.io/svgwriter/guides/filters.html)), `marker_end=svg.markers.arrow()` sized by stroke width, and effects for any element that keep text as text: `shape.effect("neon")`, `shape.effect.neon()`, `text[4:9].effect("fire")` (fire, ice, smoke, metal, wind, snow, neon, glass, embossed, sticker, retro print, spotlight; every filter works as an effect too), animated for SVG, GIF and video |
| Rendering | skia: `rasterize(pixels=..., padding=...)` to numpy, embedded and linked images, text, CSS `<style>`; deterministic output |
| Export / import | A registry by name or extension: more than 30 formats from SVG and PNG to PDF, TikZ, DXF, G-code, PowerPoint, Graphviz and Mermaid (see [Export and import](#export-and-import)); `class Foo(svg.Format, name="foo")` adds more; `svg.registry.<kind>` is where every extension is added (formats, filters, themes, effects, converters, commands, ...) and catalogues such as `svg.themes.dark` or `svg.filters` are what you browse ([Extending](https://wzjoriv.github.io/svgwriter/guides/extending.html)) |
| Projects | `svgwriter new my-poster --preset poster` starts a design folder (`svgwriter.toml`, theme, components, animations, assets); `svgwriter build` writes every output and `svgwriter preview` reloads a browser page on save; `blank`, `poster`, `slides`, `animation`, `social`, `logo`, `icons`, `diagram` and `chart` presets build out of the box, as scripts or notebooks |
| Sizes and units | `svg.Document(size="a4")`, `"letter"`, `"slide-16:9"`, `"instagram-story"`, ... with real units, so the drawing counts in mm or inches; `svg.mm`, `svg.inch`, `svg.pt` lengths and `svg.deg`, `svg.turn` angles |
| Widgets | `@svg.widgets.controls(hue=(0, 360), suit=["♠", "♥"], glow=False)` declares sliders, button rows, toggles and colour pickers as plain data; `svg.explore(fn)` shows them beside the live drawing in a notebook (`pysvgwriter[widget]`) with `.values`, `.save()` and `.code()`; `svgwriter preview` shows the same controls as a form; `svg.sweep(fn, hue=(0, 360))` animates them into baked SVG, GIF, MP4 or PowerPoint |
| Animation | SMIL elements and `el.animate` presets (your own too, started by a click or hover); `svg.Scene` classes rendered to video, GIF or SMIL by `svgwriter animate`; `svg.interpolate(a, b, t)` tweens and morphs any two shapes; PowerPoint slide effects both ways. See the [Animation](https://wzjoriv.github.io/svgwriter/guides/animation.html) and [Scenes and video](https://wzjoriv.github.io/svgwriter/guides/scenes-and-video.html) guides |

## Geometry in one minute

SVG coordinates are an element's own geometry and are written exactly as given; everything after that
goes through the transform, so the output stays the SVG a person would write.

```python
import svgwriter as svg

c = svg.circle(50, 50, 10)          # writes cx="50" cy="50" r="10"
c.translate(20, 0).rotate(45)       # parent axes by default; local=True for the shape's own axes
print(c.cx, c.position)             # 50.0 (local geometry) and where its centre is now: (70, 50)
print(c.matrix)                         # shortest equivalent transform text

ring = svg.circle(0, 0, 40) - svg.circle(0, 0, 25)   # boolean difference, a <path>
print(round(ring.length, 1), ring.contains(0, 0))
```

`*` and `@` never bake coordinates: `el * 2` is a scaled copy, `el @ 30` a rotated copy and `M @ el` a
copy with matrix `M` applied. Baking is explicit: `el.to_path()` folds the transform into `d`.

## Adding other objects

`doc.add(x)` (and `group.add(x)`) turns whatever it is given into elements, trying in this order: an
element; any object with an `__svgwriter__()` method, which returns an element, a document or anything
else `add` takes; a `Document` (a copy of its `<svg>` in a `<g>`); a networkx, igraph or rustworkx
graph (with `pysvgwriter[graph]`); a numpy array (an `<image>`); a
matplotlib figure or anything with `savefig`, and anything with `_repr_svg_` (the IPython display protocol), parsed into editable SVG elements; and
anything with only `_repr_png_` or `_repr_jpeg_`, embedded as an `<image>`.

```python
class Badge:
    def _repr_svg_(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="9"/></svg>'

doc.add(Badge()).translate(150, 10).scale(0.5)          # also: doc.add(fig) for a matplotlib figure
```

## Export and import

Formats are found by name or file extension: `doc.save("figure.pdf")`, `svg.Document.open("figure.pdf")`,
`doc.export("eps")` for bytes. `svg.formats.writers()` and `svg.formats.readers()` list the formats.

| Format | Extension(s) | Export | Import | Notes |
|---|---|:---:|:---:|---|
| SVG | `.svg` | ✓ | ✓ | the native format; ids, links, `<style>` and animation kept; `pretty`, `precision`, `compact_paths` |
| SVGZ | `.svgz` | ✓ | ✓ | gzip-compressed SVG |
| PNG | `.png` | ✓ | ✓ | `scale`, `size`, `padding`, `background`; text becomes pixels; import is an `<image>` |
| JPEG | `.jpg` `.jpeg` | ✓ | ✓ | `quality`; import is an `<image>` |
| WebP | `.webp` | ✓ | ✓ | `quality`; import is an `<image>` |
| BMP | `.bmp` | ✓ | ✓ | import is an `<image>` |
| GIF (incl. animated) | `.gif` | ✓ | ✓ | animated automatically when the drawing has SMIL animation (`fps`, `duration`, `loop`; no ffmpeg); import is the first frame as an `<image>` |
| APNG | `.png` | ✓ | ✓ | `animate=True` plays the SMIL animation; import is the first frame |
| Animated WebP | `.webp` | ✓ | ✓ | `animate=True`; import is the first frame |
| PPM / PGM / PNM | `.ppm` `.pgm` `.pnm` | ✓ | ✓ | import also reads `.pbm` |
| ICO | `.ico` | ✓ | ✓ | PNG entries at `sizes=`, `padding=`; import takes the largest image |
| ICNS | `.icns` | ✓ | ✓ | standard and Retina sizes; import takes the largest image |
| PDF | `.pdf` | ✓ | ✓ | vector (skia); text kept as text, in an embedded font subset; import reads paths, images, clips, text and shadings, `page=`; links stay clickable; a list of documents gives one page each |
| EPS / PostScript | `.eps` `.ps` | ✓ | ✓ | text kept as text (ASCII in standard fonts); no transparency; import is a small PostScript interpreter |
| TikZ | `.tikz` `.tex` | ✓ | ✓ | `standalone=True` for a compilable document; text kept as `\node`; import reads `\draw`, `\fill`, nodes, `\foreach` |
| DXF | `.dxf` | ✓ | ✓ | CAD polylines in mm, one layer per colour; import reads lines, polylines, circles, arcs, ellipses |
| HPGL | `.hpgl` `.plt` | ✓ | ✓ | pen plotters and cutters, one pen per colour |
| G-code | `.gcode` `.nc` `.ngc` | ✓ | ✓ | `mode="mill"` or `"laser"`, `feed`, `cut_z`, `tolerance` |
| Excalidraw | `.excalidraw` | ✓ | ✓ | writes outlines, text, images and links; import reads shapes, arrows, text, images and groups (also `.json`) |
| GeoJSON | `.geojson` | ✓ | ✓ | each top-level element a Feature with its id and `data-*` properties; import draws geometries, Features and FeatureCollections; no shapely needed |
| WKT | `.wkt` | ✓ | ✓ | well-known text of every shape as one geometry; import reads WKT and EWKT |
| HTML | `.html` `.htm` | ✓ | ✓ | standalone page with the SVG inline (text kept as text), `css=`, `handlers=`; import reads the first inline `<svg>` |
| PowerPoint | `.pptx` | ✓ | ✓ | needs `pysvgwriter[office]`; editable shapes and text boxes both ways, `slide=` on import; text kept as text; a list of documents gives one slide each; `svg.latex` formulas become editable equations |
| Word | `.docx` | ✓ | ✓ | needs `pysvgwriter[office]`; editable shapes, pictures and text boxes out; import lays out paragraphs, headings, lists and styled runs as `<text>` with pictures in flow; `svg.latex` formulas become editable equations |
| Excel | `.xlsx` | ✓ | — | needs `pysvgwriter[office]`; the drawing as a picture |
| Markdown | `.md` `.markdown` | — | ✓ | headings, lists, code and bold become `<text>` |
| Plain text | `.txt` `.text` | — | ✓ | one `<text>` per line |
| Graphviz DOT | `.dot` `.gv` | — | ✓ | laid out by Graphviz (`dot`, or `SVGWRITER_DOT`) |
| Mermaid | `.mmd` `.mermaid` | — | ✓ | flowcharts need no tool (built-in parser and layout); other diagrams use `mmdc` (`SVGWRITER_MMDC`) |
| PlantUML | `.puml` `.plantuml` | — | ✓ | drawn by `plantuml` |
| D2 | `.d2` | — | ✓ | drawn by `d2` |
| LaTeX math | `svg.latex(...)` | — | ✓ | formulas as glyph outlines: TeX (`latex` + `dvisvgm`), else Ziamath (`pysvgwriter[math]`), else matplotlib mathtext |
| Video frames | `.mp4` `.webm` `.mov` | ✓ | ✓ | needs ffmpeg: `render_animation` writes frames, `svgwriter.motion.video.Video` reads them |

Office output (PowerPoint, Word, Excel) needs the `office` extra (`pip install "pysvgwriter[office]"`); elements with a filter or mask become pictures, which `fallback="image"` (default) or `fallback="drop"` and `dpi=` control ([Diagrams and Office files](https://wzjoriv.github.io/svgwriter/guides/diagrams-and-office.html)). Every format and what it keeps is in the [Export and import guide](https://wzjoriv.github.io/svgwriter/guides/export.html); physical sizes and colour profiles are in [Print and colour](https://wzjoriv.github.io/svgwriter/guides/print-and-colour.html).

A `svg.Format` subclass adds a format of your own, and packages add formats, presets, themes and more
through entry points (see [Extending svgwriter](https://wzjoriv.github.io/svgwriter/guides/extending.html)).

```python
doc.save("figure.pdf")                         # vector PDF
doc.save("figure.tex", standalone=True)        # TikZ picture
doc.save("plate.dxf")                          # CAD/CNC polylines in millimetres
doc.save("icon.ico", sizes=(16, 32, 48), padding=4)
doc.save("sketch.excalidraw")                  # write one, then read it back
svg.Document.open("sketch.excalidraw").save("sketch.svg")   # (or open an Excalidraw file of your own)
```

## Demos

[`demos/`](https://github.com/wzjoriv/svgwriter/tree/main/demos) holds complete design projects, each an ordinary `svgwriter new` project that uses several features together; open one and run `svgwriter preview`, or open the notebook in its folder to see it step by step with pictures and live controls (see the [demos page](https://wzjoriv.github.io/svgwriter/dev/demos.html)).

| | | | | | |
|:---:|:---:|:---:|:---:|:---:|:---:|
| [![Playing card](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/playing-card.png)](https://github.com/wzjoriv/svgwriter/blob/main/demos/playing-card/playing-card.ipynb)<br>[Playing card](https://github.com/wzjoriv/svgwriter/blob/main/demos/playing-card/playing-card.ipynb) | [![Calculator kit](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/calculator-kit.png)](https://github.com/wzjoriv/svgwriter/blob/main/demos/calculator-kit/calculator-kit.ipynb)<br>[Calculator kit](https://github.com/wzjoriv/svgwriter/blob/main/demos/calculator-kit/calculator-kit.ipynb) | [![Game title screen](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/game-title-screen.gif)](https://github.com/wzjoriv/svgwriter/blob/main/demos/game-title-screen/game-title-screen.ipynb)<br>[Game title screen](https://github.com/wzjoriv/svgwriter/blob/main/demos/game-title-screen/game-title-screen.ipynb) | [![Solar System lesson](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/solar-system-lesson.gif)](https://github.com/wzjoriv/svgwriter/blob/main/demos/solar-system-lesson/solar-system-lesson.ipynb)<br>[Solar System lesson](https://github.com/wzjoriv/svgwriter/blob/main/demos/solar-system-lesson/solar-system-lesson.ipynb) | [![Hero banner](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/hero-banner.gif)](https://github.com/wzjoriv/svgwriter/blob/main/demos/hero-banner/hero-banner.ipynb)<br>[Hero banner](https://github.com/wzjoriv/svgwriter/blob/main/demos/hero-banner/hero-banner.ipynb) | [![Beach clean-up poster](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/beach-cleanup-poster.png)](https://github.com/wzjoriv/svgwriter/blob/main/demos/beach-cleanup-poster/beach-cleanup-poster.ipynb)<br>[Beach clean-up poster](https://github.com/wzjoriv/svgwriter/blob/main/demos/beach-cleanup-poster/beach-cleanup-poster.ipynb) |

## Examples

[`examples/`](https://github.com/wzjoriv/svgwriter/tree/main/examples) is a 27-step learning path, from a first drawing to paths, paint, formats, animation, themes, PowerPoint, widgets and fonts; each step is a runnable script with a Jupyter notebook next to it that shows the results as pictures (see its [README](https://github.com/wzjoriv/svgwriter/blob/main/examples/README.md)). All pictures below are rendered by svgwriter.

[![One drawing in every built-in theme](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/themes.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/18_themes/themes.ipynb)

[One drawing in every built-in theme](https://github.com/wzjoriv/svgwriter/blob/main/examples/18_themes/themes.ipynb)

| | | |
|:---:|:---:|:---:|
| [![Shapes, gradients, text](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/basic_shapes.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/01_first_drawing/first_drawing.ipynb)<br>[Shapes, gradients, text](https://github.com/wzjoriv/svgwriter/blob/main/examples/01_first_drawing/first_drawing.ipynb) | [![Transforms](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/transforms.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/02_transforms/transforms.ipynb)<br>[Transforms](https://github.com/wzjoriv/svgwriter/blob/main/examples/02_transforms/transforms.ipynb) | [![Boolean operations](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/boolean_ops.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/05_booleans/booleans.ipynb)<br>[Boolean operations](https://github.com/wzjoriv/svgwriter/blob/main/examples/05_booleans/booleans.ipynb) |
| [![Typography](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/typography.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/07_typography/typography.ipynb)<br>[Typography](https://github.com/wzjoriv/svgwriter/blob/main/examples/07_typography/typography.ipynb) | [![Filter effects](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/filter_effects.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/09_filters/filters.ipynb)<br>[Filter effects](https://github.com/wzjoriv/svgwriter/blob/main/examples/09_filters/filters.ipynb) | [![Gradients, patterns, masks and clips](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/paint.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/08_paint/paint.ipynb)<br>[Gradients, patterns, masks and clips](https://github.com/wzjoriv/svgwriter/blob/main/examples/08_paint/paint.ipynb) |
| [![Paths and markers](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/paths_and_markers.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/04_paths/paths.ipynb)<br>[Paths and markers](https://github.com/wzjoriv/svgwriter/blob/main/examples/04_paths/paths.ipynb) | [![LaTeX math](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/math.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/13_math_and_diagrams/math_and_diagrams.ipynb)<br>[LaTeX math](https://github.com/wzjoriv/svgwriter/blob/main/examples/13_math_and_diagrams/math_and_diagrams.ipynb) | [![Mermaid flowchart](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/flowchart.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/13_math_and_diagrams/math_and_diagrams.ipynb)<br>[Mermaid flowchart](https://github.com/wzjoriv/svgwriter/blob/main/examples/13_math_and_diagrams/math_and_diagrams.ipynb) |
| [![Animation presets](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/animation.gif)](https://github.com/wzjoriv/svgwriter/blob/main/examples/15_animation/animation.ipynb)<br>[Animation presets](https://github.com/wzjoriv/svgwriter/blob/main/examples/15_animation/animation.ipynb) | [![Scenes](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/scenes.gif)](https://github.com/wzjoriv/svgwriter/blob/main/examples/16_scenes/scenes.ipynb)<br>[Scenes](https://github.com/wzjoriv/svgwriter/blob/main/examples/16_scenes/scenes.ipynb) | [![PowerPoint with an editable equation](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/powerpoint.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/21_powerpoint/powerpoint.ipynb)<br>[PowerPoint with an editable equation](https://github.com/wzjoriv/svgwriter/blob/main/examples/21_powerpoint/powerpoint.ipynb) |
| [![Effects that keep text as text](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/effects.gif)](https://github.com/wzjoriv/svgwriter/blob/main/examples/25_effects/effects.ipynb)<br>[Effects that keep text as text](https://github.com/wzjoriv/svgwriter/blob/main/examples/24_presets/presets.ipynb) | [![Filters](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/filter_catalogue.png)](https://github.com/wzjoriv/svgwriter/blob/main/examples/24_presets/presets.ipynb)<br>[Filters](https://github.com/wzjoriv/svgwriter/blob/main/examples/24_presets/presets.ipynb) | [![Gooey blobs](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/examples/goo.gif)](https://github.com/wzjoriv/svgwriter/blob/main/examples/25_effects/effects.ipynb)<br>[Gooey blobs](https://github.com/wzjoriv/svgwriter/blob/main/examples/25_effects/effects.ipynb) |

Regenerate the pictures and the demo tiles (PNG, and the animations as GIF) with `python scripts/dev.py svgwriter gallery`.

## Contributing

Development setup, commands and conventions are in the [contributing guide](https://wzjoriv.github.io/svgwriter/dev/contributing.html).

MIT licensed.
