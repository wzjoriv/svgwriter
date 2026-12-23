"""The cast: eight characters drawn from circles, curves and boolean shapes, each about 100 units across and
centered on the origin, colored from the theme's palette."""

from collections.abc import Callable

import svgwriter as svg

from .faces import Palette, face

SIZE = 100.0
"""How wide a character is drawn, about; a sticker scales it to its own size."""
ORIGIN = svg.Point(0, 0)


def tiger(palette: Palette) -> svg.Group:
    """A round tiger cub's face: ears, a pale muzzle, forehead and cheek stripes, and a cat's mouth."""
    head = svg.ellipse(0, 4, 46, 40, fill=palette["tiger"])
    ears = [svg.group(svg.circle(x, -28, 15, fill=palette["tiger"]),
                      svg.circle(x, -28, 8, fill=palette["tiger_light"])) for x in (-32, 32)]
    stripes = svg.group(
        *(svg.path(f"M{x} -36 Q{x + lean} -24 {x + lean * 0.4} -16", fill="none", stroke=palette["stripe"],
                   stroke_width=width, stroke_linecap="round") for x, lean, width in ((-10, -3, 5), (0, 0, 6),
                                                                                       (10, 3, 5))),
        *(svg.path(f"M{side * 46} {y} Q{side * 34} {y + 2} {side * 28} {y + 6}", fill="none",
                   stroke=palette["stripe"], stroke_width=4.5, stroke_linecap="round")
          for side in (-1, 1) for y in (0, 12)))
    muzzle = svg.group(svg.ellipse(-11, 22, 15, 12, fill=palette["tiger_light"]),
                       svg.ellipse(11, 22, 15, 12, fill=palette["tiger_light"]))
    nose = svg.path("M-6 13 Q0 10 6 13 Q2 19 0 19 Q-2 19 -6 13 Z", fill=palette["blush"], stroke=palette["ink"],
                    stroke_width=1.5, stroke_linejoin="round")
    features = face(ORIGIN + (0, 8), size=58, palette=palette, smile="w")
    return svg.group(*ears, head, stripes, muzzle, features, nose)


def cloud(palette: Palette) -> svg.Group:
    """A fluffy cloud waving hello with a little round hand."""
    puffs = svg.circle(-22, 6, 24) | svg.circle(4, -10, 30) | svg.circle(28, 6, 22) | svg.rect(-40, 4, 80, 26, rx=13)
    shade = svg.ellipse(0, 26, 34, 6, fill=palette["cloud_shade"])
    hand = svg.group(svg.path("M38 0 Q48 -8 50 -20", fill="none", stroke=palette["cloud_shade"], stroke_width=7,
                              stroke_linecap="round"),
                     svg.circle(51, -24, 8, fill=palette["cloud"], stroke=palette["cloud_shade"], stroke_width=3))
    body = svg.path(puffs, fill=palette["cloud"], stroke=palette["cloud_shade"], stroke_width=3)
    return svg.group(hand, body, shade, face(ORIGIN + (2, 6), size=46, palette=palette, smile="grin"))


def coffee(palette: Palette) -> svg.Group:
    """A cup of coffee with a sleeve, a handle and three wisps of steam, a little sleepy."""
    steam = svg.group(*(svg.path(f"M{x} -30 q-6 -8 0 -14 q6 -6 0 -14", fill="none", stroke=palette["steam"],
                                 stroke_width=4, stroke_linecap="round") for x in (-12, 0, 12)))
    handle = svg.circle(34, 8, 13, fill="none", stroke=palette["coffee"], stroke_width=8)
    cup = svg.path("M-34 -22 H34 L28 40 Q27 46 20 46 H-20 Q-27 46 -28 40 Z", fill=palette["coffee"])
    sleeve = svg.path("M-31.5 0 H31.5 L30 22 H-30 Z", fill=palette["sleeve"])
    rim = svg.ellipse(0, -22, 34, 6, fill=palette["sleeve"])
    return svg.group(steam, handle, cup, sleeve, rim, face(ORIGIN + (0, -6), size=40, palette=palette, look="sleepy"))


def heart(palette: Palette) -> svg.Group:
    """A plump heart with a shine on its shoulder and a big grin."""
    shape = svg.paths.heart(0, 4, 96, fill=palette["heart"])
    shine = svg.path("M-30 -24 Q-24 -32 -14 -30", fill="none", stroke=palette["shine"], stroke_width=6,
                     stroke_linecap="round", stroke_opacity=0.8)
    shape.place(ORIGIN, at="center")
    return svg.group(shape, shine, face(ORIGIN + (0, -2), size=46, palette=palette, smile="grin"))


