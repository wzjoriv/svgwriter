# Project: a slide deck

You will build: a six-slide talk about a school trip to a mountain, with full-bleed photos, a map, a big
number, a matplotlib chart, a formula and a quote, saved as one PowerPoint deck, one PDF and a contact sheet.

Run it from this folder with ``python slide_deck.py``, or open ``slide_deck.ipynb``. The PowerPoint file needs
``pip install "pysvgwriter[office]"``; the chart slide needs matplotlib and the formula needs ``[math]``.
The photos in ``assets/`` are public domain (CC0) from Wikimedia Commons: "Mount Fuji from Mount Tonmaku" by
Alpsdake and "Roppongi at night seen from Shibuya Stream" by Syced; see ``assets/CREDITS.md``.

Skills from this module: formats (lesson 1), PowerPoint (lesson 3), formulas (lesson 4), charts
(lesson 5) and maps (lesson 6).

```python
import importlib.util

import svgwriter as svg
```

Every slide starts from the same few pieces, so the deck looks like one piece: two background colours (white
and near-black), one bright blue accent, a small label in capitals above each bold headline, and wide margins. Slides are 16:9.

```python
WIDTH, HEIGHT, MARGIN = 480, 270, 36
INK, PAPER, ACCENT, MUTED = "#0b0f19", "#ffffff", "#2563eb", "#6b7280"
FONT = "Helvetica, Arial, sans-serif"


def slide(background: str = PAPER) -> svg.Document:
    """An empty 16:9 slide painted one colour."""
    doc = svg.Document(WIDTH, HEIGHT)
    doc.rect(0, 0, WIDTH, HEIGHT, fill=background)
    return doc


def headline(doc: svg.Document, label: str, *lines: str, y: float = 64, color: str = INK,
             size: float = 30, accent: str = ACCENT) -> svg.Text:
    """A small label in capitals in the *accent* colour, then one bold line of headline per string, each under the one before.

    Returns the last line, so more text can go under it.
    """
    above = doc.text(label.upper(), x=MARGIN, y=y, font_family=FONT, font_size=9, font_weight="bold",
                     letter_spacing=2, fill=accent)
    gap = 10
    for line in lines:
        above = doc.text(line, font_family=FONT, font_size=size, font_weight="bold", letter_spacing=-0.5,
                         fill=color).below(above, gap=gap, align="left")
        gap = 4
    return above


def photo(path: str, width: float, height: float, *, x: float = 0, focus: float = 0.5) -> svg.Image:
    """A photo cropped to *width* by *height* (no stretching), *focus* picking how far down the crop sits."""
    pixels = svg.Image.open(path).rgba()
    rows, cols = pixels.shape[:2]
    keep_rows, keep_cols = min(rows, round(cols * height / width)), min(cols, round(rows * width / height))
    top, left = round((rows - keep_rows) * focus), (cols - keep_cols) // 2
    return svg.Image(pixels[top:top + keep_rows, left:left + keep_cols], x, 0, width, height)
```

The title slide: a full-bleed photo, darkened on the left by a gradient that fades to clear, so the white
headline reads well and the mountain stays bright. The label above it is a pale blue, so it reads on the photo.

```python
cover = slide(INK)
cover += photo("assets/fuji.jpg", WIDTH, HEIGHT, focus=0.35)
shade = svg.LinearGradient(svg.Stop(0, INK, 0.85), svg.Stop(0.6, INK, 0.25), svg.Stop(1, INK, 0))
cover.rect(0, 0, WIDTH, HEIGHT, fill=shade)
headline(cover, "Class 4B  ·  Spring field trip", "Three days", "on the mountain", y=124, color="white", size=34,
         accent="#93c5fd")
cover.text("April 2026", x=MARGIN, y=HEIGHT - 24, font_family=FONT, font_size=10, fill="#d1d5db")
cover
```

<p align="center"><img src="outputs/05-1.png" alt="Output of cell 5" width="480"></p>

A map slide drawn from GeoJSON, as in lesson 6. The island and its towns share one scale in one group,
so placing the group keeps every town where it belongs.

```python
ISLAND = [[0, 0], [3, -0.4], [5.5, 0.6], [6, 2.6], [4.4, 4.2], [1.6, 3.8], [-0.3, 2.2], [0, 0]]
TOWNS = (("Northport", [2.0, 3.5]), ("Mill End", [4.9, 0.9]), ("Saltby", [1.0, 0.6]))
SCALE = 30
where = slide()
title = headline(where, "The route", "Where", "we went")
where.text("Three days, three towns.", font_family=FONT, font_size=12,
           fill=MUTED).below(title, gap=14, align="left")
island = svg.group(svg.geo.draw({"type": "Polygon", "coordinates": [ISLAND]}, scale=SCALE).update(
    fill="#e5e7eb", stroke="none"))
for name, spot in TOWNS:
    town = island.add(svg.geo.draw({"type": "Point", "coordinates": spot}, scale=SCALE, radius=4))
    town.update(fill=ACCENT)
    label = island.add(svg.text(name, font_family=FONT, font_size=10, font_weight="bold", fill=INK))
    label.right_of(town, gap=4)
where.add(island).place(330, 140)
where
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

A big-number slide: one figure, as large as the slide allows, and one quiet line to explain it. The unit
goes just after the number, wherever its `bbox` ends.

```python
stat = slide(INK)
headline(stat, "Day two")
number = stat.text("1,400", x=MARGIN - 4, y=176, font_family=FONT, font_size=118, font_weight="bold",
                   letter_spacing=-4, fill="white")
