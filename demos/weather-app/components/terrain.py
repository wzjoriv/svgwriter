"""The region in 3D: a height field colored by temperature, the sea, and the towns labeled on it."""

import numpy as np

import svgwriter as svg
from svgwriter import scene3d

GRID = 44
"""Points along each side of the height field."""
SIZE = (4.0, 4.0)
"""Width and depth of the region in world units."""
PEAKS = ((0.2, -0.35, 0.95, 0.28), (-0.35, -0.6, 0.7, 0.3), (0.65, -0.55, 0.55, 0.22), (-0.75, 0.0, 0.35, 0.3),
         (0.0, -0.05, 0.25, 0.45))
"""Hills as (across, down, height, width), the map running from -1 to 1 each way."""
COAST = 0.62
"""How far down the map the land meets the sea."""
LAPSE = 22
"""Degrees colder at the top of the highest hill than at the sea."""
VIEW = {"azimuth": -20, "elevation": 36, "fov": 23, "distance": 9.6}
SEA = 0.04
"""Height of the sea; lower ground is under water."""
RELIEF = 1.6
"""How much the heights are stretched up, so the hills read at this distance."""


def heights(x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Ground height at map positions: the hills, falling away to the sea along the coast."""
    ground = sum(top * np.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (2 * spread ** 2)) for cx, cz, top, spread in PEAKS)
    ground = ground + 0.04 * np.sin(7 * x + 2 * z) * np.cos(5 * z - x)
    shore = np.clip((COAST - z + 0.06 * np.sin(6 * x)) / 0.25, -1, 1)
    return np.maximum(ground * np.clip(shore, 0, 1) + 0.06 * shore, 0.0)


def terrain(towns: list[dict[str, str]], *, ramp: list[str], sea: svg.Color, coast_temperature: float, width: float,
            height: float) -> tuple[scene3d.View3D, list[svg.Element]]:
    """The view and the town markers and labels placed on it with :meth:`~svgwriter.scene3d.View3D.project`.

    Land cells take the *ramp* color of their temperature, *coast_temperature* at sea level and colder
    uphill; a flat *sea* covers the low ground, so the coast follows the height field.
    """
    across, deep = np.meshgrid(np.linspace(-1, 1, GRID), np.linspace(-1, 1, GRID))
    ground = heights(across, deep) * RELIEF
    cells = (ground[:-1, :-1] + ground[1:, 1:] + ground[:-1, 1:] + ground[1:, :-1]) / 4
    top = float(ground.max())
    warmth = coast_temperature - LAPSE * cells / top
    colors = svg.batch.colormap(ramp, warmth, vmin=coast_temperature - LAPSE, vmax=coast_temperature + 4)
    world = scene3d.World()
    world.add(scene3d.surface(ground, *SIZE, material=scene3d.Lambert(ambient=0.55, double_sided=True),
                              face_colors=colors.reshape(-1, 3)))
    world.add(scene3d.plane(*SIZE, material=scene3d.Lambert(sea, ambient=0.8))).translate(0, SEA * RELIEF, 0)
    camera = scene3d.PerspectiveCamera(fov=VIEW["fov"]).orbit(azimuth=VIEW["azimuth"], elevation=VIEW["elevation"],
                                                              distance=VIEW["distance"], target=(0, 0.55, 0.0))
    view = scene3d.View3D(world, camera, width=width, height=height)
    marks: list[svg.Element] = []
    for row in towns:
        x, z = float(row["x"]), float(row["z"])
        ground_y = float(heights(np.array(x), np.array(z))) * RELIEF
        foot = view.project((x * SIZE[0] / 2, ground_y, z * SIZE[1] / 2))
        head = view.project((x * SIZE[0] / 2, ground_y + 0.35, z * SIZE[1] / 2))
        marks.append(svg.line(foot.x, foot.y, head.x, head.y).as_role("terrain.pin"))
        marks.append(svg.circle(foot.x, foot.y, 3).as_role("terrain.pin.foot"))
        tag = svg.HStack(svg.text(row["town"], font_size=12, font_weight="bold").as_role("terrain.label"),
                         svg.text(f"{row['temperature']}°", font_size=12).as_role("terrain.value"), gap=6,
                         padding=(4, 8), corner_radius=8, fill="terrain.tag", align="center")
        tag.translate(head.x - tag.bbox.width / 2, head.y - tag.bbox.height)
        marks.append(tag)
    return view, marks
