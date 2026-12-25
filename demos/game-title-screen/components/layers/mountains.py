"""The far mountains: two stepped ranges, the farther one paler in the haze."""

import math

import vecscript as vs

from ..pixels import ridge, skyline

STEP = 8                                   # width of one stair of the ridge
RANGES = (                                 # (seed, lowest, highest, role), far to near
    (3, 130, 240, "far_range"),
    (5, 80, 170, "near_range"),
)


def mountains(width: float, *, base: float) -> vs.Group:
    """Both ranges across *width*, standing on the line *base*."""
    count = math.ceil(width / STEP)
    group = vs.Group()
    for seed, low, high, role in RANGES:
        heights = ridge(count, seed=seed, low=low, high=high, waves=(2, 3, 7))
        group += vs.polygon(skyline(heights, left=0, step=STEP, base=base)).as_role(role)
    return group
