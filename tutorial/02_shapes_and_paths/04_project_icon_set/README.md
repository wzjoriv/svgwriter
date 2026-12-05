# Project: an icon set

You will build: four matching map icons (a house, a map pin, a route and a cloud) on a 48-unit grid, laid out
on one sheet with their names.

Run it from this folder with ``python icon_set.py``, or open ``icon_set.ipynb``.

Skills from this module: paths (lesson 1), points along a path (lesson 2) and merging and cutting shapes
(lesson 3).

```python
import svgwriter as svg
```

Every icon is drawn on the same 48 by 48 square in one colour, so the set looks like it belongs together.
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

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="96"></p>

**Map pin.** A circle merged with a triangle makes the drop shape, and a smaller circle punches the hole.

```python
head = svg.circle(24, 18, 13)
tip = svg.polygon([(13, 25), (35, 25), (24, 44)])
pin = (head.union(tip) - svg.circle(24, 18, 5)).update(fill=INK)
show(pin)
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="96"></p>

**Route.** A curvy path with a stop every 14 units along it, found with `at_length`. The line is turned into
a filled shape with `stroked`, so the whole icon is filled like the others.

```python
road = svg.path().move_to(8, 40).curve_to(8, 20, 40, 30, 40, 8)
route = road.stroked(4).update(fill=INK)
stops = svg.group(route)
for distance in range(0, int(road.length) + 1, 14):
    spot = road.at_length(distance)
    stops += svg.circle(spot.x, spot.y, 3.5, fill="white", stroke=INK, stroke_width=2)
show(stops)
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="96"></p>

**Cloud.** Three circles and a rounded bar merge into one puffy outline.

```python
cloud = svg.circle(17, 26, 9).union(svg.circle(27, 20, 12), svg.circle(36, 27, 8),
                                    svg.rect(8, 26, 34, 10, rx=5))
cloud.update(fill=INK)
show(cloud)
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="96"></p>

The sheet: each icon in its own tile with its name underneath.

```python
ICONS = {"home": house, "pin": pin, "route": stops, "cloud": cloud}
TILE, GAP = 96, 16
sheet = svg.Document(len(ICONS) * (TILE + GAP) + GAP, TILE + 2 * GAP + 20)
sheet.rect(0, 0, sheet.root.width, sheet.root.height, rx=18, fill="white", stroke="#bfdbfe")
for index, (name, icon) in enumerate(ICONS.items()):
    x = GAP + index * (TILE + GAP)
    sheet.rect(x, GAP, TILE, TILE, rx=16, fill="#eff6ff")
    sheet.add(icon.clone()).scale(1.5).place(x + TILE / 2, GAP + TILE / 2)
    sheet.text(name, x=x + TILE / 2, y=GAP + TILE + 18, font_size=13, text_anchor="middle", fill=INK,
               font_family=FONT)
sheet
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="464"></p>

Save the sheet and each icon as its own small file, ready for a website or an app.
Next: [3.1 Paint](../../03_colour_and_style/01_paint/) fills shapes with gradients, patterns and masks.

```python
sheet.save("04_icon_set.svg")
for name, icon in ICONS.items():
    one = svg.Document(SIZE, SIZE)
    one.add(icon.clone())
    one.save(f"04_icon_{name}.svg")
```
