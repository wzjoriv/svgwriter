"""The cast: eight characters built as a designer builds them. Each starts from one main shape (circles,
ellipses, rectangles, the library's star and heart) joined and cut with boolean operations; every other part
is sized as a share of that shape and placed on it: on a point of its outline, a named point of its bounds or
one of its corners. Each is about 100 units across, centered on the origin, colored from the theme's palette,
and lit the same way: a shade along the edge away from the light and a soft shine along the edge facing it."""

import math
from collections.abc import Callable
from itertools import pairwise

import svgwriter as svg

from .faces import EYE, LINE, Palette, cheeks, eye, eyes, face, mouth

SIZE = 100.0
"""How wide a character is drawn, about; a sticker scales it to its own size."""
ORIGIN = svg.Point(0, 0)
LIGHT = svg.Point(-1, -1)
"""Where the light comes from, up and to the left: shades fall on the other side of every shape."""
DEPTH = SIZE * 0.05
"""How far a shade reaches in from the edge of a shape."""


def tiger(palette: Palette) -> svg.Group:
    """A round tiger cub's face: round ears with pink insides, stripes that grow in from the edge of the head, a
    muzzle of two circles, a soft triangle nose and a cat's mouth."""
    head = svg.ellipse(*ORIGIN, SIZE * 0.46, SIZE * 0.4)
    ears = [svg.circle(*head.at(t), head.ry * 0.4) for t in (0.62, 0.88)]
    insides = [svg.path(svg.circle(*ear.center, ear.r * 0.55) - head, fill=palette["tiger_light"]) for ear in ears]
    skull = head.union(*ears)
    stripes = [_stripe(head, t, head.ry * share, SIZE * 0.035) for t, share in
               ((0.71, 0.35), (0.75, 0.45), (0.79, 0.35), (0.47, 0.4), (0.53, 0.33), (0.97, 0.33), (0.03, 0.4))]
    pattern = svg.path(svg.ops.union(*stripes), fill=palette["stripe"]).intersection(head)
    muzzle = svg.circle(*head.center + (-head.rx * 0.25, head.ry * 0.45), head.rx * 0.28)
    muzzle = muzzle.union(muzzle.copy().flip_x(about=head.center))
    nose = svg.paths.regular_polygon(0, 0, head.rx * 0.13, 3, rotation=180, corner_radius=2, fill=palette["blush"])
    nose.place(muzzle.bbox.top_center + (0, head.ry * 0.06), at="top_center")
    smile = mouth(nose.bbox.bottom_center, width=head.rx * 0.3, palette=palette, look="w")
    return svg.group(_lit(skull, palette["tiger"], palette["tiger_shade"]), *insides, pattern,
                     svg.path(muzzle, fill=palette["tiger_light"]), nose, smile,
                     eyes(head.center - (0, head.ry * 0.12), apart=head.rx * 0.64, palette=palette),
                     cheeks(head.center + (0, head.ry * 0.3), apart=head.rx * 1.25, palette=palette))


def cloud(palette: Palette) -> svg.Group:
    """A fluffy cloud of three puffs on a flat bottom, waving hello: an arm tucked behind its side, bent at
    the elbow, with a round mitten of a hand, its thumb a small circle on the mitten's edge, and two strokes of motion beside it."""
    puffs = [svg.circle(0, 0, SIZE * share) for share in (0.16, 0.26, 0.17)]
    for before, puff in pairwise(puffs):
        puff.right_of(before, gap=-before.r * 0.8, align="bottom")
    first, last = puffs[0].bbox, puffs[-1].bbox
    base = svg.rect(first.center.x, first.center.y, last.center.x - first.center.x, first.bottom - first.center.y)
    body = base.union(*puffs)
    thick = SIZE * 0.1
    shoulder = puffs[-1].at(0.06) - puffs[-1].normal_at(0.06) * thick * 0.5
    elbow = shoulder + svg.Point(SIZE * 0.12, SIZE * 0.03)
    wrist = elbow + svg.Point(SIZE * 0.04, -SIZE * 0.19)
    mitten = svg.circle(*wrist, thick * 0.85)
    thumb = svg.circle(*mitten.at(0.55), thick * 0.38)
    arm = _limb(shoulder, elbow, thick).union(_limb(elbow, wrist, thick), mitten, thumb)
    wave = svg.group(*(svg.paths.Arc(*wrist, SIZE * reach, SIZE * reach, start=-65, end=-5, kind="arc",
                                     fill="none", stroke=palette["cloud_line"], stroke_width=LINE,
                                     stroke_linecap="round") for reach in (0.13, 0.18)))
    middle = puffs[1].center + (0, puffs[1].r * 0.4)
    return svg.group(_lit(arm, palette["cloud"], palette["cloud_shade"], outline=palette["cloud_line"]), wave,
                     _lit(body, palette["cloud"], palette["cloud_shade"], outline=palette["cloud_line"]),
                     face(middle, size=SIZE * 0.46, palette=palette, smile="grin")).place(ORIGIN, at="center")


