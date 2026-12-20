"""A castle silhouette on a low hill: towers with battlements, a few lit windows and a pennant on the keep."""

import svgwriter as svg

from ..pixels import skyline

STEP = 4
BASE = 450                              # the hill's foot, hidden behind the pines
HILL = (590, 280, 72)                   # left edge, width and height of the hill
FOOT = 396                              # where the walls meet the hill
BLOCKS = (                              # (x, top, width) of each tower and wall, left to right
    (640, 300, 26), (666, 338, 64), (690, 262, 40), (730, 330, 50), (780, 292, 28), (808, 322, 22),
)
MERLON = 6                              # width of one battlement tooth
WINDOWS = ((700, 280), (716, 280), (708, 306), (650, 318), (790, 310), (752, 352), (680, 356))
POLE = (709, 226)                       # foot of the flag pole's top, on the keep


def castle() -> svg.Group:
    """The hill, the towers with their battlements, warm windows and a pennant."""
    left, width, height = HILL
    count = width // STEP
    curve = [height * (1 - ((i + 0.5) / count * 2 - 1) ** 2) ** 0.5 for i in range(count)]
    walls = svg.Group().as_role("castle")
    walls += svg.polygon(skyline(curve, left=left, step=STEP, base=BASE))
    for x, top, w in BLOCKS:
        walls += svg.rect(x, top, w, FOOT - top)
        walls += svg.batch.rects(list(range(x, x + w - MERLON // 2, MERLON * 2)), top - MERLON, MERLON, MERLON)
    x, top = POLE
    walls += svg.rect(x, top, 2, 262 - MERLON - top)
    flag = svg.polygon([(x + 2, top), (x + 20, top + 5), (x + 2, top + 10)]).as_role("pennant")
    lights = svg.batch.rects([x for x, _ in WINDOWS], [y for _, y in WINDOWS], 4, 8).as_role("window")
    return svg.Group(walls, flag, lights)
