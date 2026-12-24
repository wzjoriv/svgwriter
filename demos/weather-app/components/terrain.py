"""The region in 3D: a height field colored by temperature, the sea, and the towns labeled on it."""

import numpy as np

import svgwriter as svg
from svgwriter import scene3d

GRID = 44
"""Points along each side of the height field."""
SIZE = (4.0, 4.0)
"""Width and depth of the region in world units."""
PEAKS = {
    "lawrence": ((0.2, -0.35, 0.95, 0.28), (-0.35, -0.6, 0.7, 0.3), (0.65, -0.55, 0.55, 0.22), (-0.75, 0.0, 0.35, 0.3),
                 (0.0, -0.05, 0.25, 0.45)),
    "lahore": ((-0.5, -0.5, 0.3, 0.4), (0.4, 0.4, 0.25, 0.45), (0.0, 0.0, 0.2, 0.5)),
    "bani": ((-0.3, -0.7, 1.0, 0.3), (0.3, -0.75, 0.85, 0.3), (-0.85, -0.45, 0.7, 0.25), (0.8, -0.5, 0.45, 0.25),
             (0.0, -0.1, 0.2, 0.4)),
}
"""Hills of each place as (across, down, height, width), the map running from -1 to 1 each way."""
AZIMUTH, ELEVATION = -20, 36
"""The direction the region is seen from (degrees around and above); the camera frames it from there."""
FOV = 23
"""Field of view of the camera, in degrees: narrow, so the far hills do not shrink much."""
SEA = 0.04
"""Height of the sea; lower ground is under water."""
RELIEF = 1.6
"""How much the heights are stretched up, so the hills read at this distance."""


def heights(x: np.ndarray, z: np.ndarray, *, place: str, shore: float) -> np.ndarray:
    """Ground height at map positions: the hills of *place*, falling away to the sea along the coast at *shore*."""
    ground = sum(top * np.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (2 * spread ** 2))
                 for cx, cz, top, spread in PEAKS[place])
    ground = ground + 0.04 * np.sin(7 * x + 2 * z) * np.cos(5 * z - x)
    land = np.clip((shore - z + 0.06 * np.sin(6 * x)) / 0.25, -1, 1)
    return np.maximum(ground * np.clip(land, 0, 1) + 0.06 * land, 0.0)


def temperatures(x: np.ndarray, z: np.ndarray, towns: list[dict[str, str]], *, place: str,
                 shore: float, lapse: float) -> np.ndarray:
    """The ground temperature at map positions, which reads each town's own temperature at the town.

    The towns' temperatures are blended by nearness (the nearest town dominates), and the ground is colder where
    it is higher than that blend of the towns' own ground, by up to *lapse* degrees at the top of the highest hill.
    """
    across, deep = np.meshgrid(np.linspace(-1, 1, GRID), np.linspace(-1, 1, GRID))
    top = float(heights(across, deep, place=place, shore=shore).max())
    spots = np.array([[float(row["x"]), float(row["z"])] for row in towns])
    values = np.array([float(row["temperature"]) for row in towns])
    feet = heights(spots[:, 0], spots[:, 1], place=place, shore=shore)
    x, z = np.asarray(x, dtype=float), np.asarray(z, dtype=float)
    near = 1 / ((x[..., None] - spots[:, 0]) ** 2 + (z[..., None] - spots[:, 1]) ** 2 + 1e-9) ** 2
    near = near / near.sum(axis=-1, keepdims=True)
    blend, base = near @ values, near @ feet
    return blend - lapse * (heights(x, z, place=place, shore=shore) - base) / top


def terrain(info: dict[str, str], towns: list[dict[str, str]], *, colormap: svg.colors.Colormap, sea: svg.Color,
            width: float, height: float) -> tuple[scene3d.View3D, list[svg.Element]]:
    """The view and the town markers and labels placed on it with :meth:`~svgwriter.scene3d.View3D.project`.

    *info* is the place's row of ``places.csv``: its hills, how far the coast runs and how much colder the top is.

    Land cells take the *colormap* color of their temperature at the cell (its stops are degrees), as
    :func:`temperatures` gives it from the towns' temperatures and the height; a flat *sea* covers the low ground,
    so the coast follows the height field.
    """
    across, deep = np.meshgrid(np.linspace(-1, 1, GRID), np.linspace(-1, 1, GRID))
    place, shore, lapse = info["slug"], float(info["shore"]), float(info["lapse"])
    ground = heights(across, deep, place=place, shore=shore) * RELIEF
    middle = ((across[:-1, :-1] + across[1:, 1:]) / 2, (deep[:-1, :-1] + deep[1:, 1:]) / 2)
    warmth = temperatures(*middle, towns, place=place, shore=shore, lapse=lapse)
    colors = colormap.at(warmth).rgb
    world = scene3d.World()
    world.add(scene3d.surface(ground, *SIZE, material=scene3d.Lambert(ambient=0.55, double_sided=True),
                              face_colors=colors.reshape(-1, 3)))
    world.add(scene3d.plane(*SIZE, material=scene3d.Lambert(sea, ambient=0.8))).translate(0, SEA * RELIEF, 0)
    camera = scene3d.PerspectiveCamera(fov=FOV).orbit(azimuth=AZIMUTH, elevation=ELEVATION)
    view = scene3d.View3D(world, camera, width=width, height=height, fit=True)
    marks: list[svg.Element] = []
    for row in towns:
        x, z = float(row["x"]), float(row["z"])
        ground_y = float(heights(np.array(x), np.array(z), place=place, shore=shore)) * RELIEF
        foot = view.project((x * SIZE[0] / 2, ground_y, z * SIZE[1] / 2))
        head = view.project((x * SIZE[0] / 2, ground_y + 0.35, z * SIZE[1] / 2))
        marks.append(svg.line(foot.x, foot.y, head.x, head.y).as_role("terrain.pin"))
        marks.append(svg.circle(foot.x, foot.y, 3).as_role("terrain.pin.foot"))
        tag = svg.HStack(svg.text(row["town"], font_size=12, font_weight="bold").as_role("terrain.label"),
                         svg.text(f"{row['temperature']}°", font_size=12).as_role("terrain.value"), gap=6,
                         padding=(4, 8), corner_radius=8, fill="terrain.tag", align="center")
        tag.place(head, at="bottom_center")
        marks.append(tag)
    return view, marks
