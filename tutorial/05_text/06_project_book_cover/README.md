# Project: a book cover

You will build: the front cover of a novel, with a heavy title that wraps to the cover's width, a wavy line of
letters, a short blurb that never overflows and a stenciled label.

Run it from this folder with ``python book_cover.py``, or open ``book_cover.ipynb``.

Skills from this module: moving letters and stencils (lesson 1), text blocks (lesson 2) and
variable font weights (lesson 3).

```python
import math

import svgwriter as svg
```

The words of the cover, and a variable font if this computer has one (as in lesson 3).

```python
TITLE, AUTHOR = "The Quiet River", "MARA OKAFOR"
BLURB = ("When the floods take the bridge, nine-year-old Ada must row her grandmother's boat to the town on "
         "the far bank, carrying a letter nobody else can read.")
WIDTH, HEIGHT = 360, 540
PAPER, INK, GOLD = "#ecfdf5", "#022c22", "#fbbf24"
SERIF = "Georgia, serif"


def heavy_family() -> tuple[str, float]:
    """A variable family and its heaviest weight, or a bold serif."""
    for name in ("Roboto Flex", "Bahnschrift", "Segoe UI Variable Text", "Inter"):
        try:
            axes = svg.Typeface(name).face().axes
        except LookupError:
            continue
        if "wght" in axes:
            return name, axes["wght"][2]
    return SERIF, 700


FAMILY, HEAVIEST = heavy_family()
print(FAMILY, HEAVIEST)
```

```text
Bahnschrift 700.0
```

A deep green cover with a moon rising just above a river of three soft waves, low enough to leave the top
of the cover to the title.

```python
cover = svg.Document(WIDTH, HEIGHT)
cover.rect(0, 0, WIDTH, HEIGHT, fill=svg.LinearGradient.vertical("#064e3b", INK))
cover.circle(WIDTH * 0.66, 244, 52, fill=GOLD, opacity=0.9)
with cover.group() as river:
    for index in range(3):
        y = 300 + index * 26
        points = [(x, y + 6 * math.sin(x / 24 + index)) for x in range(0, WIDTH + 1, 4)]
        cover.polyline(points, fill="none", stroke=PAPER, stroke_width=2, opacity=0.6 - index * 0.15)
cover
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Project: a book cover" width="360"></p>

The title is a `TextBlock`, so it wraps to the cover's width; its heaviest weight comes from the variable
font.

```python
title = svg.TextBlock(TITLE, width=WIDTH - 60, font_size=58, line_height=1.0, font_family=FAMILY,
                      font_variation_settings={"wght": HEAVIEST}, text_fill=PAPER)
cover.add(title).place(30, 40, at="top_left")
cover
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: a book cover" width="360"></p>

A line of letters under the river that ride the waves: each letter moves up or down on its own.

```python
tagline = cover.text("a novel of high water", font_size=18, font_family=SERIF, font_style="italic", fill=PAPER)
tagline.below(river, gap=24)
for index, letter in enumerate(tagline):
    letter.translate(0, 4 * math.sin(index / 1.5))
cover
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: a book cover" width="360"></p>

The blurb goes 16 units under the tagline and stops after three lines with an ellipsis, so a longer blurb can
never spill off the cover.

```python
blurb = svg.TextBlock(BLURB, width=WIDTH - 80, max_lines=3, align="center", font_size=12, line_height=1.4,
                      font_family=SERIF, text_fill="#a7f3d0")
cover.add(blurb).below(tagline, gap=16)
cover
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Project: a book cover" width="360"></p>

The author's name is centered on a gold bar along the bottom and cut out of it like a stencil, so the cover
shows through the letters.

```python
bar = svg.rect(0, HEIGHT - 52, WIDTH, 40)
name = svg.text(AUTHOR, font_size=20, letter_spacing=4, font_family=FAMILY, font_weight="bold")
name.center = bar.center
cover += (bar - name).update(fill=GOLD)
cover
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Project: a book cover" width="360"></p>

Save the cover. Next: [6.1 Layout](../../06_layout/01_layout/) builds designs that size themselves.

```python
cover.save("06_book_cover.svg")
cover.save("06_book_cover.png", scale=2)
```
