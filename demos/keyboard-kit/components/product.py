"""The product shot: the same keyboard in 3D, keycaps as rounded tapered blocks with their legends on top."""

import math
from collections.abc import Callable, Mapping
from dataclasses import replace

import numpy as np

import vecscript as vs
from vecscript import scene3d

from .keyboard import positions, read_layout
from .keycap import PROFILES, Style, legends

CAP = 0.42
"""Keycap height in key units."""
PLATE = 0.06
"""Height of the plate the keys stand on."""
DEPTH = 0.55
"""Depth of the case body below the plate."""
TILT = 6
"""Typing angle in degrees: the back of the keyboard stands higher."""
VIEW = {"azimuth": -22, "elevation": 40, "fov": 26}
"""The camera: turned a little to the left of center, looking down on the keys."""
PX = 100
"""Pixels per key unit while the legends are laid out, before they are mapped onto the caps."""
FRAME = 1000
"""Size of the square view the shot is rendered in; the shot is then scaled to the width asked for."""
CORNER = 5
"""Points per rounded corner."""


def rounded_block(width: float, depth: float, height: float, radius: float, *, inset: float = 0.0,
                  shift: float = 0.0, material: scene3d.Material | str | None = None) -> scene3d.Group3D:
    """A block with rounded corners on the floor, *width* by *depth*, its top *inset* smaller on every side.

    The top moves *shift* along z (negative is back), as a keycap's top leans back over a taller front
    skirt. The sides and the top are two meshes (a side is a quad, the top one polygon).
    """
    def ring(w: float, d: float, r: float, y: float, dz: float) -> np.ndarray:
        r = max(min(r, w / 2, d / 2), 1e-3)
        points = []
        for cx, cz, start in ((w / 2 - r, -d / 2 + r, 0), (-w / 2 + r, -d / 2 + r, 90),
                              (-w / 2 + r, d / 2 - r, 180), (w / 2 - r, d / 2 - r, 270)):
            for step in range(CORNER):
                angle = math.radians(start + 90 * step / (CORNER - 1))
                points.append((cx + r * math.cos(angle), y, cz - r * math.sin(angle) + dz))
        return np.array(points)

    bottom = ring(width, depth, radius, 0.0, 0.0)
    top = ring(width - 2 * inset, depth - 2 * inset, radius - inset * 0.5, height, shift)
    count = len(bottom)
    sides = [[i, (i + 1) % count, count + (i + 1) % count, count + i] for i in range(count)]
    block = scene3d.Group3D()
    block.add(scene3d.Mesh(np.vstack([bottom, top]), sides, material=material))
    block.add(scene3d.Mesh(top, [list(range(count))], material=material))
    return block


