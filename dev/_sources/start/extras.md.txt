# Optional extras

The core of vecscript installs with everything it needs. Extras add the libraries for one area each;
install several at once with a comma, `"vecscript[office,plot]"`. A feature whose extra is missing raises an
error naming the command that adds it, and `vecscript doctor` lists what is installed ({doc}`installation`).

vecscript runs in Pyodide, in the browser ({doc}`installation` says what works there and how to install it
with micropip). Extras marked **Not in Pyodide** need something the browser cannot provide.

- **full**: every extra below at once, for a machine that should have every feature. **Not in Pyodide**: it includes extras the browser cannot install; in Pyodide, add the extras you need one by one.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[full]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[full]"
  ```
  :::
  ::::


- **3d**: 3D worlds drawn as vector SVG, or as one raster picture for large scenes ({doc}`../guides/3d`), with numpy
  and pillow, plus the two optional renderers: `"opengl"` (the depth buffer on the graphics card, through
  [ModernGL](https://moderngl.readthedocs.io/) and an offscreen OpenGL 3.3 context) and `"open3d"` (the nearest faces
  found by [Open3D](https://www.open3d.org/)'s ray casting). Open3D is a large download and installs only where it
  publishes packages: CPython 3.10 to 3.13 on Windows, Linux (x86-64 and ARM, glibc 2.35 or later) and Apple-silicon
  macOS; elsewhere `"open3d"` is simply not offered. **In Pyodide** only numpy and pillow install: the vector and
  raster renderers work, the other two do not.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[3d]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[3d]"
  ```
  :::
  ::::

- **clipboard**: `vs.clipboard` on macOS, through pyobjc's Cocoa bindings ({doc}`../guides/clipboard`). Windows needs nothing extra, and Linux uses the `wl-clipboard` or `xclip` program; on those systems the extra installs nothing.
  In Pyodide the page's clipboard needs nothing extra: copy from a click or key press, and paste with
  `await vs.clipboard.paste_async()`, which the browser may ask the user to allow.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[clipboard]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[clipboard]"
  ```
  :::
  ::::

- **cli**: arrow-key prompts in `vecscript new` (preset, script or notebook, theme, page size) through [questionary](https://questionary.readthedocs.io/). Without it, `vecscript new` asks with a numbered menu.
  **Not in Pyodide**: no terminal.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[cli]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[cli]"
  ```
  :::
  ::::

- **code**: syntax highlighting for `vs.CodeBlock` and the editor mockup ({doc}`../guides/mockups`), through [Pygments](https://pygments.org/). Without it code is drawn plain, with a warning.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[code]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[code]"
  ```
  :::
  ::::

- **fonts**: making fonts from drawings and subsetting them ({doc}`../guides/fonts`) through fontTools, WOFF2 through brotli, and drawing documents whose `@font-face` rules embed WOFF or WOFF2 fonts (as D2 diagrams do).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[fonts]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[fonts]"
  ```
  :::
  ::::

- **geo**: maps ([Maps](../guides/maps.md)): `vs.geo.place("Lawrence, Massachusetts", dist=400)` fetches a town from
  OpenStreetMap through [osmnx](https://osmnx.readthedocs.io/), which also brings geopandas; projections between
  coordinate systems through [pyproj](https://pyproj4.github.io/pyproj/), contour lines through
  [contourpy](https://contourpy.readthedocs.io/), and `doc.to_object("shapely")` through
  [shapely](https://shapely.readthedocs.io/). GeoJSON, WKT and maps of lon / lat data in vecscript's own local
  projection need nothing extra.
  **Not in Pyodide**: osmnx downloads through `requests`, which cannot open connections from a browser page;
  shapely, pyproj and contourpy have Pyodide builds, so maps of data you already have work there.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[geo]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[geo]"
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
  $ pip install "vecscript[graph]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[graph]"
  ```
  :::
  ::::

- **math**: `vs.latex` without a TeX install, through ziamath.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[math]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[math]"
  ```
  :::
  ::::

- **notebook**: projects whose drawing is a notebook (`vecscript new --notebook`), run through nbclient and ipykernel ({doc}`../guides/projects`).
  **Not in Pyodide**: it starts a kernel as a separate process.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[notebook]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[notebook]"
  ```
  :::
  ::::

- **office**: PowerPoint, Word and Excel files, read and write, through python-pptx, python-docx and openpyxl, with editable equations through latex2mathml ({doc}`../guides/diagrams`).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[office]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[office]"
  ```
  :::
  ::::

- **plot**: matplotlib figures as SVG (`doc.add(figure)`, `doc.draw_on(axes)`), matplotlib's mathtext for `vs.latex`, and [ziaplot](https://ziaplot.readthedocs.io/) plots as editable elements (`doc.add(plot)`).

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[plot]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[plot]"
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
  $ pip install "vecscript[video]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[video]"
  ```
  :::
  ::::

- **widget**: {doc}`notebook panels <../guides/widgets>` (`vs.explore`) through ipywidgets. Controls, sweeps and the controls of `vecscript preview` work without it.

  ::::{tab-set}
  :sync-group: installer
  :::{tab-item} pip
  :sync: pip

  ```console
  $ pip install "vecscript[widget]"
  ```
  :::
  :::{tab-item} uv
  :sync: uv

  ```console
  $ uv add "vecscript[widget]"
  ```
  :::
  ::::
