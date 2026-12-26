# Projects: a folder per design

A project is a folder for one design: the code that draws it, its theme, its assets and the files it
builds. `vecscript new` starts one from a preset, `vecscript build` writes every output, and
`vecscript preview` shows them on a live browser page that redraws as you move its controls or save a file.

```console
$ vecscript new my-poster --preset poster
$ cd my-poster
$ vecscript preview      # live page: redraws on every control change and save (Ctrl+C stops)
$ vecscript build        # writes every output listed in vecscript.toml into output/
$ vecscript presets      # the presets, one line each
```

`vecscript new --help` lists every preset with a line on what it starts. Without `--preset`, `vecscript new`
asks in a terminal. With the optional `cli` extra (`pip install "vecscript[cli]"`) it uses arrow-key
prompts for the preset (each with its description), script or notebook, theme, page size (common names or
a custom width and height) and the project name when `NAME` is left out; without it, a numbered menu picks
the preset. Naming the preset skips the other prompts too (every unset choice takes the preset's own), and
input that is not a terminal never prompts, so scripts stay non-interactive.

`--theme` names a built-in theme that `theme.toml` extends, and `--size` a size name or `WIDTH,HEIGHT`
(numbers or lengths such as `50cm,70cm`) written to `vecscript.toml`; both default to the preset's own.

::::{tab-set}
:sync-group: interface
:::{tab-item} Command line
:sync: cli

```console
$ vecscript new my-poster --preset poster --theme dracula --size a3
$ vecscript new my-deck --preset slides --notebook --size 1920,1080
```

:::
:::{tab-item} Python
:sync: python

```python
import vecscript as vs

project = vs.Project.new("my-poster", preset="poster", theme="dracula", size="a3")   # vecscript new my-poster --preset poster --theme dracula --size a3
print([path.name for path in project.build()])             # vecscript build
print([path.name for path in project.build(["png"])])      # vecscript build --format png
```
:::
::::

## Layout

Every preset lays its folder out the same way, so moving between projects (and the
[demos](https://github.com/wzjoriv/vecscript/tree/main/demos)) needs no relearning:

```text
my-poster/
├─ vecscript.toml      project settings: entry, size, theme, outputs
├─ main.py             the entry: arranges the pieces, nothing more
├─ theme.toml          palette, fonts and roles: the only place colors are written
├─ data.py             reads assets/data/ into named tuples (presets with data)
├─ components/         reusable pieces: functions that take options and return what they made
│  ├─ __init__.py
│  ├─ title_block.py
│  └─ bar_chart.py
├─ scenes/             one Scene per file on a shared base (slides, animation)
├─ animations/         animation presets of this project (@vs.registry.animation)
├─ assets/
│  ├─ fonts/           registered before every build
│  ├─ images/
│  └─ data/            csv, toml or json the drawing reads
├─ output/             build results (git-ignored)
├─ README.md           what the project is, its layout and its commands
└─ .gitignore
```

The presets follow a few habits worth keeping as a project grows:

- **Colors live in the theme.** Code names a role (`.as_role("accent")`, or a role of the project's
  own under `[roles.name]` in `theme.toml`); the theme decides what it looks like, so a new palette is a
  one-file change and `--theme` restyles a whole project.
- **The entry stays thin.** `build(doc)` receives an empty document with the project's size and theme
  already set and only arranges pieces; reading data and drawing parts happen elsewhere.
- **Components return handles.** A component takes options and returns what it made, a group or a small
  named tuple of the parts a caller may animate or restyle (`heading.subtitle.animate.fade_in()`,
  `chart.bars[0].as_role("accent")`), so nothing digs through `group.children[i]`.
- **Scenes share a base.** In a deck or a multi-scene animation, a base `Scene` in `scenes/base.py` draws
  what every scene shares (background, heading, frame) and each scene only draws its content.
- **Data stays data.** Numbers and words sit in `assets/data/` and a small module reads them, so editing a
  CSV or TOML file redraws the preview without touching code.

Builds run in the project folder with the project folder on `sys.path`, and modules the project imports
(`components`, `scenes`, `animations`) are imported fresh on every build: the preview always shows the
files as they are now.

`vs.Project.current()` is the project being built or previewed; outside a build it is the project around
the running script, else around the current folder. Its `asset(...)` gives the absolute path of a file in
`assets/`, so a component reads its data the same way under `vecscript build`, in a notebook and from
`python my-poster/main.py` run anywhere:

```python
import csv

import vecscript as vs

def read_rows():
    with vs.Project.current().asset("data/values.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))
```

A missing asset raises a `ProjectError` listing what its folder holds. `with project:` makes a project
current for a block, as a build does.

## vecscript.toml

```toml
[project]
name = "my-poster"          # output files are named after it; defaults to the folder name
entry = "main:build"        # module:object; also "main.ipynb:build"
size = "a4"                 # a size name (`vecscript sizes`) or [width, height], e.g. ["50cm", "70cm"]
theme = "theme.toml"        # a theme file in the project, or a built-in theme name such as "paper"
fonts = "assets/fonts"      # folder whose .ttf/.otf/.ttc files are registered
assets = "assets"           # folder that Project.asset() resolves against

[themes]                    # named looks the project offers (see Theme variants)
light = "theme.toml"
dark = "theme-dark.toml"

[outputs]
formats = ["pdf", "svg", "png"]
directory = "output"
png = { dpi = 150, expected_losses = ["hover", "links"] }   # exporter options, and losses not to warn about
gif = { fps = 12, scale = 0.5 }
pptx = { deck = true }      # every scene as one slide of a single deck
```

| Key | Default | Meaning |
|---|---|---|
| `project.name` | folder name | The project name; outputs are `output/<name>.<ext>` |
| `project.entry` | `"main:build"` | What draws the project (see below) |
| `project.size` | none (fits the content) | A [named size](export.md#page-sizes) or `[width, height]`; `vecscript.tools.project.ProjectConfig(size=vs.sizes.a4)` takes a `PageSize` |
| `project.theme` | first of `[themes]`, else none | A theme file or a registered theme name |
| `project.fonts` | `"assets/fonts"` | Font folder |
| `project.assets` | `"assets"` | The folder `Project.asset()` resolves against |
| `themes.<name>` | none | A theme file or registered theme name the project offers under *name* |
| `outputs.formats` | `["svg", "png"]` | Any export format name, plus `gif`, `mp4`, `webm`, `mov` for animations |
| `outputs.directory` | `"output"` | Where outputs go |
| `outputs.<format>` | none | Exporter options for that format, such as `png = { scale = 2 }` |
| `outputs.<format>.deck` | `false` | For formats with several pages (PowerPoint, PDF): write every scene of the project into one file, one page or slide each, instead of one file per scene |
| `outputs.<format>.sizes` | none | For PNG, JPEG and WebP: one file per width, `<name>-<width>.png`, keeping the page's proportions (`png = { sizes = [16, 32, 180] }`) |
| `outputs.<format>.expected_losses` | none | Losses that format is known to have, left out of its `ExportLossWarning` (see below) |
| `outputs.pages.<pattern>` | none | Formats and options of some pages only (see [Outputs per page](#outputs-per-page)) |
| `outputs.webmanifest` | none | Any [web app manifest](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest) keys, over the defaults (see below) |

A `[preview]` table configures `vecscript preview`; see [Live preview](#live-preview). A `[tool.<name>]`
table holds settings of other tools and is ignored, as in `pyproject.toml`.

### Theme variants

`[themes]` names the looks a project offers. Each value is a theme file or a registered theme name, and a
variant file can `extends = "theme.toml"` to hold only what differs (see
[Theme files](custom-themes.md#theme-files)). `project.theme` is the default look (the manifest's `project.theme`,
else the first entry) and `project.themes["dark"]` any other. `vs.widgets.ThemePicker()` offers them as a
control, handing the page function the chosen `vs.Theme`:

```python
import vecscript as vs

kit = vs.Project.new("kit")    # writes theme.toml
(kit.root / "theme-dark.toml").write_text('extends = "theme.toml"\n[palette]\nbackground = "#111827"\n',
                                          encoding="utf-8")
with open(kit.root / "vecscript.toml", "a", encoding="utf-8") as manifest:
    manifest.write('\n[themes]\nlight = "theme.toml"\ndark = "theme-dark.toml"\n')
kit = vs.Project.load("kit")

with kit:    # main.py needs no `with`: builds and the preview make their project current
    @vs.widgets.controls(theme=vs.widgets.ThemePicker())
    def page(doc, *, theme=None):
        if theme is not None:
            doc.theme = theme
        doc.rect(0, 0, 100, 60).as_role("background")

print(list(kit.themes), kit.theme_name, kit.draw(page, theme="dark").theme.palette["background"].hex)
```

### Expected losses

A still format cannot keep everything an SVG holds: a PNG has no hover states or links, a GIF no
pointer. Each format reports what it dropped once per build as an `ExportLossWarning`. When a loss is by
design, name it in that format's options and the warning leaves it out; anything else it lost is still
reported:

```toml
[outputs]
png = { dpi = 300, expected_losses = ["hover", "links"] }
gif = { fps = 12, expected_losses = ["animations started by an event"] }
```

A name matches the start of a loss's description, by whole words: `"animations"` covers both "animations
dropped" and "animations started by an event ...", `"hover"` the hover interactions, `"links"` the links.

An unknown key or a bad value stops the build with the file and the key in the message. Teams that
already keep a `pyproject.toml` can put the same tables under `[tool.vecscript]` instead:

```toml
[tool.vecscript.project]
entry = "design.main:build"
size = "letter"

[tool.vecscript.outputs]
formats = ["pdf"]
```

`vecscript.toml` comes first; otherwise the nearest `pyproject.toml` with a `[tool.vecscript]` table, in
the folder or above it. vecscript never reads either file by itself: importing the library or creating a
document stays free of hidden configuration, and only `Project.load()` and the `vecscript build` and
`vecscript preview` commands look for them.

## Entries and outputs

The entry object decides what gets drawn:

| Entry object | Outputs |
|---|---|
| A function taking a `Document` | One page: `output/<name>.<ext>` per format |
| A list of such functions | One page each: one PDF or PowerPoint file, numbered files (`<name>-1.svg`) for other formats |
| A dict of such functions | One page each, named by its key: `<name>-<key>.svg`; a page function may return a document of its own size, and a `Scene` class in the dict is named by its key too |
| A `vs.FontBuilder` in a dict | The font in each font format listed (`otf`, `ttf`, `woff`, `woff2`): `<name>-<key>.otf`; other formats write its cheatsheet as a page |
| A `Scene` class (or a list) | GIF frames rendered in Python (no ffmpeg), animated SVG and PowerPoint with `step` and per-frame animations baked into SMIL, `mp4`/`webm`/`mov` through a video backend (the output option `encoder` picks one) |

Still formats such as PDF and PNG show a page or scene once its animations (and a scene's clock) have
ended; `png = { seconds = 0 }` shows the start instead. SVG, GIF and PowerPoint keep the animations.

Two outputs exist for sets of files. `sprite` writes every page as a `<symbol>` of one
`<name>.sprite.svg`, each named by its page's key, for `<use href="icons.sprite.svg#home"/>`. The key names only the symbol:
each page's own SVG keeps the ids it drew.
`webmanifest` writes `<name>.webmanifest`, listing the build's PNG and SVG files as web app icons, with
`theme_color` and `background_color` from the theme's `primary` and `background`; keys in
`[outputs] webmanifest = { ... }` replace any default.

### Outputs per page

Pages of one project often go to different places: a sheet to the printer, small pictures to an app, a
font to a web page. An `[outputs.pages.<pattern>]` table gives the pages whose names match `<pattern>` (their
keys in the entry's dict, or their numbers from 1 in a list; `*` and `?` are wildcards) formats and options of
their own; a scene goes by its key in the dict, or by its class name. `formats` replaces `[outputs] formats` for those pages, and each format table is laid over the one
in `[outputs]` key by key. Every matching table applies, in the order of the file; a page no table names is
written in every format, as before.

```toml
[project]
entry = "main:outputs"          # {"showcase": ..., "print": ..., "sticker-tiger": ..., "font": FontBuilder}

[outputs]
formats = ["svg", "png"]
png = { scale = 2 }

[outputs.pages."sticker-*"]
formats = ["png"]
png = { pixels = 512 }          # with scale = 2 left in place: pixels wins

[outputs.pages.print]
formats = ["pdf"]
pdf = { icc = "coated-cmyk", standard = "pdf/x-4" }

[outputs.pages.font]
formats = ["otf", "woff2", "png"]   # the font, and its cheatsheet as a picture
```

A format that holds several pages (PDF, PowerPoint) writes the pages that take it into one `<name>.pdf`, so
they must share their options; when a rule gives it to a single page, that page keeps its own name
(`<name>-print.pdf`).

A logo kept as a function that writes every size and variant of its assets is a good first entry; see [Logos and app icons](export.md#logos-and-app-icons).

## Presets

| Preset | Starts as | Outputs |
|---|---|---|
| `blank` ![](../_static/presets/blank.png) | an 800 x 600 canvas: a title component that returns its lines, and a star moved by the project's own `rise` animation | svg, png |
| `poster` ![](../_static/presets/poster.png) | an A4 page drawn in millimeters: a bar chart from `assets/data/values.csv` (read by `data.py`), its tallest bar in the accent color | pdf, svg, png |
| `slides` ![](../_static/presets/slides.png) | a 16:9 deck of scenes in `scenes/` on a shared `Slide` base; points that fade in one by one become PowerPoint effects | pptx, pdf |
| `animation` ![](../_static/presets/animation.png) | a `Scene` in `scenes/intro.py`: a fading title, staggered `rise` dots and a bar grown in `step` | gif, svg |
| `social` ![](../_static/presets/social.png) | one card design drawn as a 1200 x 630 link preview and a 1080 x 1080 square post (a dict entry), its words in `assets/data/post.toml` | png, svg |
| `logo` ![](../_static/presets/logo.png) | a `logo(doc)` mark on a 512 x 512 square and every file a site or app needs from it | svg, png at 16, 32, 180, 192 and 512, ico (favicon), icns, webmanifest |
| `icons` ![](../_static/presets/icons.png) | four line icons on a 24 x 24 grid, one function each, every stroke styled by the theme's `icon` role | one svg per icon, sprite, 96 px png previews |
| `diagram` ![](../_static/presets/diagram.png) | boxes and arrows placed on a grid from `assets/data/flow.toml` | svg, png, pdf |
| `chart` ![](../_static/presets/chart.png) | a line chart from `assets/data/visits.csv` drawn with vecscript shapes: grid, value labels, area, points and the latest value | svg, png, pdf |

Every preset builds out of the box, with no other choice (`vecscript new NAME --preset logo`). Presets are a
registry, so a team can ship its own starter folder, laid over a built-in one: see
{doc}`extending/project-presets`.

## Projects from Python

Everything the commands do, `vs.Project` does from Python, so a test, a notebook or another tool can
build a project:

```python
import vecscript as vs

card = vs.Project.new("card", preset="blank")    # vecscript new card --preset blank
card = vs.Project.load("card")                    # the folder, or one inside it
print(card.name, card.root.name, card.output.name, list(card.controls()))
print([path.name for path in card.build(["svg"])])
```

| Command | Python |
| --- | --- |
| `vecscript new NAME --preset P --theme T --size S` | `vs.Project.new(NAME, preset=P, theme=T, size=S)`; `name=` names the project apart from its folder |
| `vecscript build`, `-f png`, `--path FOLDER` | `vs.Project.load(FOLDER).build()`, `build(["png"])`; `build(values={...})` sets control values |
| `vecscript preview --port 8001 --no-open` | `project.serve(8001, open_browser=False)`, which runs until Ctrl+C |
| in a notebook | `project.preview()`, `project.draw(page)`, `project.explore(page)` (below) |

`project.controls()` gives the controls the entry's pages declare, `project.theme` and `project.themes`
the loaded themes, and `project.output` the output folder. Every problem raises
`vs.errors.ProjectError` with the fix in its message:

| Problem | Message |
| --- | --- |
| no project here | `no vecscript.toml (or [tool.vecscript] in pyproject.toml) in ... or above; create a project with vecscript new NAME` |
| the folder of `new` is taken | `card already exists and is not empty; choose a new folder name` |
| a misspelled preset | `unknown preset 'postr'; did you mean 'poster'? ... presets: blank, poster, ...` |
| a missing asset | the asset's folder and what it holds |
| an unknown key or a bad value in `vecscript.toml` | the file and the key |

## Notebook projects

`vecscript new NAME --notebook` writes `main.ipynb` instead of `main.py`, with the same cells and two
more at the end:

```python
# project = vs.Project.load()
# project.preview()      # every output inline; GIFs and SVG animations play
```

Inside the notebook, `project.build()` and `project.preview()` use the notebook's own `build` (or scene
classes), so there is nothing to save first. `vecscript build` and the live preview run the notebook in
a fresh kernel and build there, so the command line and the notebook write the same files. Running a
notebook needs the `notebook` extra: `pip install vecscript[notebook]`.

`project.preview()` works for any project: it builds the outputs and shows each one, with PDF pages and
PowerPoint slides read back as drawings.

Page functions can be tried without building: `project.draw(build, theme="dark")` draws one on a page
of the project's size in its theme, taking control values as the live preview does (a theme name for a
`ThemePicker`, a color for a `ColorPicker`), and returns the document, which shows itself in a
notebook. `project.explore(build)` puts the same drawing beside a live panel of its controls.

```python
# project = vs.Project.load()
# project.explore(build)                    # a panel of every control
# project.draw(build, layout="60%")          # one still
# project.theme, project.themes["dark"]      # the loaded themes
```

## Animations and components of your own

The `animations/` folder holds animation presets made with `@vs.registry.animation` (see
[the animation guide](animation.md#presets-of-your-own)); importing the package registers them, so
`element.animate.rise()` works anywhere in the project, and `element.animate.pipe(rise, height=8)` calls
one with typed options. `components/` holds plain functions that take options and return what they made,
styled by theme roles so they follow `theme.toml`.

## Live preview

`vecscript preview` serves `http://127.0.0.1:8000/` and opens it in a browser (`--port` and
`--open/--no-open` override the manifest). The page shows the drawing large at the top, with a tab per
page or scene when there are several, and the controls its page or scene declares with
`@vs.widgets.controls` (a scene class declares them for its `__init__` parameters) in a panel: on the right in
wide windows, below the drawing in narrow or portrait ones. Selecting another tab swaps the panel to that
tab's controls, and a tab with none hides it; a control name several pages declare is one shared value. It uses only the
standard library and plain HTML, follows the system's light or dark mode, and every control works from the
keyboard.

Moving a control redraws, in memory, only the pages and scenes that declare it: each page as SVG, each scene
as animated SVG with its per-frame animations baked into SMIL. No output file is written, so a slider tick costs one drawing, not a
build. The page waits for a short pause in the input (`debounce_ms`) and keeps only the newest request:
values that arrive while a drawing runs are merged, the latest win, and a stale answer is dropped. The
status line under the drawing gives the time each drawing took; an error shows its traceback there too,
under the last drawing that worked, until a change fixes it.

The project's code is imported once and reused for every control change. Saving a file imports it again,
so edits always show, and the page updates without a reload. Once the project has been quiet for a second
after a save, the output files are written as `vecscript build` writes them; the **Export** button
in the header writes them on demand, with the current control values. `vecscript build` uses the
controls' starting values. See {doc}`widgets`.

```toml
[preview]
pages = ["cover", "cover-Intro"]   # which pages and scenes to show, in this order
background = "checker"            # "checker", "light", "dark" or a color such as "#20242c"
layout = "auto"                   # controls on the "right", at the "bottom", or "auto"
fit = "contain"                   # scale the drawing to its area, or "actual" size
port = 8000
open = true                       # open a browser on start
debounce_ms = 80                  # pause after a control moves before drawing
build_on_save = true              # write the outputs after a save
formats_on_build = ["svg"]        # what saves and Export write
```

| Key | Default | Meaning |
|---|---|---|
| `preview.pages` | all | Names of the pages and scenes to show, in order: the output name without its extension (`card`, `card-2`, `card-Sweep`) |
| `preview.background` | `"checker"` | Behind the drawing: `"checker"`, `"light"`, `"dark"` or a color |
| `preview.layout` | `"auto"` | Controls on the `"right"`, at the `"bottom"`, or `"auto"`: right when the window is wide, bottom otherwise |
| `preview.fit` | `"contain"` | `"contain"` scales the drawing to its area, keeping its proportions; `"actual"` shows it at its own size |
| `preview.port` | `8000` | The local port |
| `preview.open` | `true` | Open the page in a browser on start |
| `preview.debounce_ms` | `80` | Milliseconds the page waits after a control moves |
| `preview.build_on_save` | `true` | Write the output files after a save |
| `preview.formats_on_build` | `outputs.formats` | The formats that saves and the Export button write |

In a `pyproject.toml` the table is `[tool.vecscript.preview]`.
