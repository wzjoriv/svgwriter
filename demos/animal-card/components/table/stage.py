"""The stage: the table and the play mat in 3D, the camera looking down on them at a slant, and the projection that
maps a flat drawing (a card, a label, a zone outline) onto any spot of that world so it stays vector."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache

import numpy as np

import svgwriter as svg
from svgwriter import scene3d

FRAME = (1280, 720)
"""Size of the picture, in pixels."""
CARD = (0.63, 0.88)
"""A card on the table, in world units (one unit is 10 cm)."""
MAT = (6.6, 5.6)
"""Width and depth of the play mat."""
MAT_TOP = 0.02
"""Height of the mat's surface above the table top (y = 0)."""
TABLE = (12.0, 9.0, 0.32)
"""Width, depth and thickness of the table top."""
SHADOW_LAYERS = 3
"""Footprints stacked into one soft shadow."""
PLANK = 0.75
"""Width of one plank of the table top."""
TABLE_SHIFT = 1.0
"""How far the table reaches past the mat on the player's side, beyond how far it reaches on the far side."""
DECK = 0.14
"""Height of a deck pile."""
VIEW = {"elevation": 44, "fov": 26, "distance": 14.0, "target": (0, -0.35, 0.6)}
"""The camera: square on to the mat from the player's side, looking down on it at a slant."""
WOOD, MAT_CLOTH, PAPER = "#8a5a3b", "#1d4b52", "#efe9dc"
"""The table, the mat cloth, and the edges of the cards in a deck."""

Vector = np.ndarray


def vec(*parts: float) -> Vector:
    """A world point or direction."""
    return np.array(parts, dtype=float)


@dataclass(frozen=True)
class Placement:
    """A flat rectangle in the world: its *center*, the unit directions of its *across* and *down* edges, and its size."""

    center: Vector
    across: Vector
    down: Vector
    size: tuple[float, float] = CARD

    def corners(self) -> list[Vector]:
        """The four corners, clockwise from the top left of the drawing."""
        a, d = self.across * self.size[0] / 2, self.down * self.size[1] / 2
        return [self.center - a - d, self.center + a - d, self.center + a + d, self.center - a + d]


def flat(x: float, z: float, *, y: float = MAT_TOP, turned: bool = False, size: tuple[float, float] = CARD) -> Placement:
    """A rectangle lying face up at ``(x, z)``, its top edge away from the player, or towards them when *turned*."""
    sign = -1.0 if turned else 1.0
    return Placement(vec(x, y, z), vec(sign, 0, 0), vec(0, 0, sign), size)


def upright(node: scene3d.Node, *, nudge: Vector | None = None, size: tuple[float, float] = CARD) -> Placement:
    """A rectangle standing where *node* is in the world, facing its +z: its top edge along the node's +y,
    moved by *nudge*."""
    matrix = np.asarray(node.world_matrix)
    center = matrix[:3, 3] if nudge is None else matrix[:3, 3] + nudge
    return Placement(center, matrix[:3, 0], -matrix[:3, 1], size)


class Stage:
    """The rendered table, mat and deck piles, and the projection from the world to the picture."""

    def __init__(self, piles: Sequence[tuple[float, float]] = ()) -> None:
        world = scene3d.World()
        width, depth, thick = TABLE
        world.add(scene3d.box(width, thick, depth, material=scene3d.Lambert(WOOD))).translate(0, -thick / 2, TABLE_SHIFT)
        world.add(scene3d.box(MAT[0], MAT_TOP, MAT[1], material=scene3d.Lambert(MAT_CLOTH, ambient=0.6))
                  ).translate(0, MAT_TOP / 2, 0)
        for x, z in piles:
            world.add(scene3d.box(CARD[0] - 0.01, DECK, CARD[1] - 0.01, material=scene3d.Lambert(PAPER))
                      ).translate(x, MAT_TOP + DECK / 2, z)
        camera = scene3d.PerspectiveCamera(fov=VIEW["fov"])
        camera.orbit(azimuth=0, elevation=VIEW["elevation"], distance=VIEW["distance"], target=VIEW["target"])
        self.camera = camera
        self.view = scene3d.View3D(world, camera, width=FRAME[0], height=FRAME[1], seam=0.75)
        self.world = world

    def planks(self) -> svg.Group:
        """The seams between the table's planks, running left to right, broken where the mat covers them."""
        seams = svg.Group(opacity=0.35)
        width, depth, _ = TABLE
        far, near = -depth / 2 + TABLE_SHIFT, depth / 2 + TABLE_SHIFT
        z = far + PLANK
        while z < near - 0.05:
            spans = [(-width / 2, -MAT[0] / 2), (MAT[0] / 2, width / 2)] if abs(z) < MAT[1] / 2 else [(-width / 2, width / 2)]
            for start, end in spans:
                seams.polyline(self.outline([vec(start, 0, z), vec(end, 0, z)]), stroke="#5a3722", stroke_width=1.4)
            z += PLANK
        return seams

    def at(self, point: Sequence[float]) -> Vector:
        """Where the world *point* shows in the picture."""
        projected = self.view.project(tuple(float(value) for value in point))
        return vec(projected.x, projected.y)

    def outline(self, points: Iterable[Sequence[float]]) -> list[tuple[float, float]]:
        """The world *points* projected, for a polygon or polyline in the picture."""
        return [(float(p[0]), float(p[1])) for p in (self.at(point) for point in points)]

    def decal(self, item: svg.Element, width: float, height: float, where: Placement) -> svg.Element:
        """*item*, drawn in a *width* by *height* box, mapped onto the rectangle *where*.

        The map is the affine one that matches the rectangle's center and the midpoints of its edges: close to
        the perspective one for a rectangle as small as a card, and it keeps the drawing vector.
        """
        a, d = where.across * where.size[0] / 2, where.down * where.size[1] / 2
        middle = self.at(where.center)
        u = (self.at(where.center + a) - self.at(where.center - a)) / width
        v = (self.at(where.center + d) - self.at(where.center - d)) / height
        origin = middle - u * width / 2 - v * height / 2
        return item.apply(svg.Matrix(u[0], u[1], v[0], v[1], origin[0], origin[1]))

    def shadow(self, where: Placement, *, darkness: float = 0.4) -> svg.Group:
        """The shadow of the rectangle *where* on the mat: tight under a card that lies on it, larger, fainter
        and farther off as the card rises.

        The soft edge is a few footprints stacked from large and faint to small and dark, with no blur filter,
        so a frame with thirty cards stays quick to draw.
        """
        lift = max(float(where.center[1]) - MAT_TOP, 0.0)
        middle = vec(where.center[0] + lift * 0.18, MAT_TOP, where.center[2] + lift * 0.3)
        flat_center = vec(where.center[0], MAT_TOP, where.center[2])
        shade = svg.Group()
        for layer in range(SHADOW_LAYERS):
            grow = 1.0 + (0.015 + lift * 0.3) * (SHADOW_LAYERS - layer) / SHADOW_LAYERS
            footprint = [middle + (vec(corner[0], MAT_TOP, corner[2]) - flat_center) * grow
                         for corner in where.corners()]
            shade.polygon(self.outline(footprint), fill="#000000",
                          opacity=darkness / SHADOW_LAYERS / (1 + lift * 3))
        return shade


@cache
def stage(piles: tuple[tuple[float, float], ...] = ()) -> Stage:
    """The one stage every frame shares, with deck piles at *piles*: the 3D table is rendered once."""
    return Stage(piles)
