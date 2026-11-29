"""The night sky behind the title screen: a dark panel, scattered stars and a credit link in the corner."""

import random

import svgwriter as svg

STARS = 40           # stars scattered over the panel
STAR_SEED = 7        # the same sky on every build


def starfield(width: float, height: float, *, inset: float, caption: str,
              link: str | None = None) -> tuple[svg.Group, svg.Group]:
    """The backdrop filling the page and the group of its stars, so the caller can animate them.

    The panel runs from (inset, inset) to (width - inset, height - inset), with *caption* in its bottom-right
    corner (a link to *link*).
    """
    backdrop = svg.Group()
    backdrop += svg.rect(0, 0, width, height).as_role("background")
    backdrop += svg.rect(inset, inset, width - 2 * inset, height - 2 * inset, rx=18).as_role("box")
    sky = random.Random(STAR_SEED)
    with svg.Group().as_role("star") as stars:
        for _ in range(STARS):
            stars += svg.circle(sky.uniform(inset, width - inset), sky.uniform(inset, height - inset),
                                sky.uniform(0.4, 1.3), opacity=sky.uniform(0.15, 0.5))
    backdrop += stars
    label = svg.text(caption, x=width - inset - 20, y=height - inset - 16, text_anchor="end").as_role("caption")
    backdrop += svg.A(label, href=link) if link else label
    return backdrop, stars
