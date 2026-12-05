# Projects

You will build: a complete design project, social media cards for a book club, started from a preset,
changed by editing a data file and a theme, and built into PNG and SVG files.

Run it from this folder with ``python projects.py``, or open ``projects.ipynb``. The project is made in a
folder called ``01_book_club`` next to this file.

In a terminal the same steps are three commands::

    svgwriter new book-club --preset social
    svgwriter preview      # a live page in your browser that redraws when you save a file
    svgwriter build        # writes every output into output/

```python
import shutil
from pathlib import Path

import svgwriter as svg
```

`svgwriter presets` lists the starting points: a poster, slides, a logo, an icon set, social cards and more.
`svg.Project.new` is the same as `svgwriter new`. Here the `social` preset.

```python
FOLDER = Path("01_book_club")
shutil.rmtree(FOLDER, ignore_errors=True)
project = svg.Project.new(FOLDER, preset="social")
for path in sorted(FOLDER.rglob("*")):
    if path.is_file():
        print(path.relative_to(FOLDER).as_posix())
```

```text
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
the colours and fonts, `components/` the reusable pieces and `assets/data/` the words and numbers.
Build it as it comes: `build` returns the files it wrote into `output/`.

```python
built = project.build(["svg"])
print([path.name for path in built])
svg.Document.open(built[0])
```

```text
['01_book_club-link.svg', '01_book_club-square.svg']
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

The words live in a data file, not in the code, so changing them needs no Python. Write new words into
`assets/data/post.toml`.

```python
POST = '''eyebrow = "Book club"
headline = "The Quiet River"
tagline = "Chapters 1 to 5, Thursday at seven"
handle = "@riverside-readers"
'''
(FOLDER / "assets" / "data" / "post.toml").write_text(POST, encoding="utf-8")
link_card = project.build(["svg"])[0]
svg.Document.open(link_card)
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

The colours live in `theme.toml`. Change the palette there and every card follows.

```python
theme_file = FOLDER / "theme.toml"
text = theme_file.read_text(encoding="utf-8")
text = text.replace('primary = "#9a3412"', 'primary = "#0f766e"').replace('accent = "#ea580c"',
                                                                         'accent = "#14b8a6"')
theme_file.write_text(text, encoding="utf-8")
cards = project.build(["svg", "png"])
print([path.name for path in cards])
svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))
```

```text
['01_book_club-link.svg', '01_book_club-square.svg', '01_book_club-link.png', '01_book_club-square.png']
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

Both cards, the wide link preview and the square post, come from one component that lays itself out from
the page size. Here they are side by side in an `HStack`, each shown 315 units tall.

```python
wide = svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))
square = svg.Document.open(next(path for path in cards if path.name.endswith("square.svg")))
both = svg.Document()
both += svg.HStack(svg.Image(wide.rasterize(scale=0.5), width=600, height=315),
                   svg.Image(square.rasterize(scale=315 / 1080), width=315, height=315), gap=20)
both
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="480"></p>

Save the picture. Open `01_book_club` in your editor and run `svgwriter preview` inside it to keep going.
Next: [9.2 Logo](../02_logo/) makes an app logo and every icon file it needs.

```python
both.save("01_cards.svg")
```
