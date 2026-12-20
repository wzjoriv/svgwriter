"""The near ground: a grassy strip with stones and flowers, scrolling fastest of all."""

import numpy as np

import svgwriter as svg

from ..pixels import skyline

STEP = 4
PERIOD = 160                 # the ground repeats every PERIOD units
LAPS = 3                     # periods scrolled per loop: three times the pines' pace
TOP = 440
TUFTS = (0, 1, 0, 2, 1, 0, 0, 1, 3, 1, 0, 0, 2, 0, 1, 0, 0, 1, 2, 1, 0, 1, 0, 0, 2, 3, 1, 0, 0, 1, 0, 1, 2, 0, 0, 1, 0, 2, 1, 0)
SPECKS = ((12, 470, "stone"), (58, 488, "stone"), (96, 462, "flower"), (130, 494, "stone"), (146, 470, "flower"))


def ground(width: float, height: float, *, loop: float) -> svg.Group:
    """The strip from the grass line to the panel bottom, scrolling LAPS periods every *loop* seconds."""
    repeats = int(np.ceil(width / PERIOD)) + LAPS
    heights = np.tile(np.array(TUFTS) * STEP + height - TOP, repeats)
    group = svg.Group()
    group += svg.polygon(skyline(heights, left=0, step=STEP, base=height)).as_role("grass")
    group += svg.rect(0, TOP + 3 * STEP, repeats * PERIOD, height).as_role("soil")
    for role in ("stone", "flower"):
        xs = [x + k * PERIOD for k in range(repeats) for x, _, kind in SPECKS if kind == role]
        ys = [y for _ in range(repeats) for _, y, kind in SPECKS if kind == role]
        group += svg.batch.rects(xs, ys, 8 if role == "stone" else 4, 4).as_role(role)
    group.animate.scroll(distance=LAPS * PERIOD, duration=loop)
    return group
