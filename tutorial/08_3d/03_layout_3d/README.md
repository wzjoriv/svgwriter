# Layout in 3D

You will build: a pile and a shelf of books, a 3D bar chart of a month of running laid out as a grid on
the floor, and a hand of cards fanned out on an arc.

Run it from this folder with ``python layout_3d.py``, or open ``layout_3d.ipynb``.

```python
import svgwriter as svg
from svgwriter import scene3d
```

Layouts are groups that place their children from their sizes, as `HStack`, `VStack` and `Grid` do on
the page (lesson 6.1). They take `gap=` and `align=` too, and center what they hold on their own origin.

## Stacks

`Stack3D` lines nodes up along one axis: `"x"` is a row from left to right, `"y"` a pile from the
bottom up and `"z"` a line from back to front. `align` places them on the other two axes: `"center"`
centers them, `"start"` lines up their bottoms and backs.

```python
COVERS = ["#b91c1c", "#1d4ed8", "#15803d", "#a16207", "#6d28d9"]
SIZES = [(1.0, 0.2, 0.7), (0.9, 0.15, 0.6), (1.1, 0.25, 0.8), (0.8, 0.12, 0.55), (0.95, 0.18, 0.65)]


def books() -> list[scene3d.Mesh]:
    """Five books lying flat, each its own size and color."""
    return [scene3d.box(*size, material=scene3d.Lambert(color)) for size, color in zip(SIZES, COVERS, strict=True)]


shelf = scene3d.World(background="#fafaf9")
pile = shelf.add(scene3d.Stack3D(*books(), axis="y"))
row = shelf.add(scene3d.Stack3D(*(book.rotate_z(90) for book in books()), gap=0.04, align="start"))
row.translate(2.2, 0, 0)
camera = scene3d.PerspectiveCamera(fov=35).orbit(azimuth=15, elevation=20, distance=6, target=(1.1, 0, 0))
scene3d.View3D(shelf, camera, width=480, height=260)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Layout in 3D" width="480"></p>

The books on the right were turned on their spines first: a layout places each child where its turned
shape really is, and `align="start"` stands them all on one line.

## Grids

`Grid3D` fills rows of `columns` cells. With `plane="xz"`, the default, the grid lies on the floor with
rows from back to front, so a table of numbers becomes a bar chart: one box per day, as tall as the
kilometers run that day. `align="start"` lines up the bottoms.

```python
KILOMETERS = [
    [5, 0, 7, 0, 5, 12, 0],
    [6, 0, 8, 0, 5, 14, 3],
    [6, 4, 8, 0, 6, 16, 0],
    [7, 0, 9, 4, 6, 21, 0],
]
SCALE = 0.12
BAR, LIGHT, REST = scene3d.Lambert("#f97316"), scene3d.Lambert("#fdba74"), scene3d.Lambert("#e7e5e4")


def day(km: float) -> scene3d.Mesh:
    """A bar for one day: tall and bright for a long run, a thin gray tile for a rest day."""
    if km == 0:
        return scene3d.box(0.4, 0.02, 0.4, material=REST)
    return scene3d.box(0.4, km * SCALE, 0.4, material=BAR if km >= 10 else LIGHT)


runs = scene3d.World(background="#fafaf9")
chart = runs.add(scene3d.Grid3D(*(day(km) for week in KILOMETERS for km in week), columns=7, gap=0.3,
                                align="start"))
(_, lowest, _), _ = chart.bounds
chart.translate(0, -lowest, 0)
runs.add(scene3d.plane(6.4, 4, material=scene3d.Lambert("#d6d3d1", double_sided=True)))
camera = scene3d.PerspectiveCamera(fov=35).orbit(azimuth=-25, elevation=30, distance=9, target=(0, 0.5, 0))
chart_view = scene3d.View3D(runs, camera, width=480, height=300)
chart_view
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Layout in 3D" width="480"></p>

`chart.bounds` gives the lowest and highest corners of everything in the layout; moving the chart up
by its lowest point sets every bar on the floor.

## Arcs

`Arc3D` sets nodes along an arc about an axis, each turned to face out. `axis="z"` holds the arc up
facing the front, like a hand of cards; `step` is the angle between neighbors and `radius` how far
out from the center they sit. `span=360` would space them around a full circle. A child keeps its own
transform inside its slot, so each card also moves a little towards us, over the one before it.

```python
SUITS = ["#dc2626", "#0f172a", "#dc2626", "#0f172a", "#dc2626"]
hand = scene3d.World(background="#14532d")
cards = [scene3d.box(0.7, 1.0, 0.01, material=scene3d.Lambert("#fefce8", ambient=0.8)) for _ in SUITS]
fan = hand.add(scene3d.Arc3D(*cards, axis="z", radius=1.6, step=12))
for index, (card, color) in enumerate(zip(cards, SUITS, strict=True)):
    card.translate(0, 0, index * 0.03)
    card.add(scene3d.box(0.2, 0.2, 0.02, material=scene3d.Flat(color))).rotate_z(45)
front = scene3d.PerspectiveCamera(fov=35).orbit(elevation=10, distance=5, target=(0, 1.2, 0))
scene3d.View3D(hand, front, width=480, height=260)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Layout in 3D" width="480"></p>

Layouts arrange again whenever they are drawn, so changing `gap`, `step` or a child moves the rest.
Here the hand opens wider.

```python
fan.step = 22
opened = scene3d.View3D(hand, front, width=480, height=260)
opened
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Layout in 3D" width="480"></p>

Save the chart and the open hand. Next: [8.4 Project: podium](../04_project_podium/) puts these
together in a turning scene.

```python
if __name__ == "__main__":
    for name, view in (("chart", chart_view), ("hand", opened)):
        doc = svg.Document(480, view.bbox.height)
        doc.add(view)
        doc.save(f"03_{name}.svg")
```
