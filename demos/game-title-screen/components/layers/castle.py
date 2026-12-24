"""A castle silhouette on a low hill: a keep between towers and walls, battlements, lit windows and a pennant."""

import svgwriter as svg

from ..pixels import skyline, snap

STEP = 4                    # one castle pixel
MERLON = 6                  # width of one battlement tooth
HILL = (0.15, 72)           # the hill's half-width as a share of the panel width, and its height
KEEP = (10, 34)             # the keep's width and height, in castle pixels
PARTS = (                   # each part beside the keep: side, width and height in castle pixels, gap to the last
    ("left", 16, 13, -4), ("left", 7, 24, 0),
    ("right", 13, 15, -1), ("right", 7, 26, 0), ("right", 5, 18, 0),
)
WINDOWS = ((0.3, 0.12), (0.7, 0.12), (0.5, 0.3), (0.5, 0.25))
"""Where windows sit on a part, as shares of its width and height; the keep takes the first three, each tower
the last."""


def castle(width: float, base: float) -> svg.Group:
    """The castle on its hill, centered at nearly three quarters of *width*, its hill standing on *base*."""
    middle = snap(width * 0.74, STEP)
    reach, rise = HILL
    half = snap(width * reach, STEP)
    count = int(2 * half // STEP)
    curve = [rise * (1 - ((i + 0.5) / count * 2 - 1) ** 2) ** 0.5 for i in range(count)]
    hill = svg.polygon(skyline(curve, left=middle - half, step=STEP, base=base))
    foot = snap(base - rise * 0.75, STEP)
    keep = svg.rect(0, 0, KEEP[0] * STEP, KEEP[1] * STEP).place(middle, foot, at="bottom_center")
    towers, edges = [keep], {"left": keep, "right": keep}
    for side, across, tall, gap in PARTS:
        part = svg.rect(0, 0, across * STEP, tall * STEP)
        if side == "left":
            part.left_of(edges[side], gap=gap * STEP, align="bottom")
        else:
            part.right_of(edges[side], gap=gap * STEP, align="bottom")
        towers.append(part)
        edges[side] = part
    walls = svg.Group(hill, *towers).as_role("castle")
    for tower in towers:
        box = tower.bbox
        teeth = range(int(box.x), int(box.right - MERLON // 2), MERLON * 2)
        walls += svg.batch.rects(list(teeth), box.y - MERLON, MERLON, MERLON)
    pole = svg.rect(0, 0, 2, 9 * STEP).place(keep.top_center + (0, -MERLON), at="bottom_center")
    walls += pole
    flag = svg.polygon([(0, 0), (18, 5), (0, 10)]).place(pole.top_right, at="top_left").as_role("pennant")
    spots = [keep.top_left + (keep.bbox.width * x, keep.bbox.height * y) for x, y in WINDOWS[:3]]
    spots += [tower.top_left + (tower.bbox.width * WINDOWS[3][0], tower.bbox.height * WINDOWS[3][1])
              for tower in towers[1:] if tower.bbox.height > keep.bbox.height / 2]
    lights = svg.batch.rects([snap(x, STEP) - 2 for x, _ in spots], [snap(y, STEP) for _, y in spots], 4, 8)
    return svg.Group(walls, flag, lights.as_role("window"))