def product_shot(layout: str, colors: Callable[[dict[str, str]], tuple[vs.Color, vs.Color, vs.Color]], *,
                 style: Style, palette: Mapping[str, vs.Color], brand: str, lights: tuple[vs.Color, vs.Color],
                 width: float, iso: bool = False, glow: vs.Color | None = None) -> vs.Group:
    """The keyboard of *layout* in 3D, *width* px wide, with a soft shadow where it meets the desk.

    *colors* gives a key's top, side and legend colors, as the flat keyboard paints them; the legends
    follow *style* and are laid out by :func:`legends`, then mapped onto each cap's top face. A *glow*
    color lights the plate under the keys, as the backlight does on the flat keyboard.
    """
    above, beside, below = PROFILES[style.profile]
    taper = max(beside, 0.06)
    lean = (below - above) / 2
    keys = positions(read_layout(layout, iso=iso))
    across = max(x + float(key["width"]) for key, x, _ in keys)
    deep = max(z + float(key["height"]) for key, _, z in keys)
    rim, strip = 0.35, 1.2
    case_w, case_d = across + 2 * rim, deep + 2 * rim + strip
    back = -deep / 2 - 0.85
    gap = 0.04
    name = vs.text(brand, font_family=style.font, font_weight=700, font_size=0.22 * PX,
                    letter_spacing=0.02 * PX).as_role("badge_ink")
    plate_w = name.bbox.width / PX + 0.36

    world = scene3d.World()
    board = world.add(scene3d.Group3D())
    body = board.add(rounded_block(case_w, case_d, DEPTH, 0.3, inset=0.03, material=scene3d.Lambert(palette["case"])))
    body.translate(0, -DEPTH, -strip / 2)
    well = scene3d.Lambert(palette["plate"]) if glow is None else scene3d.Flat(glow.mix(vs.Color("black"), 0.35))
    board.add(rounded_block(across + 0.12, deep + 0.12, PLATE, 0.08, material=well))
    badge = board.add(rounded_block(plate_w, 0.42, 0.03, 0.14, material=scene3d.Lambert(palette["badge"])))
    badge.translate(-across / 2 + plate_w / 2, 0, back)
    leds = board.add(scene3d.Stack3D(*(scene3d.sphere(0.08, segments=12, rings=6, material=scene3d.Flat(color))
                                       for color in (lights[0], lights[1], lights[1])), gap=0.14))
    leds.translate(across / 2 - 0.4, 0.0, back)
    tops = []
    for key, x, z in keys:
        w, d = float(key["width"]), float(key["height"])
        top, side, ink = colors(key)
        cap = board.add(scene3d.Group3D())
        cap.add(rounded_block(w - gap, d - gap, CAP * 0.62, 0.07, material=scene3d.Lambert(side)))
        upper = cap.add(rounded_block(w - gap - taper, d - gap - taper, CAP * 0.38, 0.1, inset=taper * 0.5,
                                      shift=-lean, material=scene3d.Lambert(top)))
        upper.translate(0, CAP * 0.62, 0)
        cx, cz = x + w / 2 - across / 2, z + d / 2 - deep / 2
        cap.translate(cx, PLATE, cz)
        tops.append((key, ink, (cx, PLATE + CAP, cz - lean), (w - gap - 2 * taper, d - gap - 2 * taper)))
    board.rotate_x(TILT)

    camera = scene3d.PerspectiveCamera(fov=VIEW["fov"])
    reach = math.hypot(case_w, case_d, DEPTH + PLATE + CAP) / 2 / math.sin(math.radians(VIEW["fov"] / 2))
    camera.orbit(azimuth=VIEW["azimuth"], elevation=VIEW["elevation"], distance=reach, target=(0, -0.2, 0))
    view = scene3d.View3D(world, camera, width=FRAME, height=FRAME, seam=0.75)
    placed = np.asarray(board.world_matrix)

    def on_page(points: list[tuple[float, float, float]]) -> np.ndarray:
        return view.project_points([(placed @ (*point, 1.0))[:3] for point in points])

    def decal(item: vs.Element, center: tuple[float, float, float], size: tuple[float, float]) -> vs.Element:
        (cx, cy, cz), (w, d) = center, size
        origin, right, bottom = on_page([(cx - w / 2, cy, cz - d / 2), (cx + w / 2, cy, cz - d / 2),
                                         (cx - w / 2, cy, cz + d / 2)])
        u = (right - origin) / (w * PX)
        v = (bottom - origin) / (d * PX)
        return item.apply(vs.Matrix(u[0], u[1], v[0], v[1], origin[0], origin[1]))

    shot = vs.Group()
    outline = [(x * case_w / 2, -DEPTH, z * case_d / 2 - strip / 2) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    footprint = on_page(outline)
    spread = view.bbox.width
    shadow = vs.polygon([tuple(point + (0, spread * 0.008)) for point in footprint], fill="black", opacity=0.3)
    shadow.filter = vs.filters.blur(spread * 0.012)
    shot += shadow
    shot += view
    label = vs.VStack(name, width=plate_w * PX, height=0.42 * PX, align="center", justify="center")
    shot += decal(label, (-across / 2 + plate_w / 2, 0.03, back), (plate_w, 0.42))
    scaled = replace(style, size=PX, legend=style.legend * PX / style.size)
    for key, ink, center, (w, d) in tops:
        shot += decal(legends(key["label"], key["shift"], ink=ink, style=scaled, width=w * PX, height=d * PX),
                      center, (w, d))
    return shot.scale(width / spread)
