# Cameras, materials and labels

You will build: a row of shaded balls, the same street seen through a wide lens, a long lens and an
isometric camera, and a labeled map of a tiny town whose labels sit on the houses they name.

Run it from this folder with ``python cameras_and_labels.py``, or open ``cameras_and_labels.ipynb``.

```python
import svgwriter as svg
from svgwriter import scene3d
```

## Light and materials

A scene has one key light, above, to the left of and in front of the camera, so it always shows the
shapes well. A `Lambert` face turned to it shows its full color; a face turned away keeps the `ambient`
share. A low ambient gives hard, dramatic shading, a high one soft and even shading. `opacity` makes a
material see-through.

```python
balls = scene3d.World(background="#0f172a")
for index, ambient in enumerate((0.05, 0.35, 0.7)):
    balls.add(scene3d.sphere(0.4, material=scene3d.Lambert("#38bdf8", ambient=ambient))).translate(index - 1, 0, 0)
balls.add(scene3d.box(3.2, 0.9, 0.9, material=scene3d.Lambert("white", opacity=0.15)))
front = scene3d.PerspectiveCamera(fov=30).orbit(elevation=10, distance=6)
scene3d.View3D(balls, front, width=480, height=180)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Cameras, materials and labels" width="480"></p>

## A tiny town

The houses need roofs, and there is no roof primitive, so we make one. A `Mesh` is a list of corners and
a list of faces, each face the indices of its corners in counter-clockwise order as seen from outside.
Faces may have any number of corners. A roof is a prism: a triangle at each end and a four-cornered slope on
each side. (`scene3d.extrude([(-x, 0), (x, 0), (0, rise)], depth)` makes the same shape from its end outline;
building it by hand shows what a mesh is.)

```python
def roof(width: float, depth: float, rise: float, color: str) -> scene3d.Mesh:
    """A gabled roof *width* wide and *depth* deep, its base on y = 0 and its ridge *rise* above it."""
    x, z = width / 2, depth / 2
    corners = [(-x, 0, z), (x, 0, z), (0, rise, z), (-x, 0, -z), (x, 0, -z), (0, rise, -z)]
    faces = [(0, 1, 2), (4, 3, 5), (1, 4, 5, 2), (3, 0, 2, 5)]
    return scene3d.Mesh(corners, faces, material=scene3d.Lambert(color))


def house(name: str, width: float, height: float, wall: str, top: str) -> scene3d.Group3D:
    """A box of a house with a roof, standing on the floor."""
    building = scene3d.Group3D(name=name)
    building.add(scene3d.box(width, height, 1, material=scene3d.Lambert(wall))).translate(0, height / 2, 0)
    building.add(roof(width + 0.1, 1.1, 0.45, top)).translate(0, height, 0)
    return building


town = scene3d.World(background="#f8fafc")
town.add(scene3d.plane(7, 5, material=scene3d.Lambert("#bbf7d0", double_sided=True)))
town.add(scene3d.box(7, 0.02, 0.8, material=scene3d.Lambert("#94a3b8"))).translate(0, 0.01, 0.6)
town.add(house("Library", 1.6, 1.2, "#fde68a", "#b91c1c")).translate(-2, 0, -0.6)
town.add(house("Café", 1.0, 0.8, "#fecaca", "#7c2d12")).translate(0, 0, -0.6)
town.add(house("School", 1.4, 1.6, "#bfdbfe", "#334155")).translate(2, 0, -0.6)
for x in (-2.6, -1.2, 1.0, 2.7):
    town.add(scene3d.sphere(0.25, segments=16, rings=8, material=scene3d.Lambert("#16a34a"))).translate(x, 0.3, 1.6)
