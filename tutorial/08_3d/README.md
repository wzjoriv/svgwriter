# Module 8: 3D

After this module you can:

- build a 3D world of shapes and materials and render it as vector SVG
- choose a camera, from a wide lens to an isometric view, and put flat labels on things in the world
- line things up in 3D with stacks, grids and arcs
- turn a camera around a scene and save it as a GIF

| # | Lesson | You will build |
|--:|---|---|
| 8.1 | [Your first 3D scene](01_first_scene/) | A still life of a table with a ball and a block, framed on a card |
| 8.2 | [Cameras, materials and labels](02_cameras_and_labels/) | A tiny town through three cameras, and an isometric map with labels on its houses |
| 8.3 | [Layout in 3D](03_layout_3d/) | A pile and a shelf of books, a 3D bar chart of a month of running and a hand of cards |
| 8.4 | [Project: podium](04_project_podium/) | A science fair podium with medals and names, circled by the camera |

**Needs:** `pip install "pysvgwriter[3d]"`. Builds on the modules before it; the project uses scenes from
module 7. The [Solar System lesson](https://github.com/wzjoriv/svgwriter/tree/main/demos/solar-system-lesson)
demo shows 3D planets in a full classroom deck.

Next module: [9 Interactivity](../09_interactivity/).

Each lesson folder holds a script, a notebook of the same name and its sample files. Run a script from its folder, for example `python first_scene.py`.
