# Making fonts

You will build: a handwritten font you draw with a pen and type with at once, and an icon font with its
stylesheet and cheatsheet.

Run it from this folder with ``python fonts.py``, or open ``fonts.ipynb``. Saving fonts needs the fonts
extra: ``pip install "pysvgwriter[fonts]"``.

```python
import svgwriter as svg
```

Each letter is a pen stroke sitting on the line `y=0`: small letters reach up to `y=-40`, tall ones to
`y=-70`. `kern` tucks letter pairs closer together.

```python
PEN = {"fill": "none", "stroke": "black", "stroke_width": 7, "stroke_linecap": "round", "stroke_linejoin": "round"}
BOWL = "C34 -34 26 -40 17 -40 C6 -40 0 -32 0 -20 C0 -8 6 0 17 0 C26 0 34 -8 34 -20"
LETTERS = {
    "h": "M0 -70 V0 M0 -22 C4 -38 26 -42 28 -24 V0",
    "e": "M0 -20 H34 C34 -34 26 -40 17 -40 C6 -40 0 -32 0 -20 C0 -6 10 0 18 0 C26 0 31 -4 33 -8",
    "l": "M5 -70 C3 -40 3 -15 10 0",
    "o": f"M34 -20 {BOWL}",
    "w": "M0 -40 L9 0 L18 -30 L27 0 L36 -40",
    "r": "M0 -40 V0 M0 -24 C4 -36 14 -42 24 -38",
    "d": f"M34 -70 V0 M34 -20 {BOWL}",
}

hand = svg.FontBuilder(family="Example Hand", scale=10, cap_height=700, x_height=400)
for char, d in LETTERS.items():
    hand.glyph(char, svg.path(d, **PEN), left=60, right=60)
hand.glyph(" ", advance=300)
hand.kern("w", "o", -60)
hand.kern("r", "l", -40)
hand.save("02_hand.otf")
hand.save("02_hand.ttf")
```

`typeface()` lets text use the new font right away, no install needed; `embed_fonts()` packs it into the SVG.

```python
written = svg.Document(520, 110)
written.rect(0, 0, 520, 110, fill="#f8fafc")
written.text("hello world", x=24, y=78, font_family=hand.typeface(), font_size=72, fill="#1e3a8a")
written.embed_fonts()
written.save("02_hand.svg")
written
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

An icon font holds small drawings instead of letters. The rocket's fins start inside the body's
bottom corners and `|` joins them into one outline, so they stay attached at any size.
`save_css` writes a stylesheet so a web page can show each icon by name.

```python
body = svg.path("M12 2 C16 5 17 10 16 16 H8 C7 10 8 5 12 2 Z")
left, right, bottom = body.bbox.left, body.bbox.right, body.bbox.bottom
fins = svg.polygon([(left + 1.5, bottom - 6), (left - 3.5, bottom + 1), (left + 1.5, bottom)])
fins |= svg.polygon([(right - 1.5, bottom - 6), (right + 3.5, bottom + 1), (right - 1.5, bottom)])
flame = svg.polygon([(10, bottom - 0.5), (14, bottom - 0.5), (12, bottom + 6)])
window = svg.circle(12, 9, 2.2)
icons = svg.FontBuilder(family="Example Icons")
icons.icon("rocket", (body | fins | flame) - window)
icons.icon("star", svg.paths.star(12, 12, 10))
icons.icon("home", svg.path("M2 11 L12 2 L22 11 V22 H15 V15 H9 V22 H2 Z"))
icons.icon("bell", svg.group(
    svg.path("M6 17 V11 C6 7 8.5 4.5 12 4.5 C15.5 4.5 18 7 18 11 V17 L20 19 H4 Z"),
    svg.circle(12, 21, 2),
))
icons.save("02_icons.woff")
icons.save_css("02_icons.css", font="02_icons.woff")
print(icons.to_css("02_icons.woff").splitlines()[-1])
```

```text
.icon-bell::before { content: "\e003"; }
```

```python
icon_face = icons.typeface()
row = svg.Document(360, 90)
row.rect(0, 0, 360, 90, fill="#0f172a")
for index, char in enumerate(icons.icons.values()):
    row.text(char, x=24 + index * 84, y=66, font_family=icon_face, font_size=56, fill="#fbbf24")
row.embed_fonts()
row.save("02_icons.svg")
row
```

<p align="center"><img src="outputs/08-1.svg" alt="Output of cell 8" width="360"></p>

The cheatsheet lists every icon with its name. The handwriting above it, in a `VStack`, makes one sheet of
both fonts. Next: [10.3 Path effects](../03_path_effects/) makes outlines wobble, dash and taper.

```python
sheet = icons.cheatsheet(columns=4)
sheet.save("02_cheatsheet.svg")
sheet
```

<p align="center"><img src="outputs/10-1.svg" alt="Output of cell 10" width="480"></p>

```python
both = svg.Document()
both += svg.VStack(written, sheet, gap=8, align="center")
both.save("02_fonts.svg")
both
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>
