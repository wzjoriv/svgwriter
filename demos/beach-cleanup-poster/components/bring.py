"""What to bring: a row of icons built from simple shapes, each named under it."""

import vecscript as vs

GAP = 1.1
"""Width of the cuts that separate the parts of an icon, in mm."""


def _gloves() -> vs.Path:
    palm = vs.paths.rounded_rect(-5, -1, 10, 8, corner_radius=2)
    fingers = palm
    for share, length in ((0.12, 6), (0.37, 7.5), (0.62, 7), (0.87, 5.5)):
        finger = vs.paths.rounded_rect(0, 0, 2.3, length + 2, corner_radius=1.15)
        finger.place(palm.top_left + (palm.bbox.width * share, 2), at="bottom_center")
        fingers = fingers | finger
    thumb = vs.paths.rounded_rect(0, 0, 2.4, 7, corner_radius=1.2).place(palm.center_right, at="bottom_center")
    thumb.rotate(40, about=palm.center_right)
    cuff = vs.paths.rounded_rect(0, 0, palm.bbox.width + 1, 3, corner_radius=1)
    cuff.place(palm.bottom_center + (0, GAP), at="top_center")
    return fingers | thumb | cuff


def _bag() -> vs.Path:
    body = vs.polygon([(-6.5, -2), (6.5, -2), (5.2, 9), (-5.2, 9)]).round_corners(1)
    top = body.bbox.top_center
    loop = vs.circle(*top, 4.2) - vs.circle(*top, 2.9)
    handle = loop - vs.rect(top.x - 5, top.y, 10, 5)
    fold = vs.rect(body.bbox.x, top.y + 2.4, body.bbox.width, GAP)
    return (body | handle) - fold


def _bottle() -> vs.Path:
    body = vs.paths.rounded_rect(-4, -3, 8, 12, corner_radius=2.4)
    neck = vs.paths.rounded_rect(0, 0, 3.4, 3, corner_radius=0.6).place(body.top_center + (0, 0.6), at="bottom_center")
    cap = vs.paths.rounded_rect(0, 0, 4.4, 2.2, corner_radius=0.6).place(neck.top_center + (0, -GAP / 2),
                                                                          at="bottom_center")
    label = vs.rect(body.bbox.x, body.center.y - 2, body.bbox.width, 4)
    return (body | neck | cap) - (label - label.clone().scale(1, 0.55, about=label.center))


def _hat() -> vs.Path:
    brim = vs.ellipse(0, 4, 9.5, 2.2)
    dome = vs.ellipse(0, brim.center.y, 5.6, 8.5)
    crown = dome - vs.rect(dome.bbox.x, brim.center.y, dome.bbox.width, dome.bbox.height)
    band = vs.rect(-6, brim.bbox.y - GAP - 0.6, 12, GAP)
    return (crown - band) | brim


ITEMS = {"Gloves": _gloves, "Bag": _bag, "Water": _bottle, "Sun hat": _hat}
"""Each thing to bring and the function drawing its icon around (0, 0), about 18 mm across."""


def bring(width: float, *, family: vs.Typeface, gap: float) -> vs.HStack:
    """The icons side by side across *width* mm, each in a soft circle with its name underneath."""
    cells = []
    for name, icon in ITEMS.items():
        disc = vs.circle(0, 0, 11).as_role("badge")
        badge = vs.Group(disc, icon().as_role("icon").place(disc.center, at="center"))
        cells.append(vs.VStack(badge, vs.text(name, font_family=family).as_role("caption"), gap=2.5,
                                align="center"))
    return vs.HStack(*cells, gap=gap, width=width, justify="space-between", align="start")
