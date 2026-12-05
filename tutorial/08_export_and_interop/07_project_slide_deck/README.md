# Project: a slide deck

You will build: a four-slide talk about a field trip, with a map, a matplotlib chart and a formula, saved as
one PowerPoint deck, one PDF and a contact sheet of all slides.

Run it from this folder with ``python slide_deck.py``, or open ``slide_deck.ipynb``. The PowerPoint file needs
``pip install "pysvgwriter[office]"``; the chart slide needs matplotlib and the formula needs ``[math]``.

Skills from this module: formats (lesson 1), PowerPoint (lesson 3), formulas (lesson 4), charts
(lesson 5) and maps (lesson 6).

```python
import importlib.util

import svgwriter as svg
```

Every slide starts from the same function, so the deck looks like one piece. Slides are 16:9.

```python
WIDTH, HEIGHT = 480, 270


def slide(title: str, subtitle: str = "") -> svg.Document:
    """An empty slide with a title, a subtitle and a coloured edge."""
    doc = svg.Document(WIDTH, HEIGHT, theme="light")
    doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
    doc.rect(0, 0, 8, HEIGHT).as_role("shape")
    doc.text(title, x=32, y=52).as_role("title")
    if subtitle:
        doc.text(subtitle, x=32, y=76).as_role("caption")
    return doc


cover = slide("Our trip to Pebble Island", "Class 4B, spring field trip")
cover += svg.paths.star(410, 190, 40, 18)
cover
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="480"></p>

A map slide drawn from GeoJSON, as in lesson 6. The island and its towns share one scale in one group,
so placing the group keeps every town where it belongs.

```python
ISLAND = [[0, 0], [3, -0.4], [5.5, 0.6], [6, 2.6], [4.4, 4.2], [1.6, 3.8], [-0.3, 2.2], [0, 0]]
TOWNS = (("Northport", [2.0, 3.5]), ("Mill End", [4.9, 0.9]), ("Saltby", [1.0, 0.6]))
SCALE = 26
where = slide("Where we went", "Three days, three towns")
island = svg.group(svg.geo.draw({"type": "Polygon", "coordinates": [ISLAND]}, scale=SCALE).update(
    fill="#bbf7d0", stroke="#15803d"))
for name, spot in TOWNS:
    town = island.add(svg.geo.draw({"type": "Point", "coordinates": spot}, scale=SCALE, radius=5))
    town.update(fill="#b91c1c")
    island.add(svg.text(name, x=town.center.x + 9, y=town.center.y + 4, font_size=11).as_role("text"))
where.add(island).place(WIDTH / 2, 175)
where
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

A chart slide: a matplotlib figure added like any shape. Without matplotlib the slide draws its own bars.

```python
BIRDS = {"gulls": 34, "herons": 6, "terns": 18, "puffins": 11}
seen = slide("Birds we counted")
if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(4.2, 1.9))
    ax.bar(list(BIRDS), list(BIRDS.values()), color="#0f766e")
    ax.spines[["top", "right"]].set_visible(False)
    seen.add(fig).place(WIDTH / 2, 160)
    plt.close(fig)
else:
    for index, count in enumerate(BIRDS.values()):
        seen.rect(60 + index * 100, 240 - 4 * count, 60, 4 * count).as_role("box")
seen
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

A formula slide: how fast the tide rose. With LaTeX missing, the formula is written as plain text.

```python
tide = slide("How fast the tide rose", "metres per hour")
try:
    tide.add(svg.latex(r"v = \frac{\Delta h}{\Delta t} = \frac{2.4\,\mathrm{m}}{6\,\mathrm{h}} = 0.4",
                       display=True).scale(1.8).place(WIDTH / 2, 170))
except Exception:  # noqa: BLE001 - no LaTeX on this computer
    tide.text("v = 2.4 m / 6 h = 0.4 m/h", x=WIDTH / 2, y=170, text_anchor="middle").as_role("title")
tide
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

A contact sheet of the four slides in a `Grid`, to check the whole deck at a glance.

```python
DECK = [cover, where, seen, tide]
sheet = svg.Document()
sheet += svg.Grid(*(svg.Image(page.rasterize(scale=2), width=WIDTH, height=HEIGHT) for page in DECK), columns=2,
                  gap=10, padding=10, background=svg.rect(0, 0, 1, 1, fill="#e2e8f0"))
sheet
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="480"></p>

Save the deck: one PDF page and one PowerPoint slide per document, every shape still editable.
Next: [9.1 Projects](../../09_capstone/01_projects/) starts a whole design project from the command line.

```python
if __name__ == "__main__":
    sheet.save("07_contact_sheet.svg")
    svg.export.save(DECK, "07_field_trip.pdf")
    if importlib.util.find_spec("pptx") is not None:
        svg.export.save(DECK, "07_field_trip.pptx")
```
