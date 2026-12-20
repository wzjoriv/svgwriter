"""The goo: circles melted together by the goo filter, filled with one vertical blend, with a glint on top."""

import svgwriter as svg


def goo(circles: list[svg.Circle], *, top: str, bottom: str, span: tuple[float, float], melt: float) -> svg.Group:
    """*circles* in one group under ``svg.filters.goo(melt)``: near circles bridge, far ones part.

    The blend runs from *top* at the first y of *span* to *bottom* at the second, in page units, so every
    circle shares one gradient and a blob keeps its color where it moves.
    """
    start, end = span
    shared = svg.gradients.blend(top, bottom, gradient_units="userSpaceOnUse", x1=0, y1=start, x2=0, y2=end)
    group = svg.Group(*circles, fill=shared)
    group.filter = svg.filters.goo(melt)
    return group


def glint(x: float, y: float, radius: float = 8) -> svg.Circle:
    """A soft highlight at (*x*, *y*), colored by the theme's ``glint`` role."""
    return svg.circle(x, y, radius).as_role("glint")
