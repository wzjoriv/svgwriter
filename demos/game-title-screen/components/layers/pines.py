"""The mid-ground pines: a row of stepped trees that scrolls by, tiled so the loop never shows a seam."""

import numpy as np

import svgwriter as svg

STEP = 6                     # height of one tier of needles
PERIOD = 240                 # the row repeats every PERIOD units, the distance it scrolls each loop
TREES = ((0, 70), (34, 96), (70, 58), (102, 84), (140, 64), (168, 104), (206, 76))   # (x, height) in a period


def pine(x: float, height: float, base: float) -> list[tuple[float, float]]:
    """The outline of one pine standing on *base*: tiers that widen downwards in steps, on a short trunk."""
    tiers = int(height // STEP)
    left, right = [], []
    for tier in range(tiers):
        half = STEP * (1 + tier // 2) * 0.75
        top = base - height + tier * STEP
        left += [(x - half, top), (x - half, top + STEP)]
        right += [(x + half, top), (x + half, top + STEP)]
    trunk = [(x - 3, base - height + tiers * STEP), (x - 3, base), (x + 3, base), (x + 3, base - height + tiers * STEP)]
    return [*left, *trunk, *reversed(right)]


def pines(width: float, *, base: float, loop: float) -> svg.Group:
    """Trees on *base* across *width* plus one period, scrolling one period every *loop* seconds without a seam."""
    repeats = int(np.ceil(width / PERIOD)) + 1
    outlines = [pine(x + k * PERIOD, h, base) for k in range(repeats) for x, h in TREES]
    row = svg.Group(svg.batch.polygons([np.array(o) for o in outlines], shape_rendering="crispEdges").as_role("pines"))
    row.animate.scroll(distance=PERIOD, duration=loop)
    return row