def coffee(palette: Palette) -> svg.Group:
    """A takeaway cup tapering to a rounded bottom, a kraft sleeve cut to its sides, a ring of a handle, a
    rim showing the coffee inside, and three wisps of steam, a little sleepy."""
    top, bottom = SIZE * 0.68, SIZE * 0.54
    corners = [
        svg.Point(-top / 2, -SIZE * 0.3), svg.Point(top / 2, -SIZE * 0.3), svg.Point(bottom / 2, SIZE * 0.42),
        svg.Point(-bottom / 2, SIZE * 0.42)]
    cup = svg.path(svg.ops.round_corners(svg.polygon(corners), SIZE * 0.08, where=(2, 3)))
    sleeve = cup & svg.rect(cup.bbox.left, cup.bbox.y + cup.bbox.height * 0.42, cup.bbox.width,
                            cup.bbox.height * 0.3)
    rim_right, foot_right = corners[1:3]
    handle = svg.circle(*(rim_right + foot_right) / 2 - (SIZE * 0.02, SIZE * 0.06), SIZE * 0.15)
    handle = (handle - svg.circle(*handle.center, handle.r * 0.52)) - cup
    rim = svg.ellipse(*cup.bbox.top_center, top / 2, top * 0.1)
    brew = svg.ellipse(*rim.center + (0, rim.ry * 0.15), rim.rx * 0.84, rim.ry * 0.68, fill=palette["brew"])
    steam = [svg.paths.wave(0, 0, SIZE * 0.22, amplitude=SIZE * 0.025, wavelength=SIZE * 0.13, fill="none",
                            stroke=palette["steam"], stroke_width=LINE * 1.2, stroke_linecap="round",
                            opacity=opacity).rotate(-90)
             for opacity in (0.7, 1.0, 0.7)]
    for share, wisp in zip((0.25, 0.5, 0.75), steam, strict=True):
        wisp.place(rim.bbox.top_left + (rim.bbox.width * share, -SIZE * 0.03), at="bottom_center")
    middle = svg.Point(0, (rim.bbox.bottom + sleeve.bbox.top) / 2)
    return svg.group(*steam, _lit(cup.union(handle), palette["coffee"], palette["coffee_shade"]),
                     _lit(sleeve, palette["sleeve"], palette["sleeve_shade"]),
                     svg.path(rim, fill=palette["coffee_shade"]), brew,
                     face(middle, size=SIZE * 0.4, palette=palette, look="sleepy"))


def heart(palette: Palette) -> svg.Group:
    """A plump heart with a big grin."""
    shape = svg.paths.heart(*ORIGIN, SIZE * 0.96)
    middle = shape.bbox.center - (0, shape.bbox.height * 0.04)
    return svg.group(_lit(shape, palette["heart"], palette["heart_shade"]),
                     face(middle, size=SIZE * 0.46, palette=palette, smile="grin"))


def star(palette: Palette) -> svg.Group:
    """A round-cornered gold star, winking, its face on the middle the five tips turn around."""
    body = svg.paths.star(*ORIGIN, SIZE * 0.52, SIZE * 0.27, corner_radius=SIZE * 0.07)
    return svg.group(_lit(body, palette["star"], palette["star_shade"]),
                     face(ORIGIN + (0, SIZE * 0.06), size=SIZE * 0.36, palette=palette, look="wink"))


