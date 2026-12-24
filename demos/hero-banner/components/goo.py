"""The goo: circles melted together by the goo filter, filled with one vertical blend, with a glint on top."""

import svgwriter as svg


def goo(circles: list[svg.Circle], *, top: svg.types.ColorLike, bottom: svg.types.ColorLike, span: tuple[float, float],
        melt: float) -> svg.Group:
    """*circles* in one group under ``svg.filters.goo(melt)``: near circles bridge, far ones part.

    The blend runs from *top* at the first y of *span* to *bottom* at the second, in page units, so every
    circle shares one gradient and a blob keeps its color where it moves.
    """
    start, end = span
    shared = svg.gradients.blend(top, bottom, gradient_units="userSpaceOnUse", x1=0, y1=start, x2=0, y2=end)
    group = svg.Group(*circles, fill=shared)
    group.filter = svg.filters.goo(melt)
    return group


def glint(blob: svg.Circle) -> svg.Circle:
    """A soft highlight on the upper left of *blob*, halfway in from its rim, colored by the theme's ``glint`` role."""
    spot = blob.center + (blob.at(0.625) - blob.center) * 0.5
    return svg.circle(*spot, blob.r / 6).as_role("glint")


def orbits(blob: svg.Circle, *, reach: float, width: float = 1.5) -> svg.Group:
    """Thin rings around *blob*, the outermost *reach* times its radius, each a circle minus a smaller one and
    carrying a small moon on its outline."""
    group = svg.Group()
    for share, along, size in ((reach, 0.1, 8), ((1 + reach) / 2, 0.68, 5)):
        outer = svg.circle(*blob.center, blob.r * share)
        group += (outer - svg.circle(*blob.center, outer.r - width)).as_role("orbit")
        group += svg.circle(*outer.at(along), size).as_role("orbit.moon")
    return group
