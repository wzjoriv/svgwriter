# Optional extras

The core of svgwriter installs with everything it needs. Extras add the libraries for one area each;
install several at once with a comma, `"pysvgwriter[office,plot]"`. A feature whose extra is missing raises an
error naming the command that adds it, and `svgwriter doctor` lists what is installed ({doc}`installation`).

svgwriter runs in Pyodide, in the browser ({doc}`installation` says what works there and how to install it
with micropip). Extras marked **Not in Pyodide** need something the browser cannot provide.

- **full**: every extra below at once, for a machine that should have every feature, except the optional 3D
  renderers `opengl` and `open3d`, which you add for your machine (the built-in raster renderer needs neither).
  **Not in Pyodide**: it includes extras the browser cannot install; in Pyodide, add the extras you need one by one.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[full]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[full]"
  ```
  :::
  ::::


- **3d**: 3D worlds drawn as vector SVG, or as one raster picture for large scenes ({doc}`../guides/3d`), with numpy and pillow.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[3d]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[3d]"
  ```
  :::
  ::::

- **clipboard**: `svg.clipboard` on macOS, through pyobjc's Cocoa bindings ({doc}`../guides/clipboard`). Windows needs nothing extra, and Linux uses the `wl-clipboard` or `xclip` program; on those systems the extra installs nothing.
  In Pyodide the page's clipboard needs nothing extra: copy from a click or key press, and paste with
  `await svg.clipboard.paste_async()`, which the browser may ask the user to allow.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[clipboard]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[clipboard]"
  ```
  :::
  ::::

- **cli**: arrow-key prompts in `svgwriter new` (preset, script or notebook, theme, page size) through [questionary](https://questionary.readthedocs.io/). Without it, `svgwriter new` asks with a numbered menu.
  **Not in Pyodide**: no terminal.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[cli]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[cli]"
  ```
  :::
  ::::

- **code**: syntax highlighting for `svg.CodeBlock` and the editor mockup ({doc}`../guides/mockups`), through [Pygments](https://pygments.org/). Without it code is drawn plain, with a warning.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[code]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[code]"
  ```
  :::
  ::::

- **fonts**: making fonts from drawings and subsetting them ({doc}`../guides/fonts`) through fontTools, WOFF2 through brotli, and drawing documents whose `@font-face` rules embed WOFF or WOFF2 fonts (as D2 diagrams do).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[fonts]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[fonts]"
  ```
  :::
  ::::

- **geo**: maps ([Maps](../guides/maps.md)): `svg.geo.place("Heidelberg, Germany", dist=900)` fetches a town from
  OpenStreetMap through [osmnx](https://osmnx.readthedocs.io/), which also brings geopandas; projections between
  coordinate systems through [pyproj](https://pyproj4.github.io/pyproj/), contour lines through
  [contourpy](https://contourpy.readthedocs.io/), and `doc.to_object("shapely")` through
  [shapely](https://shapely.readthedocs.io/). GeoJSON, WKT and maps of lon / lat data in svgwriter's own local
  projection need nothing extra.
  **Not in Pyodide**: osmnx downloads through `requests`, which cannot open connections from a browser page;
  shapely, pyproj and contourpy have Pyodide builds, so maps of data you already have work there.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[geo]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[geo]"
  ```
  :::
  ::::

- **graph**: drawing networkx, python-igraph and rustworkx graphs (`doc.add(graph)`).
  **Not in Pyodide**: python-igraph and rustworkx have no Pyodide build; networkx graphs work.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[graph]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[graph]"
  ```
  :::
  ::::

- **math**: `svg.latex` without a TeX install, through ziamath.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[math]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[math]"
  ```
  :::
  ::::

- **notebook**: projects whose drawing is a notebook (`svgwriter new --notebook`), run through nbclient and ipykernel ({doc}`../guides/projects`).
  **Not in Pyodide**: it starts a kernel as a separate process.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[notebook]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[notebook]"
  ```
  :::
  ::::

- **office**: PowerPoint, Word and Excel files, read and write, through python-pptx, python-docx and openpyxl, with editable equations through latex2mathml ({doc}`../guides/diagrams`).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[office]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[office]"
  ```
  :::
  ::::

- **open3d**: the `"open3d"` renderer for 3D views (`View3D(renderer="open3d")`, {doc}`../guides/3d`): the raster
  renderer's picture with the nearest faces found by [Open3D](https://www.open3d.org/)'s ray casting, on the
  processor. A large download; the built-in raster renderer draws the same picture with numpy alone.
  **Not in Pyodide**: no Open3D build for the browser.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[open3d]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[open3d]"
  ```
  :::
  ::::

- **opengl**: the `"opengl"` renderer for 3D views (`View3D(renderer="opengl")`, {doc}`../guides/3d`): the raster
  renderer's picture with the depth buffer on the graphics card, through [ModernGL](https://moderngl.readthedocs.io/)
  and an offscreen OpenGL 3.3 context (a graphics driver, or EGL on a headless Linux machine).
  **Not in Pyodide**: no OpenGL in the browser's Python.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[opengl]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[opengl]"
  ```
  :::
  ::::

- **plot**: matplotlib figures as SVG (`doc.add(figure)`, `doc.draw_on(axes)`), matplotlib's mathtext for `svg.latex`, and [ziaplot](https://ziaplot.readthedocs.io/) plots as editable elements (`doc.add(plot)`).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[plot]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[plot]"
  ```
  :::
  ::::

- **video**: MP4, WebM, MOV and MKV video written and read in Python through [PyAV](https://pyav.basswood-io.com/), for machines without the ffmpeg program ({doc}`../guides/scenes-and-video`). With ffmpeg installed the extra is not needed.
  **Not in Pyodide**: PyAV has no build there.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[video]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[video]"
  ```
  :::
  ::::

- **widget**: {doc}`notebook panels <../guides/widgets>` (`svg.explore`) through ipywidgets. Controls, sweeps and the controls of `svgwriter preview` work without it.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "pysvgwriter[widget]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "pysvgwriter[widget]"
  ```
  :::
  ::::