```

## Cameras

A `PerspectiveCamera` with a wide field of view, close up, stretches depth: near things look big. A
narrow one from far away, like a long lens, flattens the street. An `OrthographicCamera` keeps sizes and
parallel lines: from 45 degrees around and 35.264 degrees up it gives an isometric view, the classic
look of maps and technical drawings. Its `height` is how much of the world fits in the view, top to
bottom.

```python
wide = scene3d.PerspectiveCamera(fov=75).orbit(azimuth=20, elevation=25, distance=5, target=(0, 0.5, 0))
long = scene3d.PerspectiveCamera(fov=18).orbit(azimuth=20, elevation=25, distance=18, target=(0, 0.5, 0))
iso = scene3d.OrthographicCamera(height=6.5).orbit(azimuth=45, elevation=35.264, distance=20, target=(0, 0.5, 0))

lenses = svg.Document(720, 200)
for index, camera in enumerate((wide, long, iso)):
    lenses.add(scene3d.View3D(town, camera, width=230, height=200)).translate(index * 245, 0)
lenses
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Cameras, materials and labels" width="480"></p>

## Labels on the world

Text in a 3D view is best kept flat, so it stays sharp and selectable. `view.project(point)` tells where
a point of the world shows on the page, in the coordinates of the view's parent. Each label sits above a
point just over its roof, joined to it by a short line. `town[name]` finds a node by its name, and
`node.world_point(y="end")` is the middle of the top of its box in the world.

```python
map_card = svg.Document(560, 400)
view = map_card.add(scene3d.View3D(town, iso, width=560, height=400))
for name in ("Library", "Café", "School"):
    x, top, z = town[name].world_point(y="end")
    tip = view.project((x, top + 0.1, z))
    map_card.line(tip.x, tip.y, tip.x, tip.y - 30, stroke="#334155", stroke_width=1.5)
    map_card.circle(tip.x, tip.y, 3, fill="#334155")
    map_card.text(name, x=tip.x, y=tip.y - 36, font_size=16, font_weight="bold", fill="#0f172a",
                  text_anchor="middle")
map_card
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Cameras, materials and labels" width="480"></p>

Turn the camera and render again, and `project` follows: the labels stay on their houses from any side.

## Labels and shadows in the world

A label can also live in the world. `scene3d.Label3D` is flat text placed like any node; it turns to
face the camera and paints with the faces, so a house in front hides it, while `on_top=True` keeps it over
everything. A `Ground` gives the world a level that catches shadows: `"planar"` casts each shape along
the light, `"contact"` puts a soft spot under each object. `light=` fixes the light in the world, so the
shadows fall the same way from any side.

```python
shadowed = scene3d.World(background="#f8fafc", ground=scene3d.Ground(blur=3))
shadowed.add(scene3d.plane(5, 3, material=scene3d.Lambert("#e2e8f0")))
shadowed.add(scene3d.box(0.9, 1.2, 0.9, radius=0.05, material=scene3d.Lambert("#f97316"))).translate(-1.2, 0.6, 0)
shadowed.add(scene3d.sphere(0.45, material=scene3d.Lambert("#38bdf8"))).translate(0.2, 0.9, 0.3)
shadowed.add(scene3d.text("Hi", depth=0.2, size=0.9, font_weight="bold",
                          material=scene3d.Lambert("#a855f7"))).translate(1.5, 0.35, -0.3)
shadowed.add(scene3d.Label3D("tower", size=0.3)).translate(-1.2, 1.5, 0)
shadowed.add(scene3d.Label3D("always seen", size=0.25, on_top=True, color="#be123c")).translate(0.2, 0.4, -0.9)
sunny = scene3d.PerspectiveCamera(fov=40).orbit(azimuth=25, elevation=30, distance=6.5, target=(0, 0.5, 0))
scene3d.View3D(shadowed, sunny, width=560, height=300, light=(-0.8, 1, 0.3))
```

<p align="center"><img src="outputs/11-1.png" alt="Figure 4 of Cameras, materials and labels" width="480"></p>

Save the map. Next: [8.3 Layout in 3D](../03_layout_3d/) lines things up in rows, grids and
circles.

```python
if __name__ == "__main__":
    lenses.save("02_lenses.svg")
    map_card.save("02_town_map.svg")
```
