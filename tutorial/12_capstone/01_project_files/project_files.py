"""# Project files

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
"""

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


# %% [markdown]
# `svgwriter presets` lists the starting points: a poster, slides, a logo, an icon set, social cards and more.
#
# ```console
# $ svgwriter presets
# ```

# %%
svgwriter("presets")

# %% [markdown]
# `svgwriter new` makes a project folder from one of them. Here the `social` preset.
#
# ```console
# $ svgwriter new 01_book_club --preset social
# ```

# %%
FOLDER = Path("01_book_club")
shutil.rmtree(FOLDER, ignore_errors=True)
svgwriter("new 01_book_club --preset social")
for path in sorted(FOLDER.rglob("*")):
    if path.is_file():
        print(path.relative_to(FOLDER).as_posix())

# %% [markdown]
# Every project has the same layout: `svgwriter.toml` says what to build, `main.py` draws, `theme.toml` holds
# the colors and fonts, `components/` the reusable pieces and `assets/data/` the words and numbers.
# Build it as it comes. `--format` limits the build to one file type and can be repeated; without it
# `build` writes every format the project lists, into `output/`. Run it inside the project folder.
#
# ```console
# $ cd 01_book_club
# $ svgwriter build --format svg
# ```

# %%
svgwriter("build --format svg", cwd=FOLDER)
built = sorted((FOLDER / "output").glob("*.svg"))
print([path.name for path in built])
svg.Document.open(built[0])

# %% [markdown]
# The words live in a data file, not in the code, so changing them needs no Python. Open
# `assets/data/post.toml` in your editor and write new words into it. Here the lesson writes the file for
# you, then builds again.

# %%
POST = '''eyebrow = "Book club"
headline = "The Quiet River"
tagline = "Chapters 1 to 5, Thursday at seven"
handle = "@riverside-readers"
'''
(FOLDER / "assets" / "data" / "post.toml").write_text(POST, encoding="utf-8")
svgwriter("build --format svg", cwd=FOLDER)
link_card = next(path for path in (FOLDER / "output").glob("*.svg") if path.name.endswith("link.svg"))
svg.Document.open(link_card)

# %% [markdown]
# The colors live in `theme.toml`. Change the palette there and every card follows. Build both file types by
# repeating `--format`.
#
# ```console
# $ svgwriter build --format svg --format png
# ```

# %%
theme_file = FOLDER / "theme.toml"
text = theme_file.read_text(encoding="utf-8")
text = text.replace('primary = "#9a3412"', 'primary = "#0f766e"').replace('accent = "#ea580c"',
                                                                         'accent = "#14b8a6"')
theme_file.write_text(text, encoding="utf-8")
svgwriter("build --format svg --format png", cwd=FOLDER)
cards = sorted((FOLDER / "output").iterdir())
print([path.name for path in cards])
svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))

# %% [markdown]
# Both cards, the wide link preview and the square post, come from one component that lays itself out from
# the page size. Here they are side by side, each scaled to 315 units tall, the square 20 units right of the
# wide one.

# %%
wide = svg.Document.open(next(path for path in cards if path.name.endswith("link.svg")))
square = svg.Document.open(next(path for path in cards if path.name.endswith("square.svg")))
both = svg.Document()
left = both.add(wide).scale(0.5)
both.add(square).scale(315 / 1080).right_of(left, gap=20)
both

# %% [markdown]
# Save the picture. To keep going, open `01_book_club` in your editor and run `svgwriter preview` inside it:
# the page redraws every time you save a file.
# Next: [12.2 Logo](../02_logo/logo.py) makes an app logo and every icon file it needs.

# %%
both.save("01_cards.svg")
