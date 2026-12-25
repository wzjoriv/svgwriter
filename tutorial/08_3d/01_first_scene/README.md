# Your first 3D scene

You will build: a little still life of a table with a ball and a block on it, seen through a camera and
framed on a card with a caption, all as vector SVG.

Run it from this folder with ``python first_scene.py``, or open ``first_scene.ipynb``. 3D needs the extra:
``pip install "pysvgwriter[3d]"``.

```python
import svgwriter as svg
from svgwriter import scene3d
```

Everything 3D lives in `svg.scene3d`. A shape on its own already shows a picture: here a sphere, seen
from the front.

```python
scene3d.sphere(0.5)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Your first 3D scene" width="199"></p>

## The world

A `World` holds the things in a scene. Its y axis points up, x to the right and z towards you, and
lengths are whatever you like: here a unit is about a meter. The primitives `box`, `sphere` and `plane`
all sit centered on the origin, so `translate` moves each one into place. `world.add` returns what it
added, so the move goes on the same line.

A material paints a mesh. `Lambert` is matte: faces turned to the light are bright, faces turned away
keep a share of their color. `Flat` paints every face one color.

```python
WOOD = scene3d.Lambert("#b7794a")
FLOOR = scene3d.Lambert("#d6d3d1", double_sided=True)

world = scene3d.World(background="#f5f5f4")
world.add(scene3d.plane(5, 5, material=FLOOR))
world.add(scene3d.box(0.6, 0.6, 0.6, material=scene3d.Lambert("#2563eb"))).translate(-1.4, 0.3, 0.6).rotate_y(25)
world
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Your first 3D scene" width="216"></p>

## Groups

A `Group3D` holds parts that move together. The table is a top and four legs, built around its own
origin on the floor; turning the group turns the whole table.

```python
table = scene3d.Group3D(name="table")
table.add(scene3d.box(1.6, 0.08, 0.9, material=WOOD)).translate(0, 0.76, 0)
for x in (-0.72, 0.72):
    for z in (-0.37, 0.37):
        table.add(scene3d.box(0.07, 0.72, 0.07, material=WOOD)).translate(x, 0.36, z)
world.add(table).rotate_y(-15)
table.add(scene3d.sphere(0.18, material=scene3d.Lambert("#dc2626"))).translate(-0.4, 0.98, 0.1)
table.add(scene3d.box(0.3, 0.3, 0.3, material=scene3d.Flat("#facc15"))).translate(0.35, 0.95, -0.1)
world
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Your first 3D scene" width="216"></p>

The ball and the block were added to the table, so they turn with it. The yellow block is `Flat`: no
side is darker than another, so it reads as a shape cut from paper.

## The camera

A camera says where you look from. `orbit` stands it on a sphere around a target point: `azimuth` turns
it around (0 is the front, 90 the right), `elevation` raises it and `distance` steps it back.
`PerspectiveCamera(fov=40)` sees like an eye, with a 40 degree field of view.

```python
camera = scene3d.PerspectiveCamera(fov=40).orbit(azimuth=30, elevation=22, distance=5, target=(0, 0.6, 0))
```

## Into a document

`View3D` renders the world from the camera into a box of the size you give. The result is an ordinary
group of paths, one per face you can see, so it places, aligns and saves like any other element. Here it
sits on a card under a caption.

```python
card = svg.Document(480, 360)
card.rect(0, 0, 480, 360, fill="#fafaf9")
view = card.add(scene3d.View3D(world, camera, width=440, height=280)).translate(20, 20)
card.text("Still life with a table", x=240, y=330, font_size=20, fill="#292524", text_anchor="middle")
card
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Your first 3D scene" width="480"></p>

The view is flat SVG now: `view.faces` lists its face paths. It draws the world as it is when shown or
saved, so moving `camera` would turn the card's view too. To see the scene from another side and keep the
card as it is, look through a copy of the camera.

```python
side = camera.clone().orbit(azimuth=-60)
scene3d.View3D(world, side, width=440, height=280, background="#fafaf9")
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Your first 3D scene" width="457"></p>

Save the card. Next: [8.2 Cameras, materials and labels](../02_cameras_and_labels/) looks
through other cameras and puts labels on things in the world.

```python
if __name__ == "__main__":
    card.save("01_still_life.svg")
```
