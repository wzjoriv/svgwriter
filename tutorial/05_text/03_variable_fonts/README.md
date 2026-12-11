# Fonts and variable fonts

You will build: a font specimen that finds a variable font on your computer and shows it from thin to bold and
from narrow to wide, plus a word whose letters grow heavier one by one.

Run it from this folder with ``python variable_fonts.py``, or open ``variable_fonts.ipynb``.

```python
import svgwriter as svg
```

`svg.Typeface(name)` opens an installed font family. `face()` gives one face of it, and `face.axes` lists
what a variable font can change, each as `(smallest, default, largest)`. Common axes are weight (`wght`),
width (`wdth`) and optical size (`opsz`).

```python
CANDIDATES = ["Roboto Flex", "Bahnschrift", "Segoe UI Variable Text", "Inter", "Noto Sans", "DejaVu Sans"]


def find_variable_font() -> tuple[str, dict[str, tuple[float, float, float]]]:
    """The first installed family of CANDIDATES with axes, else a plain sans-serif."""
    for name in CANDIDATES:
        try:
            axes = svg.Typeface(name).face().axes
        except LookupError:
            continue
        if axes:
            return name, axes
    return "sans-serif", {}


FAMILY, AXES = find_variable_font()
print(FAMILY, AXES)
```

```text
Bahnschrift {'wght': (300.0, 400.0, 700.0), 'wdth': (75.0, 100.0, 100.0)}
```

`font_variation_settings` sets axes directly, like the CSS property of the same name. Here the weight goes
from the lightest to the heaviest the font allows. A font without the axis simply ignores it.

```python
low, _, high = AXES.get("wght", (100, 400, 900))
weights = svg.Document(420, 200)
weights.rect(0, 0, 420, 200, fill="white")
for row in range(5):
    weight = low + (high - low) * row / 4
    weights.text(f"River {weight:.0f}", x=16, y=36 + row * 36, font_size=28, font_family=FAMILY,
                 font_variation_settings={"wght": weight})
weights
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="420"></p>

Width works the same way when the font has a `wdth` axis: narrow letters fit more words on a line.

```python
narrow, _, wide = AXES.get("wdth", (100, 100, 100))
widths = svg.Document(420, 110)
widths.rect(0, 0, 420, 110, fill="white")
for row, width in enumerate((narrow, wide)):
    widths.text(f"Width {width:.0f}: the quick brown fox", x=16, y=40 + row * 44, font_size=24,
                font_family=FAMILY, font_variation_settings={"wdth": width, "wght": 600})
widths
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="420"></p>

Settings work on part of a line too: `text[a:b].wrap(...)` styles some letters. Each letter of "HEAVY" gets
a little more weight than the one before.

```python
word = "HEAVY"
ramp = svg.Document(420, 100)
strip = ramp.rect(width=420, height=100, fill="white")
heavy = ramp.text(word, font_size=64, font_family=FAMILY, fill="#7c2d12")
heavy.center = strip.center
for index in range(len(word)):
    heavy[index:index + 1].wrap(font_variation_settings={"wght": low + (high - low) * index / (len(word) - 1)})
ramp
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="420"></p>

Measure before you draw: `face.measure(text, size)` gives the width of a line, so you can check it fits.

```python
face = svg.Typeface(FAMILY).face()
print(f"'River' at 28 is {face.measure('River', 28):.1f} units wide")
```

```text
'River' at 28 is 66.2 units wide
```

The specimen: the font's name, its axes and the three pictures above, each turned into an image with
`rasterize` and stacked on one page, every piece a few units under the one before.

```python
specimen = svg.Document(460, 520)
sheet = specimen.rect(width=460, height=520, rx=16, fill="#fff7ed")
above = specimen.text(FAMILY, font_size=28, font_family=FAMILY, font_variation_settings={"wght": high})
above.top_left = sheet.top_left + (20, 20)
axes = specimen.text(", ".join(f"{tag} {lo:.0f}-{hi:.0f}" for tag, (lo, _, hi) in AXES.items()) or "no axes",
                     font_size=12, fill="#9a3412", font_family=FAMILY)
axes.top_left = above.bottom_left + (0, 6)
above = axes
for picture in (weights, widths, ramp):
    image = specimen.add(svg.Image(picture.rasterize(scale=2), width=picture.width, height=picture.height))
    image.top_left = above.bottom_left + (0, 8)
    above = image
specimen
```

<p align="center"><img src="outputs/13-1.png" alt="Output of cell 13" width="460"></p>

Save the specimen. Next: [5.4 Project: book cover](../04_project_book_cover/) puts this module together
in a book cover.

```python
specimen.save("03_specimen.svg")
weights.save("03_weights.svg")
```