stat.text("m", x=number.bbox.right + 10, y=176, font_family=FONT, font_size=48, font_weight="bold", fill=ACCENT)
stat.text("metres we climbed on the second day, from the lake to the top hut.", x=MARGIN, y=214,
          font_family=FONT, font_size=12, fill="#9ca3af")
stat
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

A chart slide: a matplotlib figure added like any shape. The bars are grey, with the biggest count in the
accent colour. Without matplotlib the slide draws its own bars.

```python
BIRDS = {"gulls": 34, "terns": 18, "puffins": 11, "herons": 6}
seen = slide()
headline(seen, "What we saw", "Birds", "we counted")
colors = [ACCENT if count == max(BIRDS.values()) else "#d1d5db" for count in BIRDS.values()]
if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams["font.sans-serif"] = ["Helvetica", "Arial", "DejaVu Sans"]
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3.2, 2.4))
    ax.bar(list(BIRDS), list(BIRDS.values()), color=colors, width=0.6)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(left=False, labelleft=False, colors="#374151")
    for index, count in enumerate(BIRDS.values()):
        ax.text(index, count + 1, str(count), ha="center", fontsize=11, fontweight="bold", color="#0b0f19")
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    seen.add(fig).place(340, 140)
    plt.close(fig)
else:
    for index, (count, color) in enumerate(zip(BIRDS.values(), colors, strict=True)):
        seen.rect(240 + index * 52, 230 - 5 * count, 36, 5 * count, fill=color)
seen
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>

A formula slide: how fast we climbed. With LaTeX missing, the formula is written as plain text.

```python
speed = slide()
headline(speed, "The maths", "How fast", "we climbed")
try:
    speed.add(svg.latex(r"v = \frac{\Delta h}{\Delta t} = \frac{1400\,\mathrm{m}}{7\,\mathrm{h}} = 200\,"
                        r"\mathrm{m/h}", display=True).scale(1.5).place(330, 140))
except Exception:  # noqa: BLE001 - no LaTeX on this computer
    speed.text("v = 1400 m / 7 h = 200 m/h", font_family=FONT, font_size=18, fill=INK).center = (330, 140)
speed
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="480"></p>

A quote slide: a photo fills the left half, the quote sits on the dark right half, 28 units from the photo,
each line under the one before.

```python
said = slide(INK)
picture = said.add(photo("assets/tokyo.jpg", WIDTH / 2, HEIGHT))
above = said.text("“", font_family="Georgia, serif", font_size=64, fill=ACCENT)
above.top_left = picture.top_right + (28, 76)
for line in ("The city lights", "looked like stars", "turned upside down."):
    above = said.text(line, font_family="Georgia, serif", font_size=19, fill="white").below(above, gap=4,
                                                                                            align="left")
said.text("MIA, AGE 9  ·  OUR LAST NIGHT", font_family=FONT, font_size=8, font_weight="bold", letter_spacing=2,
          fill="#9ca3af").below(above, gap=22, align="left")
said
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="480"></p>

A contact sheet of the six slides in a `Grid`, to check the whole deck at a glance. Each slide is a whole
document and goes into the grid as it is.

```python
DECK = [cover, where, stat, seen, speed, said]
sheet = svg.Document()
sheet += svg.Grid(*DECK, columns=2, gap=12, padding=12, fill="#d1d5db")
sheet
```

```text
C:\Users\josue\AppData\Local\Temp\claude\a9c2ec8ea6125d6d\48f10516-b408-4e4c-a73f-d589be936d12\scratchpad\wt-api2\svgwriter\_internal\_drawable.py:190: ComponentWarning: Grid was changed by another program after svgwriter saved it; it opened as a plain Group so nothing changes.
  root = parse(markup)
```

<p align="center"><img src="outputs/17-1.png" alt="Output of cell 17" width="480"></p>

Save the deck: one PDF page and one PowerPoint slide per document, every shape and line of text still
editable. Next: [9.1 Projects](../../09_capstone/01_projects/) starts a whole design project from
the command line.

```python
if __name__ == "__main__":
    sheet.save("07_contact_sheet.svg")
    svg.Document.save_all(DECK, "07_field_trip.pdf")
    if importlib.util.find_spec("pptx") is not None:
        svg.Document.save_all(DECK, "07_field_trip.pptx")
```
