# Project: a podium

You will build: the winners' podium of a school science fair, three steps with a medal ball on each, a
ring of lights around it and the winners' names floating over their places, as the camera circles the
stage. Saved as a GIF and as a still SVG.

Run it from this folder with ``python podium.py``, or open ``podium.ipynb``.

Skills from this module: worlds, groups and materials (lesson 1), cameras and labels placed with
`project` (lesson 2), and layouts in 3D (lesson 3). The scene comes from lesson 7.3.

```python
import math

import svgwriter as svg
from svgwriter import scene3d
```

The winners, in the order they stand from left to right: second, first, third. Each has a step height
and a medal color.

```python
WIDTH, HEIGHT = 480, 320
NIGHT, INK, FONT = "#0f172a", "#f8fafc", "Arial, Helvetica, sans-serif"
WINNERS = [
    ("Priya", "2", 0.8, "#cbd5e1"),
    ("Tomás", "1", 1.2, "#facc15"),
    ("Mei", "3", 0.5, "#d97706"),
]
```

The stage: the steps in a `Stack3D` row standing on one line (`align="start"`), and a ring of small lamps
around them with `Arc3D` and `span=360`. A medal ball rests on each step: added to the step, it moves
wherever the layout puts the step. The stack centers itself on the origin, so its bottom is below it;
rather than lift the steps, the floor and the lamps go down to meet them.

```python
def stage() -> scene3d.World:
    """The podium, its medals and the ring of lamps on a dark floor."""
    world = scene3d.World(background=NIGHT)
    steps = world.add(scene3d.Stack3D(align="start"))
    for name, _, height, medal in WINNERS:
        step = steps.add(scene3d.box(1, height, 1, name=name, material=scene3d.Lambert("#e2e8f0")))
        step.add(scene3d.sphere(0.2, segments=20, rings=10, material=scene3d.Lambert(medal))).translate(0, height / 2 + 0.2, 0)
    (_, floor, _), _ = steps.bounds
    world.add(scene3d.plane(7, 7, material=scene3d.Lambert("#1e293b", double_sided=True))).translate(0, floor, 0)
    lamps = scene3d.Arc3D(*(scene3d.sphere(0.08, segments=8, rings=4, material=scene3d.Flat("#fde68a"))
                            for _ in range(16)), radius=2.6, span=360)
    world.add(lamps).translate(0, floor + 0.08, 0)
    return world


world = stage()
world
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Project: a podium" width="204"></p>

The scene draws the stage once in `build` and, at each moment, `step` turns the camera a little further
round and renders a new view in its place. A view renders once, when made, so the old one is cleared
from its group and a new one added. The names are flat text, moved with `project` to a point over each
medal, and the place numbers sit on the front of the steps. A step's `bounds` are in its parent's
coordinates, the stack's, which here are the world's as well, since the stack itself never moves.

```python
class Podium(svg.video.Scene):
    width, height, fps, duration = WIDTH, HEIGHT, 10, 6.0
    loop = True

    def build(self, doc: svg.Document) -> None:
        self.world = stage()
        self.camera = scene3d.PerspectiveCamera(fov=40)
        self.stage = doc.group()
        self.labels = []
        for name, place, _, _ in WINNERS:
            (low_x, _, low_z), (high_x, top, high_z) = self.world[name].bounds
            middle_x, middle_z = (low_x + high_x) / 2, (low_z + high_z) / 2
            (_, bottom, _), _ = self.world[name].bounds
            label = doc.text(name, font_size=16, font_weight="bold", fill=INK, font_family=FONT,
                             text_anchor="middle")
            number = doc.text(place, font_size=22, font_weight="bold", fill=NIGHT, font_family=FONT,
                              text_anchor="middle", dominant_baseline="central")
            self.labels.append((label, (middle_x, top + 0.15, middle_z)))
            self.labels.append((number, (middle_x, bottom + 0.25, high_z)))
        doc.text("Science fair winners", x=WIDTH / 2, y=30, font_size=20, fill=INK, font_family=FONT,
                 text_anchor="middle")

    def step(self, seconds: float) -> None:
        azimuth = 40 * math.sin(2 * math.pi * seconds / self.duration)
        self.camera.orbit(azimuth=azimuth, elevation=22, distance=5.6, target=(0, 0, 0))
        self.stage.clear()
        view = self.stage.add(scene3d.View3D(self.world, self.camera, width=WIDTH, height=HEIGHT))
        for text, point in self.labels:
            spot = view.project(point)
            text.x, text.y = spot.x, spot.y


podium = Podium()
podium.snapshot(0.0)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: a podium" width="480"></p>

The camera swings 40 degrees to each side and back, so the place numbers on the fronts of the steps stay
in sight. Here it is at the far right of its swing.

```python
podium.snapshot(1.5)
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: a podium" width="480"></p>

Save a GIF and a still SVG. Next: [9.1 Live preview](../../09_interactivity/01_live_preview/)
redraws a picture every time you save.

```python
if __name__ == "__main__":
    podium.save("04_podium.gif")
    podium.snapshot(0.0).save("04_podium.svg")
```
