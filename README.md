# svgwriter

[![Tests](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml/badge.svg)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![Docs](https://github.com/wzjoriv/svgwriter/actions/workflows/docs.yml/badge.svg)](https://wzjoriv.github.io/svgwriter)
[![PyPI](https://img.shields.io/pypi/v/pysvgwriter)](https://pypi.org/project/pysvgwriter/)
[![Python](https://img.shields.io/pypi/pyversions/pysvgwriter)](https://pypi.org/project/pysvgwriter/)
[![CPython 3.10-3.15](https://img.shields.io/badge/CPython-3.10%E2%80%933.15-blue)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![Linux · Windows · macOS](https://img.shields.io/badge/OS-Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-blue)](https://github.com/wzjoriv/svgwriter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/wzjoriv/svgwriter/blob/main/LICENSE)

Build, edit and render vector graphics in Python with a complete SVG 1.1 object model. Shapes move,
rotate and scale through one transform; geometry has boolean operations and measurement; text, images
and colors are first-class (numpy-backed); documents render with skia and export to PNG, PDF, TikZ, DXF
and more.

## Quick start

`pip install pysvgwriter` (Python 3.10+; brings skia-python, numpy, uharfbuzz and tomlkit), then draw a badge:

```python
import svgwriter as svg

doc = svg.Document()                                    # sized to its content when saved or shown
doc.rect(width=160, height=60, rx=12, fill=svg.LinearGradient.horizontal("gold", "tomato"))
doc.circle(30, 30, 18, fill=(1, 1, 1, 0.8))             # colors: names, CSS, or 0-1 tuples (alpha too)
doc += svg.paths.star(0, 0, 10, tips=5, fill="navy").place(30, 30).rotate(15)
title = doc.text("svgwriter", x=104, y=35, font_size=15.3, text_anchor="middle")
title[3:].fill = "navy"                                  # style a character range

doc.save("badge.svg")                                    # also .png .pdf .pptx .tex ...
```

<img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/readme.png" alt="The badge drawn by the code above" width="320">

## Move and place shapes

Shapes keep the numbers you give them. Moving, rotating and scaling add up in one transform, and shapes snap
together by their edges and points.

```python
import svgwriter as svg

doc = svg.Document()
card = doc.rect(width=120, height=60, rx=8, fill="lavender")
dot = doc.circle(6, fill="tomato")
dot.center = card.center_left                 # points: center, top_left, center_right, ...

label = doc.text("Hello")
label.top = card.bottom + 8                   # edges: top, bottom, left, right
label.left = card.left

doc.line(card.center_right, (160, 30), marker_end="arrow")
doc += svg.paths.star(140, 80, 10).rotate(15)  # moves, rotations and scales add up
ring = doc.add(svg.circle(14, fill="goldenrod") - svg.circle(8))  # combine shapes with | & - ^
ring.center = (190, 30)
```

<img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/placement.png" alt="A card with a dot on its left edge, a label under it, an arrow, a star and a ring" width="320">

## Demos

[`demos/`](https://wzjoriv.github.io/svgwriter/stable/demos.html) holds complete design projects, each an ordinary `svgwriter new` project that uses several features together; open one and run `svgwriter preview`, or open the notebook in its folder to see it step by step with pictures and live controls (see the [demos page](https://wzjoriv.github.io/svgwriter/stable/demos.html)).

| | | | |
|:---:|:---:|:---:|:---:|
| <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/animal-card"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/animal-card.gif" alt="Animal card" width="200"></a><br>[Animal card](https://github.com/wzjoriv/svgwriter/tree/main/demos/animal-card) | <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/keyboard-kit"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/keyboard-kit.png" alt="Keyboard kit" width="200"></a><br>[Keyboard kit](https://github.com/wzjoriv/svgwriter/tree/main/demos/keyboard-kit) | <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/game-title-screen"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/game-title-screen.gif" alt="Game title screen" width="200"></a><br>[Game title screen](https://github.com/wzjoriv/svgwriter/tree/main/demos/game-title-screen) | <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/solar-system-lesson"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/solar-system-lesson.gif" alt="Solar System lesson" width="200"></a><br>[Solar System lesson](https://github.com/wzjoriv/svgwriter/tree/main/demos/solar-system-lesson) |
| <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/hero-banner"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/hero-banner.gif" alt="Hero banner" width="200"></a><br>[Hero banner](https://github.com/wzjoriv/svgwriter/tree/main/demos/hero-banner) | <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/beach-cleanup-poster"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/beach-cleanup-poster.png" alt="Beach clean-up poster" width="200"></a><br>[Beach clean-up poster](https://github.com/wzjoriv/svgwriter/tree/main/demos/beach-cleanup-poster) | <a href="https://github.com/wzjoriv/svgwriter/tree/main/demos/weather-app"><img src="https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/demos/weather-app.gif" alt="Weather app" width="200"></a><br>[Weather app](https://github.com/wzjoriv/svgwriter/tree/main/demos/weather-app) |   |

## Feature overview

| Area | What you get |
| --- | --- |
| Elements | Every static SVG 1.1 element as a class (`svg.Circle` / `svg.circle`), attributes by Python name (`el.stroke_width`) ([Documents](https://wzjoriv.github.io/svgwriter/stable/guides/documents.html)) |
| Placement | One affine `el.matrix`; `translate`, `rotate`, `scale`, `place(x, y)`; edges and points as attributes (`a.top = b.bottom + 4`, `a.center = b.center`) that line up across moved and scaled groups; `el * 2`, `el @ 30` ([Geometry](https://wzjoriv.github.io/svgwriter/stable/guides/geometry.html)) |
| Booleans and paths | `a \| b`, `a & b`, `a - b`, `a ^ b` on shapes and text; fluent `svg.path()`, `roughen`, `dash`, `svg.paths.star()`, `length`, `contains` ([Paths](https://wzjoriv.github.io/svgwriter/stable/guides/paths.html)) |
| Text | `text[i]` and `text[a:b]` move or style characters while staying real text; `text.glyphs()` for outlines; custom and icon fonts ([Text](https://wzjoriv.github.io/svgwriter/stable/guides/text.html)) |
| Colors and images | 0-1 `Color` with alpha, every CSS color by name (`svg.colors.tomato`), OKLCH mixing, `Image(numpy_array)` in any color space (`space="oklch"`), Porter-Duff `a \| b`, `a.composite(b, "screen")`, `svg.types` for typed values ([Colors and images](https://wzjoriv.github.io/svgwriter/stable/guides/colors-and-images.html)) |
| Documents and layers | `doc["logo"]`, `doc.layers`, auto-size, `doc.add(fig)` for matplotlib, PIL or anything with `_repr_svg_`; `doc.to_object("pil")` out, `Document.from_object(x)` in ([Documents](https://wzjoriv.github.io/svgwriter/stable/guides/documents.html#python-objects)) |
| Layout and units | `VStack`, `HStack` and `Grid` that size themselves and hold figures or other documents, cards in one call (`padding=12, fill="white", corner_radius=10`), `el.fit(box)`; real units: `Document(size="a4")`, `svg.mm` ([Layout](https://wzjoriv.github.io/svgwriter/stable/guides/layout.html)) |
| Components | Subclass any element (`class Badge(svg.Group)`), save, open the file again and get your `Badge` back; the file stays plain SVG ([Components](https://wzjoriv.github.io/svgwriter/stable/guides/components.html)) |
| Charts | `svg.charts.Bar`, `Line`, `Area`, `Scatter`, `Histogram`, `Pie` and `Donut` from lists, dicts, numpy or pandas; real text, theme colors, `highlight=`, and `chart.data = new` redraws ([Charts](https://wzjoriv.github.io/svgwriter/stable/guides/charts.html)) |
| Equations | `svg.latex(r"e^{i\pi} + 1 = 0")`, MathML and AsciiMath as real outlines, with or without a TeX install ([Equations](https://wzjoriv.github.io/svgwriter/stable/guides/equations.html)) |
| 3D | `svg.scene3d`: meshes, cameras and materials drawn as vector paths with correct overlaps; saved files reopen as live views (`pip install "pysvgwriter[3d]"`) ([3D](https://wzjoriv.github.io/svgwriter/stable/guides/3d.html)) |
| Themes | `svg.Theme` palettes, sizes and role styles with `el.as_role("box")`; default, paper, dracula, sketch and more built in, each with a light and a dark side (`color_scheme="dark"`, or `"auto"` to follow the viewer); TOML theme files ([Themes](https://wzjoriv.github.io/svgwriter/stable/guides/themes.html)) |
| Presets | `svg.patterns.hatch()`, `svg.gradients.sunset()`, `svg.markers.arrow()` (or `marker_end="arrow"`), 44 filters (`el.filter = svg.filters.long_shadow()`, chain with `f >> g`) ([Presets](https://wzjoriv.github.io/svgwriter/stable/guides/presets.html)) |
| Icons | `svg.icon("rain")`: about 300 icons in 19 sets (interface, media, devices, travel, weather and more) on one 24-unit grid in the current color, with solid variants and named parts to animate ([Icons](https://wzjoriv.github.io/svgwriter/stable/guides/icons.html)) |
| Mockups | `svg.mockups.Phone(screen)` and `svg.mockups.Browser(page, address=, tabs=)` put a drawing in a phone or a browser window, fitted and clipped to the screen, themed and dark-ready ([Mockups](https://wzjoriv.github.io/svgwriter/stable/guides/mockups.html)) |
| Interface components | `svg.ui.Button("Save")`, `Badge`, `Toggle`, `ProgressBar`, `Table`, `Steps`, `Alert`, `Card` and more: themed, dark-ready pieces of a screen for mockups, dashboards and slides, redrawn when a value changes ([Interface components](https://wzjoriv.github.io/svgwriter/stable/guides/ui.html)) |
| Effects | `shape.effect("neon")`, `text[4:9].effect("fire")`: glass, sticker, neon, smoke and more; text stays text; animated for GIF and video ([Filters](https://wzjoriv.github.io/svgwriter/stable/guides/filters.html)) |
| Animation | SMIL and `el.animate` presets, `svg.video.Scene` rendered to SVG, GIF or video, letter-by-letter `stagger`, soft `wipe_in`/`wipe_out`, `svg.ops.interpolate(a, b, t)` morphs ([Animation](https://wzjoriv.github.io/svgwriter/stable/guides/animation.html)) |
| Widgets | `svg.explore(fn)` and `element.explore()` with sliders and toggles in a notebook or a browser tab, `svg.sweep(fn, hue=(0, 360))` bakes them into a GIF or MP4 ([Widgets](https://wzjoriv.github.io/svgwriter/stable/guides/widgets.html)) |
| Formats | `doc.save("x.pdf")` (CMYK with `icc=`), `Document.open("x.pptx")`: 30+ formats chosen by name or extension, with format detection ([Export](https://wzjoriv.github.io/svgwriter/stable/guides/export.html)) |
| Extending | `svg.registry.<kind>` adds formats, filters, themes, effects and converters with a decorator, or from a package ([Extending](https://wzjoriv.github.io/svgwriter/stable/guides/extending/index.html)) |
| Clipboard | `svg.clipboard.copy(doc)` puts a drawing on the system clipboard for other applications; `svg.clipboard.paste()` reads what they copied ([Clipboard](https://wzjoriv.github.io/svgwriter/stable/guides/clipboard.html)) |
| Previews | `doc.show()` shows a drawing now, inline in a notebook or in a live browser tab from a script; colors, themes, easings, filters and registries all display as pictures ([Documents](https://wzjoriv.github.io/svgwriter/stable/guides/documents.html#seeing-objects-in-notebooks)) |
| Projects | `svgwriter new my-poster --preset poster`, then `svgwriter build` and `svgwriter preview`; poster, slides, logo, icons, diagram and chart presets ([Projects](https://wzjoriv.github.io/svgwriter/stable/guides/projects.html)) |

## Tutorial

The [`tutorial/`](https://wzjoriv.github.io/svgwriter/stable/tutorial/) is a course of twelve modules, from a first drawing to shapes, color, images, text, layout, animation, 3D, interactivity, export and data graphics, ending in a capstone, plus a short path for people in a hurry; each lesson is a runnable script with a Jupyter notebook next to it that shows the results as pictures (see the [index](https://wzjoriv.github.io/svgwriter/stable/tutorial/), or read the course [on the docs site](https://wzjoriv.github.io/svgwriter/stable/tutorial/index.html)).

| | | | |
|:---:|:---:|:---:|:---:|
| [![Shapes, gradients, text](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/basic_shapes.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/01_basics/01_first_drawing/)<br>[Shapes, gradients, text](https://wzjoriv.github.io/svgwriter/stable/tutorial/01_basics/01_first_drawing/) | [![Transforms](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/transforms.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/01_basics/03_transforms/)<br>[Transforms](https://wzjoriv.github.io/svgwriter/stable/tutorial/01_basics/03_transforms/) | [![Every built-in theme](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/themes.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/03_color_and_style/04_themes/)<br>[Every built-in theme](https://wzjoriv.github.io/svgwriter/stable/tutorial/03_color_and_style/04_themes/) | [![Paths and markers](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/paths_and_markers.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/02_shapes_and_paths/01_paths/)<br>[Paths and markers](https://wzjoriv.github.io/svgwriter/stable/tutorial/02_shapes_and_paths/01_paths/) |
| [![Boolean operations](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/boolean_ops.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/02_shapes_and_paths/04_booleans/)<br>[Boolean operations](https://wzjoriv.github.io/svgwriter/stable/tutorial/02_shapes_and_paths/04_booleans/) | [![Typography](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/typography.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/01_typography/)<br>[Typography](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/01_typography/) | [![Fonts and icon fonts](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/fonts.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/04_making_fonts/)<br>[Fonts and icon fonts](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/04_making_fonts/) | [![Gradients, patterns, masks, clips](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/paint.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/03_color_and_style/01_paint/)<br>[Gradients, patterns, masks, clips](https://wzjoriv.github.io/svgwriter/stable/tutorial/03_color_and_style/01_paint/) |
| [![All 44 filters](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/filter_gallery.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/04_images_and_effects/06_presets/)<br>[All 44 filters](https://wzjoriv.github.io/svgwriter/stable/tutorial/04_images_and_effects/06_presets/) | [![Effects that keep text as text](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/effect_looks.gif)](https://wzjoriv.github.io/svgwriter/stable/tutorial/04_images_and_effects/07_effects/)<br>[Effects that keep text as text](https://wzjoriv.github.io/svgwriter/stable/tutorial/04_images_and_effects/07_effects/) | [![Animation presets](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/animation.gif)](https://wzjoriv.github.io/svgwriter/stable/tutorial/07_motion/01_animation/)<br>[Animation presets](https://wzjoriv.github.io/svgwriter/stable/tutorial/07_motion/01_animation/) | [![Scenes](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/scenes.gif)](https://wzjoriv.github.io/svgwriter/stable/tutorial/07_motion/03_scenes/)<br>[Scenes](https://wzjoriv.github.io/svgwriter/stable/tutorial/07_motion/03_scenes/) |
| [![Layout that resizes itself](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/layout.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/06_layout/01_layout/)<br>[Layout that resizes itself](https://wzjoriv.github.io/svgwriter/stable/tutorial/06_layout/01_layout/) | [![LaTeX math](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/math.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/05_math/)<br>[LaTeX math](https://wzjoriv.github.io/svgwriter/stable/tutorial/05_text/05_math/) | [![PowerPoint with an editable equation](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/powerpoint.png)](https://wzjoriv.github.io/svgwriter/stable/tutorial/10_export_and_interop/03_powerpoint/)<br>[PowerPoint with an editable equation](https://wzjoriv.github.io/svgwriter/stable/tutorial/10_export_and_interop/03_powerpoint/) | [![Live widgets and sweeps](https://raw.githubusercontent.com/wzjoriv/svgwriter/main/docs/_static/tutorial/widgets.gif)](https://wzjoriv.github.io/svgwriter/stable/tutorial/09_interactivity/03_widgets/)<br>[Live widgets and sweeps](https://wzjoriv.github.io/svgwriter/stable/tutorial/09_interactivity/03_widgets/) |

## Formats

Formats are found by name or file extension: `doc.save("figure.pdf")`, `svg.Document.open("figure.pdf")`,
`doc.export("eps")` for bytes.

- **Both ways:** SVG, SVGZ, PNG, JPEG, WebP, BMP, GIF, APNG, ICO, ICNS, PDF, EPS, TikZ, DXF, HPGL, G-code, Excalidraw, draw.io, GeoJSON, WKT, HTML, PowerPoint, Word and video frames.
- **Out only:** Excel and EMF.
- **In only:** Markdown, plain text, Graphviz DOT, Mermaid, PlantUML, D2 and LaTeX math (`svg.latex(...)`).

```python
doc.save("figure.pdf")                         # vector PDF
doc.save("figure.tex", standalone=True)        # TikZ picture
doc.save("icon.ico", sizes=(16, 32, 48), padding=4)
doc.save("sketch.excalidraw")                  # write one, then read it back
svg.Document.open("sketch.excalidraw").save("sketch.svg")
doc.save("flow.drawio")                        # editable draw.io cells, connectors glued to shapes
```

What each format keeps and its options are in the [Export and import guide](https://wzjoriv.github.io/svgwriter/stable/guides/export.html). Office output needs `pip install "pysvgwriter[office]"`.

## Learn more

[Documentation](https://wzjoriv.github.io/svgwriter) · [Guides](https://wzjoriv.github.io/svgwriter/stable/guides/documents.html) · [Contributing](https://wzjoriv.github.io/svgwriter/stable/contributing.html) · [MIT license](https://github.com/wzjoriv/svgwriter/blob/main/LICENSE)

The package bundles a subset of the DejaVu Sans font under its own [license](https://github.com/wzjoriv/svgwriter/blob/main/svgwriter/_internal/_typography/fonts/LICENSE_DEJAVU).
