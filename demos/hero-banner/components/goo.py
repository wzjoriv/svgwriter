"""The goo: circles melted together by the goo filter, filled with one vertical blend, with a glint on top."""

import vecscript as vs


def goo(circles: list[vs.Circle], *, top: vs.types.ColorLike, bottom: vs.types.ColorLike, span: tuple[float, float],
        melt: float) -> vs.Group:
    """*circles* in one group under ``vs.filters.goo(melt)``: near circles bridge, far ones part.

    The blend runs from *top* at the first y of *span* to *bottom* at the second, in page units, so every
    circle shares one gradient and a blob keeps its color where it moves.
    """
    start, end = span
    shared = vs.gradients.blend(top, bottom, gradient_units="userSpaceOnUse", x1=0, y1=start, x2=0, y2=end)
    group = vs.Group(*circles, fill=shared)
    group.filter = vs.filters.goo(melt)
    return group


def glint(blob: vs.Circle) -> vs.Circle:
    """A soft highlight on the upper left of *blob*, halfway in from its rim, colored by the theme's ``glint`` role."""
    spot = blob.center + (blob.at(0.625) - blob.center) * 0.5
    return vs.circle(*spot, blob.r / 6).as_role("glint")


def orbits(blob: vs.Circle, *, reach: float, width: float = 1.5) -> vs.Group:
    """Thin rings around *blob*, the outermost *reach* times its radius, each a circle minus a smaller one and
    carrying a small moon on its outline."""
    group = vs.Group()
    for share, along, size in ((reach, 0.1, 8), ((1 + reach) / 2, 0.68, 5)):
        outer = vs.circle(*blob.center, blob.r * share)
        group += (outer - vs.circle(*blob.center, outer.r - width)).as_role("orbit")
        group += vs.circle(*outer.at(along), size).as_role("orbit.moon")
    return group