def moon(palette: Palette) -> svg.Group:
    """A crescent moon fast asleep and snoring, craters on its back, three z's rising off it and a little star
    caught on its lower tip.

    The crescent is a circle less a smaller circle shifted up and right; the face sits on its thick middle,
    the craters are circles near its edge kept to its shape, and the star hangs on one of its two corners."""
    outer = svg.circle(*ORIGIN, SIZE * 0.44)
    bite = svg.circle(*outer.center + (outer.r * 0.55, -outer.r * 0.32), outer.r * 0.86)
    body = outer - bite
    away = outer.center - bite.center
    middle = outer.center + away.normalize() * (outer.r + bite.r - abs(away)) / 2
    tips = sorted((corner.point for corner in svg.ops.corners(body, tolerance=20)), key=lambda point: point.y)
    craters = [svg.path(svg.circle(*outer.center + (outer.at(t) - outer.center) * 0.8, outer.r * share) & body,
                        fill=palette["moon_shade"]) for t, share in ((0.27, 0.1), (0.2, 0.05), (0.71, 0.075))]
    lid = eye(middle + (EYE * 0.6, -EYE * 1.4), look="sleepy", palette=palette, size=EYE * 1.2)
    blush = svg.ellipse(*middle + (-EYE * 0.5, EYE * 0.6), EYE, EYE * 0.62, fill=palette["blush"], fill_opacity=0.75)
    snore = mouth(middle + (EYE * 1.6, EYE * 0.6), width=EYE * 1.5, palette=palette, look="o")
    zs: list[svg.Path] = []
    for size, opacity in ((SIZE * 0.07, 0.55), (SIZE * 0.1, 0.8), (SIZE * 0.13, 1.0)):
        z = svg.path(f"M0 0 h{size} l{-size} {size} h{size}", fill="none", stroke=palette["night"],
                     stroke_width=size / 3.4, stroke_linecap="round", stroke_linejoin="round", opacity=opacity)
        if zs:
            z.place(zs[-1].bbox.top_right + (EYE * 0.9, -EYE * 0.7), at="bottom_left")
        else:
            z.place(tips[0] + (EYE * 1.6, outer.r * 0.95), at="bottom_left")
        zs.append(z)
    twinkle = svg.paths.star(*tips[1], SIZE * 0.08, SIZE * 0.035, corner_radius=1, fill=palette["star"])
    return svg.group(_lit(body, palette["moon"], palette["moon_shade"]), *craters, lid, blush, snore, *zs, twinkle)


def ghost(palette: Palette) -> svg.Group:
    """A friendly ghost: a dome over a skirt whose hem is a row of round bumps, its arms raised for a boo,
    all one shape."""
    width = SIZE * 0.66
    dome = svg.circle(0, 0, width / 2)
    skirt = svg.rect(-width / 2, 0, width, SIZE * 0.4)
    bumps = 4
    hem = [svg.circle(*skirt.bbox.bottom_left + (width * (2 * index + 1) / (2 * bumps), 0), width / (2 * bumps))
           for index in range(bumps)]
    arms = [svg.ellipse(0, 0, SIZE * 0.11, SIZE * 0.055).rotate(side * -50)
            .place(skirt.bbox.top_left + (width * (side + 1) / 2 + side * SIZE * 0.06, -SIZE * 0.02))
            for side in (-1, 1)]
    body = dome.union(skirt, *hem, *arms)
    return svg.group(_lit(body, palette["ghost"], palette["ghost_shade"], outline=palette["ghost_line"]),
                     face(dome.center + (0, SIZE * 0.02), size=SIZE * 0.42, palette=palette, smile="o")
                     ).place(ORIGIN, at="center")


