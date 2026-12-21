# Command line

`svgwriter` (also `python -m svgwriter`) is a [click](https://click.palletsprojects.com) group. `svgwriter --help`
lists the commands, `svgwriter COMMAND --help` the options of one, and `svgwriter --version` prints the
version. Errors are one line on stderr; the exit status is 0 on success, 1 when a command fails (no scene,
ffmpeg missing) and 2 for a usage error, an unreadable file or an invalid project. Options that write a file
take `-o FILE`; without it the SVG goes to stdout.

| Command | What it does |
|---|---|
| [`new`](#new) | Start a design project from a preset |
| [`build`](#build) | Write a project's outputs |
| [`preview`](#preview) | Serve a live page of a project |
| [`presets`](#presets) | List project presets |
| [`animate`](#animate) | Render scenes to video, GIF or frames |
| [`render`](#render) | Rasterize scenes or an SVG file to PNG |
| [`draw`](#draw) | Write a registered shape as SVG |
| [`outline`](#outline) | Write text as glyph outlines |
| [`format`](#format) | Parse a file and write it back out |
| [`info`](#info) | Count the elements of a file |
| [`shapes`, `sizes`, `elements`](#shapes-sizes-elements) | List shapes, page sizes and element classes |
| [`doctor`](#svgwriter-doctor) | Show what works on this machine and how to add what is missing |

## Projects

See {doc}`../guides/projects` for what a project holds.

### `new`

`svgwriter new [NAME] [OPTIONS]` creates the folder `NAME` from a preset. Without `--preset`, a terminal
asks for the preset, then the drawing file, theme and size, with arrow keys when `pysvgwriter[cli]` is
installed and a numbered menu otherwise. With `--preset`, or outside a terminal, every unset choice takes the
preset's own.

| Option | Does |
|---|---|
| `--preset P` | the starter project (`svgwriter presets` lists them) |
| `--notebook` / `--script` | write `main.ipynb` instead of `main.py`, or the script (default) |
| `--theme T` | the built-in theme `theme.toml` extends |
| `--size S` | a size name or `WIDTH,HEIGHT` written to `svgwriter.toml` |

```console
$ svgwriter new book-club --preset social --theme dark
```

### `build`

`svgwriter build [OPTIONS]` writes the project's outputs into its output folder: every format in
`[outputs] formats`, or only the ones given.

| Option | Does |
|---|---|
| `-f`, `--format F` | only this format; repeat for more |
| `--path DIR` | the project folder, or one inside it (default: the current folder) |

```console
$ svgwriter build -f png -f pdf --path book-club
```

### `preview`

`svgwriter preview [OPTIONS]` serves a local page that redraws as the controls move and the project's
files change.

| Option | Does |
|---|---|
| `--port N` | the local port (default: `[preview] port`, 8000) |
| `--open` / `--no-open` | open the page in a browser (default: `[preview] open`, yes) |
| `--path DIR` | the project folder, or one inside it (default: the current folder) |

```console
$ svgwriter preview --port 8010 --no-open
```

### `presets`

`svgwriter presets` lists the project presets with what each makes (`svg.Project.presets.list()`).

```console
$ svgwriter presets
blank        A canvas with a title component and a project animation; SVG and PNG
poster       An A4 page in millimeters with a bar chart from a CSV file; PDF, SVG and PNG
...
```

## Scenes

`SCENE` is a scene file (`.py`), `file.py:Name`, `package.module:Name`, or an `.svg` file; `NAMES` picks
the `svg.video.Scene` subclasses to render (default: all of them). See {doc}`../guides/scenes-and-video`.

### `animate`

`svgwriter animate SCENE [NAMES ...] [OPTIONS]` renders each scene frame by frame and encodes it with
ffmpeg to `<Name>.<format>`.

| Option | Does |
|---|---|
| `-o`, `--output FILE` | the output file for a single scene; its extension picks the format |
| `--format F` | the extension of the `<Name>.<format>` files (default: `mp4`; `png` writes numbered frames) |
| `--list` | print the scene names and exit |
| `--fps N` | frames per second (default: the scene's, 30 unless set) |
| `--duration S` | seconds (default: the scene's duration or the SMIL animation length) |
| `--renderer R` | a registered renderer name (`raster`) or `module:function` (default: the scene's) |
| `--ffmpeg PATH` | the ffmpeg executable (default: found on `PATH`) |

```console
$ svgwriter animate scenes.py Orbit --format gif --fps 24
```

### `render`

`svgwriter render SCENE [NAMES ...] [OPTIONS]` draws one moment of each scene, or an SVG file, as PNG.

| Option | Does |
|---|---|
| `-o`, `--output FILE` | the output file for a single scene (default: `<Name>.png`) |
| `--at SECONDS` | the moment to render (default: 0) |
| `--scale S` | pixels per user unit (default: 1) |
| `--background C` | the background color (default: transparent) |

```console
$ svgwriter render badge.svg --scale 3 --background white -o badge.png
```

## Files

`draw`, `outline` and `format` share `--compact` (single-line output, shortest path data) and
`--precision N` (significant digits of numbers, default 4).

### `draw`

`svgwriter draw SHAPE [OPTIONS]` writes a registered shape (a name from `svgwriter shapes`) as SVG.

| Option | Does |
|---|---|
| `--size N` | the canvas size (default: 200) |
| `--fill C`, `--stroke C` | the fill (default: steelblue) and stroke colors |
| `-o`, `--output FILE` | write here instead of stdout |

```console
$ svgwriter draw star --fill gold --stroke black -o star.svg
```

### `outline`

`svgwriter outline TEXT [OPTIONS]` writes text as glyph outlines, paths that need no font to display.

| Option | Does |
|---|---|
| `--font F` | the font family (default: `sans-serif`) |
| `--size N` | the font size (default: 48) |
| `--fill C` | the fill color (default: black) |
| `-o`, `--output FILE` | write here instead of stdout |

```console
$ svgwriter outline "Hello" --font serif --size 64 -o hello.svg
```

### `format`

`svgwriter format INPUT [OPTIONS]` parses a file and writes it back out, tidied.

```console
$ svgwriter format drawing.svg --compact --precision 3 -o drawing.min.svg
```

### `info`

`svgwriter info INPUT` counts the elements of a file, by tag.

```console
$ svgwriter info drawing.svg
```

### `shapes`, `sizes`, `elements`

`svgwriter shapes` lists the registered shapes (`svg.registry.shape.list()`), `svgwriter sizes` the named
page sizes with their dimensions (`svg.sizes`) and `svgwriter elements` the supported SVG elements by
category. Shapes and sizes you register, or that an installed extension adds, are listed too; see
{doc}`registries`.

```console
$ svgwriter sizes
a0                   841mm x 1189mm
a1                   594mm x 841mm
...
```

## `svgwriter doctor`

`svgwriter doctor` checks the optional libraries (skia, harfbuzz, lcms2, fontTools, ipywidgets,
matplotlib, ...) and external programs (ffmpeg, LaTeX with dvisvgm, the Mermaid CLI, Graphviz, PlantUML,
D2, Inkscape, and the Linux clipboard programs `wl-clipboard` and `xclip`), and prints one line for each:
its version when present, otherwise what it is for and the command that installs it on this OS and Linux
distribution (`apt`, `dnf`, `pacman`, `zypper`, `apk`, `nix`, `brew` or `winget`; derivatives such as Linux
Mint, Rocky or Manjaro are read from `ID_LIKE`). Root needs no `sudo`, so the hints leave it out there. The last line counts the installed font families and names what `sans-serif`, `serif`,
`monospace` and emoji resolve to; on Linux with few fonts or no emoji font it adds the distribution's
font packages.

```console
$ svgwriter doctor
svgwriter 2.4.0 on Python 3.13.3, Windows 11 (windows, winget)
  ok   skia         144.1
  ok   harfbuzz     0.57.0
  ...
  --   graphviz     missing (Graphviz DOT diagrams): winget install Graphviz.Graphviz
fonts: 326 families; sans-serif -> Arial, serif -> Times New Roman, monospace -> Consolas, emoji -> Segoe UI Emoji
```

`--json` prints the same report as JSON (`python`, `system`, `system_packages`, `capabilities`,
`fonts`). From Python, `svg.capabilities()` returns the capability part as a read-only mapping of name
to a record with `available`, `version`, `path`, `purpose` and `hint`; it is checked once and cached
(`svg.capabilities(refresh=True)` checks again).

Each program can also be named by an environment variable, `SVGWRITER_<NAME>` (`SVGWRITER_FFMPEG`,
`SVGWRITER_DOT`, `SVGWRITER_MMDC`, `SVGWRITER_LATEX`, `SVGWRITER_DVISVGM`, ...), which wins over `PATH`.

```{eval-rst}
.. autodata:: svgwriter.tools.cli.app
   :no-value:
.. autofunction:: svgwriter.tools.cli.main
.. autofunction:: svgwriter.capabilities
```
