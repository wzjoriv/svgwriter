# Project: an icon set

You will build: four matching map icons (a house, a map pin, a route and a cloud) on a 48-unit grid, laid out
on one sheet with their names.

Run it from this folder with ``python icon_set.py``, or open ``icon_set.ipynb``.

Skills from this module: paths (lesson 1), points along a path (lesson 3) and merging and cutting shapes
(lesson 4).

```python
import svgwriter as svg
```

Every icon is drawn on the same 48 by 48 square in one color, so the set looks like it belongs together.
`show` puts one icon on a tile so you can look at it alone.

```python
SIZE, INK = 48, "#1e3a8a"
FONT = "Arial, Helvetica, sans-serif"


def show(icon: svg.Element) -> svg.Document:
    """One icon on a light tile, twice its size."""
    tile = svg.Document(SIZE * 2, SIZE * 2)
    tile.rect(0, 0, SIZE * 2, SIZE * 2, rx=16, fill="#eff6ff")
    tile.add(icon.clone()).scale(1.5).place(SIZE, SIZE)
    return tile
```

**House.** A path drawn corner by corner: up the wall, over the roof, down again, with a door cut out.

```python
house = (svg.path().move_to(6, 22).line_to(24, 6).line_to(42, 22).line_to(38, 22).line_to(38, 42)
         .line_to(10, 42).line_to(10, 22).close())
house = (house - svg.rect(20, 28, 8, 14)).update(fill=INK)
show(house)
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Project: an icon set" width="96"></p>

**Map pin.** A circle merged with a triangle makes the drop shape, and a smaller circle punches the hole.

```python
head = svg.circle(24, 18, 13)
tip = svg.polygon([(13, 25), (35, 25), (24, 44)])
pin = (head.union(tip) - svg.circle(24, 18, 5)).update(fill=INK)
show(pin)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: an icon set" width="96"></p>

**Route.** A curvy path with four evenly spaced stops, found with `at_length`. The line is turned into
a filled shape with `stroked`, so the whole icon is filled like the others.

```python
road = svg.path().move_to(8, 40).curve_to(8, 20, 40, 30, 40, 8)
route = road.stroked(4).update(fill=INK)
stops = svg.group(route)
for index in range(4):
    spot = road.at_length(road.length * index / 3)
    stops += svg.circle(spot, r=3.5, fill="white", stroke=INK, stroke_width=2)
show(stops)
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: an icon set" width="96"></p>

**Cloud.** Three circles and a bar between them merge into one puffy outline with a flat bottom.

```python
cloud = svg.circle(16, 28, 8).union(svg.circle(26, 22, 11), svg.circle(34, 28, 8), svg.rect(16, 24, 18, 12))
cloud.update(fill=INK)
show(cloud)
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Project: an icon set" width="96"></p>

The sheet: each icon in its own tile with its name underneath. The first tile sits `GAP` in from the
sheet's top-left corner and each next one goes `GAP` right of the one before.

```python
ICONS = {"home": house, "pin": pin, "route": stops, "cloud": cloud}
TILE, GAP = 96, 16
SHEET_WIDTH, SHEET_HEIGHT = len(ICONS) * (TILE + GAP) + GAP, TILE + 2 * GAP + 20
sheet = svg.Document(SHEET_WIDTH, SHEET_HEIGHT)
frame = sheet.rect(width=SHEET_WIDTH, height=SHEET_HEIGHT, rx=18, fill="white", stroke="#bfdbfe")
tile = None
for name, icon in ICONS.items():
    previous, tile = tile, sheet.rect(width=TILE, height=TILE, rx=16, fill="#eff6ff")
    if previous is None:
        tile.align(frame, "top_left", offset=(GAP, GAP))
    else:
        tile.right_of(previous, gap=GAP)
    sheet.add(icon.clone()).scale(1.5).place(tile.center)
    sheet.text(name, font_size=13, fill=INK, font_family=FONT).below(tile, gap=6)
sheet
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Project: an icon set" width="464"></p>

Save the sheet and each icon as its own small file, ready for a website or an app.
Next: [3.1 Paint](../../03_colour_and_style/01_paint/) fills shapes with gradients, patterns and masks.

```python
sheet.save("06_icon_set.svg")
for name, icon in ICONS.items():
    one = svg.Document(SIZE, SIZE)
    one.add(icon.clone())
    one.save(f"05_icon_{name}.svg")
```