def cactus(palette: Palette) -> svg.Group:
    """A potted cactus holding its arms out for a hug: a rounded trunk and two bent arms joined into one
    shape, ribs down it, a flower of five petals around a small ring on top, and a pot with a rim."""
    trunk = svg.rect(-SIZE * 0.19, -SIZE * 0.38, SIZE * 0.38, SIZE * 0.68, rx=SIZE * 0.19)
    thick = SIZE * 0.13
    reach = svg.rect(0, 0, SIZE * 0.26, thick, rx=thick / 2)
    reach.place(trunk.bbox.center + (SIZE * 0.08, SIZE * 0.08), at="center_left")
    raised = svg.rect(0, 0, thick, SIZE * 0.3, rx=thick / 2).place(reach.bbox.bottom_right, at="bottom_right")
    arm = reach | raised
    body = trunk.union(arm, arm.copy().flip_x(about=trunk.bbox.center))
    ribs = svg.group(*(svg.line(*trunk.bbox.top_left + (trunk.bbox.width * share, trunk.bbox.height * 0.52),
                                *trunk.bbox.top_left + (trunk.bbox.width * share, trunk.bbox.height * 0.94),
                                stroke=palette["cactus_dark"], stroke_width=LINE * 0.8, stroke_linecap="round")
                       for share in (0.3, 0.7)))
    ring = svg.circle(*trunk.bbox.top_center + (0, SIZE * 0.01), SIZE * 0.05)
    flower = svg.group(*(svg.circle(*ring.at(index / 5 + 0.05), SIZE * 0.055, fill=palette["flower"])
                         for index in range(5)), svg.circle(*ring.center, SIZE * 0.03, fill=palette["star"]))
    pot = svg.polygon([(-SIZE * 0.26, 0), (SIZE * 0.26, 0), (SIZE * 0.2, SIZE * 0.24), (-SIZE * 0.2, SIZE * 0.24)])
    pot = svg.path(svg.ops.round_corners(pot, SIZE * 0.04, where=(2, 3)))
    pot.place(trunk.bbox.bottom_center - (0, SIZE * 0.06), at="top_center")
    rim = svg.rect(0, 0, SIZE * 0.6, SIZE * 0.1, rx=SIZE * 0.04).place(pot.bbox.top_center, at="center")
    return svg.group(_lit(body, palette["cactus"], palette["cactus_dark"]), ribs, flower,
                     _lit(pot, palette["pot"], palette["pot_shade"]), _lit(rim, palette["pot"], palette["pot_shade"]),
                     face(trunk.bbox.center - (0, SIZE * 0.1), size=SIZE * 0.34, palette=palette))


CAST: dict[str, Callable[[Palette], svg.Group]] = {
    "tiger": tiger, "cloud": cloud, "coffee": coffee, "heart": heart,
    "star": star, "moon": moon, "ghost": ghost, "cactus": cactus,
}
"""Every character by name, as ``assets/data/stickers.csv`` names them."""


def character(name: str, palette: Palette) -> svg.Group:
    """The character *name* drawn in *palette*, centered on the origin."""
    drawn = CAST[name](palette)
    return drawn.place(ORIGIN, at="center")


def _lit(shape: svg.elements.Shape, fill: svg.Color, shade: svg.Color, *, outline: svg.Color | None = None) -> svg.Group:
    """*shape* filled with *fill*, lit from :data:`LIGHT`: the part of it a copy moved toward the light leaves
    uncovered is its shade, and a thin band just inside the edge that faces the light, what one copy moved
    away from the light keeps of another moved further, is its shine, kept to the corner nearest the light. With *outline*, a line of that color
    goes around it."""
    shadow = shape - shape.copy().translate(*LIGHT * DEPTH)
    near, far = (shape.copy().translate(*LIGHT * -DEPTH * share) for share in (0.5, 0.9))
    box = shape.bbox
    corner = svg.ellipse(*box.top_left, box.width * 0.7, box.height * 0.7)
    shine = (near - far) & shape & corner
    parts: list[svg.Element] = [svg.path(shape, fill=fill), svg.path(shadow, fill=shade),
                                svg.path(shine, fill="white", fill_opacity=0.45)]
    if outline is not None:
        parts.append(svg.path(shape, fill="none", stroke=outline, stroke_width=3, stroke_linejoin="round"))
    return svg.group(*parts)


def _stripe(head: svg.Ellipse, t: float, length: float, width: float) -> svg.Ellipse:
    """A slim oval *length* long across the edge of *head* at *t* of the way around it, pointing inward."""
    frame = head.frame_at(t)
    return svg.ellipse(*frame.point, width, length).rotate(frame.angle, about=frame.point)


def _limb(start: svg.Point, end: svg.Point, thick: float) -> svg.Rect:
    """A round-ended bar *thick* wide from *start* to *end*, as an arm or a leg is drawn."""
    reach = end - start
    bar = svg.rect(*start - (thick / 2, thick / 2), abs(reach) + thick, thick, rx=thick / 2)
    return bar.rotate(math.degrees(math.atan2(reach.y, reach.x)), about=start)
