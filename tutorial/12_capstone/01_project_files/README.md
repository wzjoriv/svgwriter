# Project files

You will build: a complete design project, social media cards for a book club, started from a preset,
changed by editing a data file and a theme, and built into PNG and SVG files, all with commands you type in a
terminal.

Run it from this folder with ``python project_files.py``, or open ``project_files.ipynb``. The lesson runs each
command for you and shows what it wrote. The project is made in a folder called ``01_book_club`` next to this
file. In your own terminal the whole workflow is:

```console
$ svgwriter new book-club --preset social
$ cd book-club
$ svgwriter preview      # a live page in your browser that redraws when you save a file
$ svgwriter build        # writes every output into output/
```

```python
import shutil
import subprocess
import sys
from pathlib import Path

import svgwriter as svg


def svgwriter(command: str, cwd: str | Path = ".") -> None:
    """Run `svgwriter <command>` as you would in a terminal and print what it says."""
    done = subprocess.run([sys.executable, "-m", "svgwriter", *command.split()], cwd=cwd, check=True,
                          capture_output=True, text=True)
    print(done.stdout.strip())
```

`svgwriter presets` lists the starting points: a poster, slides, a logo, an icon set, social cards and more.

```console
$ svgwriter presets
```

```python
svgwriter("presets")
```

```text
blank        A canvas with a title component and a project animation; SVG and PNG
poster       An A4 page in millimeters with a bar chart from a CSV file; PDF, SVG and PNG
slides       A 16:9 deck of scenes on a shared base slide, animations as effects; PowerPoint and PDF
animation    A Scene with SMIL presets and per-frame updates; GIF and animated SVG
social       Social media cards from one design: 1200x630 link preview and 1080x1080 square; PNG and SVG
logo         A logo and its app files: SVG, PNG icon sizes, favicon ICO, macOS ICNS and web manifest
icons        An icon set on a 24x24 grid: one SVG per icon, a sprite and PNG previews
diagram      Boxes and arrows laid out on a grid from a TOML file; SVG, PNG and PDF
chart        A line chart drawn from a CSV file with svgwriter shapes; SVG, PNG and PDF
```

`svgwriter new` makes a project folder from one of them. Here the `social` preset.

```console
$ svgwriter new 01_book_club --preset social
```

```python
FOLDER = Path("01_book_club")
shutil.rmtree(FOLDER, ignore_errors=True)
svgwriter("new 01_book_club --preset social")
for path in sorted(FOLDER.rglob("*")):
    if path.is_file():
        print(path.relative_to(FOLDER).as_posix())
```

```text
created 01_book_club
next: cd 01_book_club && svgwriter preview
.gitignore
assets/data/post.toml
components/__init__.py
components/card.py
content.py
main.py
README.md
svgwriter.toml
theme.toml
```

Every project has the same layout: `svgwriter.toml` says what to build, `main.py` draws, `theme.toml` holds
the colors and fonts, `components/` the reusable pieces and `assets/data/` the words and numbers.
Build it as it comes. `--format` limits the build to one file type and can be repeated; without it
`build` writes every format the project lists, into `output/`. Run it inside the project folder.

```console
$ cd 01_book_club
$ svgwriter build --format svg
```

```python
svgwriter("build --format svg", cwd=FOLDER)
built = sorted((FOLDER / "output").glob("*.svg"))
print([path.name for path in built])
svg.Document.open(built[0])
```

```text
output\01_book_club-link.svg
output\01_book_club-square.svg
['01_book_club-link.svg', '01_book_club-square.svg']
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 1 of Project files" width="480"></p>

The words live in a data file, not in the code, so changing them needs no Python. Open
`assets/data/post.toml` in your editor and write new words into it. Here the lesson writes the file for
you, then builds again.

```python
POST = '''eyebrow = "Book club"
headline = "The Quiet River"
tagline = "Chapters 1 to 5, Thursday at seven"
handle = "@riverside-readers"
'''
(FOLDER / "assets" / "data" / "post.toml").write_text(POST, encoding="utf-8")
svgwriter("build --format svg", cwd=FOLDER)
link_card = next(path for path in (FOLDER / "output").glob("*.svg") if path.name.endswith("link.svg"))
svg.Document.open(link_card)
```

```text
output\01_book_club-link.svg
output\01_book_club-square.svg
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 2 of Project files" width="480"></p>

The colors live in `theme.toml`. Change the palette there and every card follows. Build both file types by
repeating `--format`.

```console
$ svgwriter build --format svg --format png
```

```python
theme_file = FOLDER / "theme.toml"
text = theme_file.read_text(encoding="utf-8")
text = text.replace('primary = "#9a3412"', 'primary = "#0f766e"').replace('accent = "#ea580c"',
                                                                         'accent = "#14b8a6"')
theme_file.write_text(text, encoding="utf-8")
svgwriter("build --format svg --format png", cwd=FOLDER)
cards = sorted((FOLDER / "output").iterdir())
print([path.name for path in cards])
svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))
```

```text
output\01_book_club-link.svg
output\01_book_club-square.svg
output\01_book_club-link.png
output\01_book_club-square.png
['01_book_club-link.png', '01_book_club-link.svg', '01_book_club-square.png', '01_book_club-square.svg']
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 3 of Project files" width="480"></p>

Both cards, the wide link preview and the square post, come from one component that lays itself out from
the page size. Here they are side by side, each scaled to 315 units tall, the square 20 units right of the
wide one.

```python
wide = svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))
square = svg.Document.open(next(path for path in cards if path.name.endswith("square.svg")))
both = svg.Document()
left = both.add(wide).scale(0.5)
both.add(square).scale(315 / 1080).right_of(left, gap=20)
both
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 4 of Project files" width="480"></p>

Save the picture. To keep going, open `01_book_club` in your editor and run `svgwriter preview` inside it:
the page redraws every time you save a file.
Next: [12.2 Logo](../02_logo/) makes an app logo and every icon file it needs.

```python
both.save("01_cards.svg")
```
