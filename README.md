# vecscript

[![Tests](https://github.com/wzjoriv/vecscript/actions/workflows/ci.yml/badge.svg)](https://github.com/wzjoriv/vecscript/actions/workflows/ci.yml)
[![Docs](https://github.com/wzjoriv/vecscript/actions/workflows/docs.yml/badge.svg)](https://wzjoriv.github.io/vecscript)
[![PyPI](https://img.shields.io/pypi/v/vecscript)](https://pypi.org/project/vecscript/)
[![Python](https://img.shields.io/pypi/pyversions/vecscript)](https://pypi.org/project/vecscript/)
[![CPython 3.10-3.15](https://img.shields.io/badge/CPython-3.10%E2%80%933.15-blue)](https://github.com/wzjoriv/vecscript/actions/workflows/ci.yml)
[![Linux · Windows · macOS](https://img.shields.io/badge/OS-Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-blue)](https://github.com/wzjoriv/vecscript/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/wzjoriv/vecscript/blob/main/LICENSE)

Build, edit and render vector graphics in Python with a complete SVG 1.1 object model. Shapes move,
rotate and scale through one transform; geometry has boolean operations and measurement; text, images
and colors are first-class (numpy-backed); documents render with skia and export to PNG, PDF, TikZ, DXF
and more.

## Quick start

`pip install vecscript` (Python 3.10+; brings skia-python, numpy, uharfbuzz and tomlkit; `pip install "vecscript[full]"` adds every optional feature), then draw a badge:

```python
import vecscript as vs

doc = vs.Document()                                    # sized to its content when saved or shown
doc.rect(width=160, height=60, rx=12, fill=vs.LinearGradient.horizontal("gold", "tomato"))
doc.circle(30, 30, 18, fill=(1, 1, 1, 0.8))             # colors: names, CSS, or 0-1 tuples (alpha too)
doc += vs.paths.star(0, 0, 10, tips=5, fill="navy").place(30, 30).rotate(15)
title = doc.text("vecscript", x=104, y=35, font_size=15.3, text_anchor="middle")
title[3:].fill = "navy"                                  # style a character range

doc.save("badge.svg")                                    # also .png .pdf .pptx .tex ...
```

<img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/readme.png" alt="The badge drawn by the code above" width="320">

## Move and place shapes

Shapes keep the numbers you give them. Moving, rotating and scaling add up in one transform, and shapes snap
together by their edges and points.

```python
import vecscript as vs

doc = vs.Document()
card = doc.rect(width=120, height=60, rx=8, fill="lavender")
dot = doc.circle(6, fill="tomato")
dot.center = card.center_left                 # points: center, top_left, center_right, ...

label = doc.text("Hello")
label.top = card.bottom + 8                   # edges: top, bottom, left, right
label.left = card.left

doc.line(card.center_right, (160, 30), marker_end="arrow")
doc += vs.paths.star(140, 80, 10).rotate(15)  # moves, rotations and scales add up
ring = doc.add(vs.circle(14, fill="goldenrod") - vs.circle(8))  # combine shapes with | & - ^
ring.center = (190, 30)
```

<img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/placement.png" alt="A card with a dot on its left edge, a label under it, an arrow, a star and a ring" width="320">

## Demos

[`demos/`](https://wzjoriv.github.io/vecscript/stable/demos.html) holds complete design projects, each an ordinary `vecscript new` project that uses several features together; open one and run `vecscript preview`, or open the notebook in its folder to see it step by step with pictures and live controls (see the [demos page](https://wzjoriv.github.io/vecscript/stable/demos.html)).

| | | | |
|:---:|:---:|:---:|:---:|
| <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/animal-card"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/animal-card.gif" alt="Animal card" width="200"></a><br>[Animal card](https://github.com/wzjoriv/vecscript/tree/main/demos/animal-card) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/keyboard-kit"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/keyboard-kit.png" alt="Keyboard kit" width="200"></a><br>[Keyboard kit](https://github.com/wzjoriv/vecscript/tree/main/demos/keyboard-kit) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/game-title-screen"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/game-title-screen.gif" alt="Game title screen" width="200"></a><br>[Game title screen](https://github.com/wzjoriv/vecscript/tree/main/demos/game-title-screen) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/solar-system-lesson"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/solar-system-lesson.gif" alt="Solar System lesson" width="200"></a><br>[Solar System lesson](https://github.com/wzjoriv/vecscript/tree/main/demos/solar-system-lesson) |
| <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/hero-banner"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/hero-banner.gif" alt="Hero banner" width="200"></a><br>[Hero banner](https://github.com/wzjoriv/vecscript/tree/main/demos/hero-banner) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/beach-cleanup-poster"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/beach-cleanup-poster.png" alt="Beach clean-up poster" width="200"></a><br>[Beach clean-up poster](https://github.com/wzjoriv/vecscript/tree/main/demos/beach-cleanup-poster) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/weather-app"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/weather-app.gif" alt="Weather app" width="200"></a><br>[Weather app](https://github.com/wzjoriv/vecscript/tree/main/demos/weather-app) | <a href="https://github.com/wzjoriv/vecscript/tree/main/demos/sticker-pack"><img src="https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/demos/sticker-pack.png" alt="Sticker pack" width="200"></a><br>[Sticker pack](https://github.com/wzjoriv/vecscript/tree/main/demos/sticker-pack) |

## Feature overview

| Area | What you get |
| --- | --- |
| Drawing | Every SVG 1.1 element as a class, edges as attributes (`a.top = b.bottom + 4`), booleans (`a - b`), fluent paths ([Documents](https://wzjoriv.github.io/vecscript/stable/guides/documents.html), [Geometry](https://wzjoriv.github.io/vecscript/stable/guides/geometry.html), [Paths](https://wzjoriv.github.io/vecscript/stable/guides/paths.html)) |
| Text | `text[4:9]` styles characters while staying real text; outlines, custom and icon fonts ([Text](https://wzjoriv.github.io/vecscript/stable/guides/text.html)) |
| Style | Colors by name with OKLCH mixing, themes with light and dark sides, patterns, gradients, filters and effects (`el.effect("neon")`) ([Colors](https://wzjoriv.github.io/vecscript/stable/guides/colors-and-images.html), [Themes](https://wzjoriv.github.io/vecscript/stable/guides/themes.html), [Presets](https://wzjoriv.github.io/vecscript/stable/guides/presets.html), [Filters](https://wzjoriv.github.io/vecscript/stable/guides/filters.html)) |
| Layout | `VStack`, `HStack` and `Grid` that size themselves, cards in one call, real units (`size="a4"`) ([Layout](https://wzjoriv.github.io/vecscript/stable/guides/layout.html)) |
| Components | Subclass any element, save, reopen and get your class back; the file stays plain SVG ([Components](https://wzjoriv.github.io/vecscript/stable/guides/components.html)) |
| Data graphics | Charts from lists, numpy or pandas; OpenStreetMap maps with routes (`vs.geo.place(...)`); LaTeX equations as outlines ([Charts](https://wzjoriv.github.io/vecscript/stable/guides/charts.html), [Maps](https://wzjoriv.github.io/vecscript/stable/guides/maps.html), [Equations](https://wzjoriv.github.io/vecscript/stable/guides/equations.html)) |
| Ready-made pieces | About 300 icons (`vs.icon("rain")`), phone and browser mockups, themed interface parts (`vs.ui.Button`) ([Icons](https://wzjoriv.github.io/vecscript/stable/guides/icons.html), [Mockups](https://wzjoriv.github.io/vecscript/stable/guides/mockups.html), [Interface](https://wzjoriv.github.io/vecscript/stable/guides/ui.html)) |
| Motion | Animations and scenes to SVG, GIF or video; sliders in a notebook with `vs.explore(fn)` ([Animation](https://wzjoriv.github.io/vecscript/stable/guides/animation.html), [Widgets](https://wzjoriv.github.io/vecscript/stable/guides/widgets.html)) |
| 3D | `vs.scene3d` meshes and cameras drawn as vector paths (`pip install "vecscript[3d]"`) ([3D](https://wzjoriv.github.io/vecscript/stable/guides/3d.html)) |
| Output and tools | 30+ formats (`doc.save("x.pdf")`, CMYK), `doc.show()` previews, clipboard, `vecscript new` projects ([Export](https://wzjoriv.github.io/vecscript/stable/guides/export.html), [Clipboard](https://wzjoriv.github.io/vecscript/stable/guides/clipboard.html), [Projects](https://wzjoriv.github.io/vecscript/stable/guides/projects.html)) |
| Extending | `vs.registry` adds formats, filters, themes and effects with a decorator ([Extending](https://wzjoriv.github.io/vecscript/stable/guides/extending/index.html)) |

The [documentation](https://wzjoriv.github.io/vecscript/stable/) has the full list.

## Tutorial

The [`tutorial/`](https://wzjoriv.github.io/vecscript/stable/tutorial/) is a course of twelve modules, from a first drawing to shapes, color, images, text, layout, animation, 3D, interactivity, export and data graphics, ending in a capstone, plus a short path for people in a hurry; each lesson is a runnable script with a Jupyter notebook next to it that shows the results as pictures (see the [index](https://wzjoriv.github.io/vecscript/stable/tutorial/), or read the course [on the docs site](https://wzjoriv.github.io/vecscript/stable/tutorial/index.html)).

| | | | |
|:---:|:---:|:---:|:---:|
| [![Shapes, gradients, text](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/basic_shapes.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/01_basics/01_first_drawing/)<br>[Shapes, gradients, text](https://wzjoriv.github.io/vecscript/stable/tutorial/01_basics/01_first_drawing/) | [![Paths and markers](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/paths_and_markers.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/02_shapes_and_paths/01_paths/)<br>[Paths and markers](https://wzjoriv.github.io/vecscript/stable/tutorial/02_shapes_and_paths/01_paths/) | [![Every built-in theme](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/themes.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/03_color_and_style/04_themes/)<br>[Every built-in theme](https://wzjoriv.github.io/vecscript/stable/tutorial/03_color_and_style/04_themes/) | [![Goo and other effects](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/goo.gif)](https://wzjoriv.github.io/vecscript/stable/tutorial/04_images_and_effects/07_effects/)<br>[Goo and other effects](https://wzjoriv.github.io/vecscript/stable/tutorial/04_images_and_effects/07_effects/) |
| [![Typography](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/typography.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/05_text/01_typography/)<br>[Typography](https://wzjoriv.github.io/vecscript/stable/tutorial/05_text/01_typography/) | [![Layout that resizes itself](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/layout.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/06_layout/01_layout/)<br>[Layout that resizes itself](https://wzjoriv.github.io/vecscript/stable/tutorial/06_layout/01_layout/) | [![Animation presets](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/animation.gif)](https://wzjoriv.github.io/vecscript/stable/tutorial/07_motion/01_animation/)<br>[Animation presets](https://wzjoriv.github.io/vecscript/stable/tutorial/07_motion/01_animation/) | [![A 3D podium](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/podium_3d.gif)](https://wzjoriv.github.io/vecscript/stable/tutorial/08_3d/04_project_podium/)<br>[A 3D podium](https://wzjoriv.github.io/vecscript/stable/tutorial/08_3d/04_project_podium/) |
| [![Live widgets and sweeps](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/widgets.gif)](https://wzjoriv.github.io/vecscript/stable/tutorial/09_interactivity/03_widgets/)<br>[Live widgets and sweeps](https://wzjoriv.github.io/vecscript/stable/tutorial/09_interactivity/03_widgets/) | [![PowerPoint with an editable equation](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/powerpoint.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/10_export_and_interop/03_powerpoint/)<br>[PowerPoint with an editable equation](https://wzjoriv.github.io/vecscript/stable/tutorial/10_export_and_interop/03_powerpoint/) | [![Charts](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/chart_dashboard.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/11_data_graphics/02_charts/)<br>[Charts](https://wzjoriv.github.io/vecscript/stable/tutorial/11_data_graphics/02_charts/) | [![One logo, every app icon](https://raw.githubusercontent.com/wzjoriv/vecscript/main/docs/_static/tutorial/logo.png)](https://wzjoriv.github.io/vecscript/stable/tutorial/12_capstone/02_logo/)<br>[One logo, every app icon](https://wzjoriv.github.io/vecscript/stable/tutorial/12_capstone/02_logo/) |

## Formats

Formats are found by name or file extension: `doc.save("figure.pdf")`, `vs.Document.open("figure.pdf")`,
`doc.export("eps")` for bytes.

- **Both ways:** SVG, SVGZ, PNG, JPEG, WebP, BMP, GIF, APNG, ICO, ICNS, PDF, EPS, TikZ, DXF, HPGL, G-code, Excalidraw, draw.io, GeoJSON, WKT, HTML, PowerPoint, Word and video frames.
- **Out only:** Excel and EMF.
- **In only:** Markdown, plain text, Graphviz DOT, Mermaid, PlantUML, D2 and LaTeX math (`vs.latex(...)`).

```python
doc.save("figure.pdf")                         # vector PDF
doc.save("figure.tex", standalone=True)        # TikZ picture
doc.save("icon.ico", sizes=(16, 32, 48), padding=4)
doc.save("sketch.excalidraw")                  # write one, then read it back
vs.Document.open("sketch.excalidraw").save("sketch.svg")
doc.save("flow.drawio")                        # editable draw.io cells, connectors glued to shapes
```

What each format keeps and its options are in the [Export and import guide](https://wzjoriv.github.io/vecscript/stable/guides/export.html). Office output needs `pip install "vecscript[office]"`.

## Learn more

[Documentation](https://wzjoriv.github.io/vecscript) · [Guides](https://wzjoriv.github.io/vecscript/stable/guides/documents.html) · [Contributing](https://wzjoriv.github.io/vecscript/stable/contributing.html) · [MIT license](https://github.com/wzjoriv/vecscript/blob/main/LICENSE)

The package bundles a subset of the DejaVu Sans font under its own [license](https://github.com/wzjoriv/vecscript/blob/main/vecscript/_internal/_typography/fonts/LICENSE_DEJAVU).