def star(palette: Palette) -> svg.Group:
    """A round-cornered gold star, winking."""
    body = svg.paths.star(0, 4, 52, 27, corner_radius=7, fill=palette["star"])
    return svg.group(body, face(ORIGIN + (0, 8), size=36, palette=palette, look="wink"))


def moon(palette: Palette) -> svg.Group:
    """A crescent moon fast asleep, with a small star and two z's floating off it."""
    crescent = svg.path(svg.circle(0, 0, 44) - svg.circle(24, -14, 38), fill=palette["moon"])
    sleep = svg.group(svg.path("M-30 -4 Q-24 2 -18 -4", fill="none", stroke=palette["ink"], stroke_width=3.2,
                               stroke_linecap="round"),
                      svg.ellipse(-28, 10, 5, 3, fill=palette["blush"], fill_opacity=0.75),
                      svg.path("M-26 20 Q-20 24 -14 20", fill="none", stroke=palette["ink"], stroke_width=3.2,
                               stroke_linecap="round"))
    zs = svg.group(*(svg.path(f"M{x} {y} h{size} l-{size} {size} h{size}", fill="none", stroke=palette["night"],
                              stroke_width=size / 3, stroke_linecap="round", stroke_linejoin="round")
                     for x, y, size in ((14, -10, 10), (30, -30, 13))))
    twinkle = svg.paths.star(32, 24, 8, 3.5, corner_radius=1, fill=palette["star"])
    return svg.group(crescent, sleep, zs, twinkle)


def ghost(palette: Palette) -> svg.Group:
    """A friendly ghost with a wavy hem and arms raised for a boo."""
    body = svg.path("M-34 40 V-8 Q-34 -46 0 -46 Q34 -46 34 -8 V40 Q28 32 22 40 Q16 48 10 40 Q4 32 -2 40 "
                    "Q-8 48 -14 40 Q-20 32 -26 40 Q-30 46 -34 40 Z", fill=palette["ghost"],
                    stroke=palette["ghost_shade"], stroke_width=3, stroke_linejoin="round")
    arms = svg.group(*(svg.path(f"M{side * 32} 0 Q{side * 46} -6 {side * 48} -20", fill="none",
                                stroke=palette["ghost_shade"], stroke_width=8, stroke_linecap="round")
                       for side in (-1, 1)))
    return svg.group(arms, body, face(ORIGIN + (0, -8), size=42, palette=palette, smile="o"))


def cactus(palette: Palette) -> svg.Group:
    """A potted cactus holding its arms out for a hug, a pink flower on top."""
    arms = svg.group(*(svg.path(f"M{side * 14} 6 H{side * 30} Q{side * 38} 6 {side * 38} -2 V-18", fill="none",
                                stroke=palette["cactus"], stroke_width=13, stroke_linecap="round",
                                stroke_linejoin="round") for side in (-1, 1)))
    body = svg.rect(-20, -40, 40, 70, rx=20, fill=palette["cactus"])
    ribs = svg.group(*(svg.path(f"M{x} -30 V18", fill="none", stroke=palette["cactus_dark"], stroke_width=2.5,
                                stroke_linecap="round") for x in (-10, 10)))
    pot = svg.path("M-28 22 H28 L22 48 H-22 Z", fill=palette["pot"])
    rim = svg.rect(-31, 18, 62, 10, rx=4, fill=palette["pot"], stroke=palette["sleeve"], stroke_width=2)
    flower = svg.group(*(svg.circle(dx, -42 + dy, 5.5, fill=palette["flower"])
                         for dx, dy in ((-5, -2), (5, -2), (0, -7), (-3, 4), (3, 4))),
                       svg.circle(0, -41, 3, fill=palette["star"]))
    return svg.group(arms, body, ribs, flower, pot, rim, face(ORIGIN + (0, -10), size=34, palette=palette))


CAST: dict[str, Callable[[Palette], svg.Group]] = {
    "tiger": tiger, "cloud": cloud, "coffee": coffee, "heart": heart,
    "star": star, "moon": moon, "ghost": ghost, "cactus": cactus,
}
"""Every character by name, as ``assets/data/stickers.csv`` names them."""


def character(name: str, palette: Palette) -> svg.Group:
    """The character *name* drawn in *palette*, centered on the origin."""
    drawn = CAST[name](palette)
    return drawn.place(ORIGIN, at="center")
