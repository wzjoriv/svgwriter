# Installation

::::{tab-set}
:sync-group: installer
:::{tab-item} pip
:sync: pip

```console
$ pip install pysvgwriter
```
:::
:::{tab-item} uv
:sync: uv

```console
$ uv add pysvgwriter
```
:::
::::

`uv add` adds svgwriter to a uv project; outside a project, use `uv pip install pysvgwriter`.

The package installs as `pysvgwriter` and imports as `svgwriter`:

```python
import svgwriter as svg
```

svgwriter needs Python 3.10 or newer; everything else it needs installs with it. (The core
dependencies are skia-python for drawing and text (everywhere but the browser, see [Pyodide](#pyodide-in-the-browser)), numpy, uharfbuzz for text shaping, tomlkit, click and
python-lcms2 for color profiles.)
Nothing else is needed at runtime.

Optional extras add libraries for one area each (`pip install "pysvgwriter[office]"`); {doc}`extras` has
the install commands and what works in the browser:

| Extra | Enables |
|---|---|
| `3d` | 3D worlds drawn as vector SVG, or as one picture by the raster renderer |
| `cli` | arrow-key prompts in `svgwriter new` |
| `clipboard` | `svg.clipboard` on macOS |
| `code` | syntax highlighting in code blocks |
| `fonts` | making and subsetting fonts, WOFF2, web fonts in `@font-face` |
| `geo` | maps from OpenStreetMap (osmnx, geopandas), map projections, contours, shapely geometries in and out |
| `graph` | networkx, igraph and rustworkx graphs |
| `math` | `svg.latex` without TeX |
| `notebook` | notebook projects |
| `office` | PowerPoint, Word and Excel files |
| `open3d` | the `"open3d"` 3D renderer: nearest faces by Open3D's ray casting |
| `opengl` | the `"opengl"` 3D renderer: the depth buffer on the graphics card |
| `plot` | matplotlib figures and mathtext, ziaplot plots |
| `video` | MP4, WebM, MOV and MKV video without the ffmpeg program (PyAV) |
| `widget` | notebook panels (`svg.explore`) |

To have every optional feature, install the `full` extra, which holds all of the above except the `opengl` and
`open3d` renderers (add those for your machine):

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

Optional external programs, found on `PATH` or through `SVGWRITER_<NAME>` (for example
`SVGWRITER_FFMPEG=/opt/ffmpeg/bin/ffmpeg`). Inkscape is also found in its standard install folder
(Program Files, `/Applications`, flatpak or snap) and Graphviz in Program Files when they are not on `PATH`:

- **ffmpeg** for {doc}`video export <../guides/scenes-and-video>`. Without it (or the `av` package, below),
  `to_video()` and saving as MP4, WebM or MOV raise `FFmpegNotFoundError` before doing any work; GIF, APNG
  and PNG frames have built-in encoders.
- **LaTeX** with **dvisvgm** for `svg.latex` with real TeX (otherwise Ziamath or matplotlib's mathtext).
- **Graphviz** (`dot`), the **Mermaid CLI** (`mmdc`), **PlantUML** and **D2** for diagram files.

Without the ffmpeg program, the `video` extra (`pip install "pysvgwriter[video]"`, PyAV) writes and reads MP4, WebM, MOV and MKV video in
Python; svgwriter uses it when ffmpeg is missing ([Choosing a video backend](../guides/scenes-and-video.md#choosing-a-video-backend)).

## The command line on its own

To use the `svgwriter` command without adding svgwriter to a Python environment, install it as a
standalone tool:

::::{tab-set}
:sync-group: installer
:::{tab-item} pipx
:sync: pip

```console
$ pipx install pysvgwriter
```
:::
:::{tab-item} uvx
:sync: uv

```console
$ uv tool install pysvgwriter
$ uvx --from pysvgwriter svgwriter doctor   # or run once without installing
```
:::
::::

## Check a machine

```console
$ svgwriter doctor
```

prints what is installed, what is missing and the command that adds each missing piece on this OS,
plus the installed font families and what `sans-serif`, `serif`, `monospace` and emoji resolve to
(see {doc}`../development/cli`). Every "needs X" error names the same command.

## Per operating system

svgwriter draws text with the system's fonts, so the fonts installed decide what `sans-serif`, emoji,
Devanagari, Arabic or CJK text looks like. Each generic family tries common faces in order (Arial,
Helvetica, Liberation Sans, Arimo, DejaVu Sans, Noto Sans for `sans-serif`), and characters a font
lacks fall back to any installed font that has them. For text that must look the same on every
system, use the bundled family, `font_family="DejaVu Sans"` (see
[the bundled font](../guides/text.md#the-bundled-font)).

::::::{tab-set}
:sync-group: os
:::::{tab-item} Windows
:sync: windows

Wheels need nothing else; Windows ships Arial, Times New Roman, Consolas, Segoe UI Emoji and fonts for
most scripts. Optional programs through winget:

```console
> winget install Gyan.FFmpeg
> winget install MiKTeX.MiKTeX
> winget install Graphviz.Graphviz
> winget install OpenJS.NodeJS   # then: npm install -g @mermaid-js/mermaid-cli
```
:::::
:::::{tab-item} macOS
:sync: macos

Wheels need nothing else; macOS ships Helvetica, Times, Menlo, Apple Color Emoji and fonts for most
scripts. Optional programs through Homebrew:

```console
$ brew install ffmpeg graphviz node
$ brew install --cask mactex-no-gui
$ npm install -g @mermaid-js/mermaid-cli
```
:::::
:::::{tab-item} Linux
:sync: linux

::::{dropdown} Debian and Ubuntu (apt)

skia needs EGL, GL and fontconfig; slim images have no fonts at all, so add a baseline:

```console
$ sudo apt install libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-color-emoji
$ sudo apt install ffmpeg graphviz texlive-latex-extra dvisvgm
```

`fonts-noto-core`, `fonts-noto-cjk` and `fonts-liberation2` add more scripts and metric-compatible
Arial and Times faces.
::::

::::{dropdown} Fedora, RHEL and derivatives (dnf)

```console
$ sudo dnf install mesa-libEGL mesa-libGL fontconfig dejavu-sans-fonts dejavu-serif-fonts dejavu-sans-mono-fonts google-noto-color-emoji-fonts
$ sudo dnf install ffmpeg-free graphviz texlive-scheme-basic texlive-standalone texlive-dvisvgm
```
::::

::::{dropdown} Arch Linux (pacman)

```console
$ sudo pacman -S libglvnd fontconfig ttf-dejavu noto-fonts-emoji
$ sudo pacman -S ffmpeg graphviz texlive-basic texlive-latexextra texlive-binextra
```
::::

::::{dropdown} openSUSE (zypper)

```console
$ sudo zypper install Mesa-libEGL1 Mesa-libGL1 fontconfig dejavu-fonts noto-coloremoji-fonts
$ sudo zypper install ffmpeg-7 graphviz texlive-latex texlive-standalone texlive-dvisvgm
```
::::
:::::
::::::

### Alpine and other musl distributions

Unsupported: skia-python ships no musllinux wheels, so svgwriter cannot be installed there until it
does. Use a glibc-based image (`debian:stable-slim`, `python:3.13-slim`).

### Pyodide (in the browser)

svgwriter runs in [Pyodide](https://pyodide.org/) 314 or newer, on a web page. Install it with micropip,
which brings its dependencies along (numpy from Pyodide, uharfbuzz and python-lcms2 as browser wheels):

```python
import micropip
await micropip.install("pysvgwriter")

import svgwriter as svg
```

skia-python has no browser build, so there svgwriter draws through
[CanvasKit](https://skia.org/docs/user/modules/canvaskit/), Skia compiled for the web. It is fetched from
jsDelivr (a few megabytes) the first time something is drawn into pixels, not on import; building and saving
SVG never needs it.

| In the browser | Works |
|---|---|
| Building documents, themes, layout and colors, saving SVG | yes |
| `rasterize()`, saving PNG, JPEG and WebP, filters, path operations | yes, through CanvasKit |
| Text: measuring, layout, drawing into pixels | yes, with the bundled font and fonts loaded with `await svg.fonts.fetch(url)` ({doc}`../guides/text`); there are no installed fonts |
| Video: MP4 and WebM | yes, with `await doc.save_async("clip.webm")`, through the browser's WebCodecs encoder |
| Video: GIF, APNG, numbered PNG frames, animated SVG | yes |
| `svg.clipboard.copy` | yes, from a click or key press (PNG, HTML, text, and SVG where the browser takes it) |
| `svg.clipboard.paste` | with `await svg.clipboard.paste_async()`; the browser may ask the user to allow it first ({doc}`../guides/clipboard`) |
| PDF export | no: save SVG, PNG or JPEG instead |
| External programs (ffmpeg, LaTeX, Graphviz, the Mermaid CLI, Inkscape), the `svgwriter` command | no |

A few steps wait for the page: fetching CanvasKit, encoding MP4 or WebM, and pasting. The asynchronous calls
(`await doc.save_async(...)`, `await svg.clipboard.paste_async()`) work in every browser; after the first
`save_async` of a picture, `rasterize()` and `save()` draw synchronously too. Code run with
`pyodide.runPythonAsync` in a browser with JavaScript Promise Integration (current Chrome and Edge) can also
use the synchronous calls for all of these, and CanvasKit is then fetched on the first drawing by itself.
Where neither holds, the error names the asynchronous call to use.

The clipboard needs a page served over HTTPS (or from `localhost`), and a Web Worker has none. To serve
CanvasKit yourself, load `canvaskit-wasm` 0.42.0 on the page and set `globalThis.CanvasKit` to what
`CanvasKitInit()` resolves to before drawing. {doc}`extras` marks the extras that need more than a browser
offers.

For a development install, see {doc}`../contributing`.
