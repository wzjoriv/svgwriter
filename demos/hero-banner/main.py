"""# Hero banner

A product home page: a nav bar, a hero with gooey metaballs beside a headline and a button, three feature
cards, a strip of numbers with a chart, two quotes with a closing call to action, and a footer. Every part is a
layout (`VStack`, `HStack`, `Overlay`), so changing a word or a size moves everything under it. The circles
drift on closed loops inside one group under `svg.filters.goo`, which blurs the group and sharpens its edge
again, so blobs that come close stretch a bridge, merge, and split apart. The page is written as a web page
(HTML, with real links), a looping animated SVG and a GIF.
"""

# %%
from animations import drift
from components import features, footer, glint, goo, hero_copy, nav, orbits, stats, testimonials

import svgwriter as svg

LOOP = 4.0
"""Seconds before the scene repeats at normal speed."""
WIDTH = 1200
HEIGHT = 1880
"""The page size; the layouts below fill it down to the footer."""
SIDE = 72
"""Left and right margin of the sections."""
HERO = 440
"""Height of the hero band."""
NAME = "Driftwell"
SITE = "https://example.org"
HEADLINE = "Ideas that flow"
TAGLINE = "Sketch, iterate and ship drawings from plain Python."
ACTION = "Get started"
MELT = 14
"""How far apart blobs still reach for each other."""
BLOBS = (
    (78, 0, 0, 1, 0.0),
    (50, 118, 45, 1, 0.0),
    (45, 109, 56, 1, 3.1),
    (36, 90, 76, 2, 1.6),
    (31, 134, 36, 1, 4.7),
    (40, 126, 64, 1, 1.1),
    (27, 101, 81, 2, 5.4),
    (34, 140, 28, 1, 2.3),
    (24, 73, 87, 1, 3.9),
)
"""Radius, loop width, loop height, turns and phase of each blob; the first is the large one."""

# %% [markdown]
# `components/` draws the parts, `main.py` only stacks them and places the goo from the hero's box: the large
# blob sits at nearly three quarters of the band, with orbit rings and a glint derived from its circle. The
# `drift` per-frame animation from `animations/` moves each circle; `self.attach` checks its options. Every loop is a whole number of turns in one period, so
# the GIF and the baked SVG loop seamlessly, at any `speed`. The links are real: in the HTML page the nav, the
# cards, the buttons and the footer open `example.org` pages, and they dim or brighten on hover.

# %%
class HomePage(svg.video.Scene):
    """A product home page whose hero has blobs merging and splitting around a large one."""

    width, height = WIDTH, HEIGHT
    fps = 15
    loop = True

    def __init__(self, count: int = 5, melt: float = MELT, speed: float = 1.0, headline: str = HEADLINE,
                 action: str = ACTION, brand: str = NAME) -> None:
        self.count, self.melt = count, melt
        self.headline, self.action, self.brand = headline, action, brand
        self.duration = LOOP / speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        backdrop = doc.rect(0, 0, self.width, self.height).as_role("background")
        inner = self.width - 2 * SIDE
        copy = hero_copy(self.headline, TAGLINE, self.action, href=SITE, learn="Read the docs")
        hero = svg.Overlay(copy, width=self.width, height=HERO, align="left", padding=(0, SIDE))
        body = svg.VStack(features("Everything in one flow", href=f"{SITE}/features", width=inner),
                          stats(width=inner), testimonials(href=SITE, width=inner), gap=72, align="center")
        page = svg.VStack(nav(self.brand, href=SITE, width=self.width), hero, body,
                          footer(self.brand, href=SITE, width=inner, motto=TAGLINE), gap=64, align="center",
                          width=self.width)
        doc += page
        hero_box = hero.bbox
        cx, cy = hero_box.x + hero_box.width * 0.72, hero_box.y + hero_box.height / 2
        blobs = BLOBS[:self.count]
        circles = [svg.circle(cx, cy, radius) for radius, *_ in blobs]
        palette = doc.theme.palette
        doc += orbits(circles[0], reach=2.3)
        doc += goo(circles, top=palette["secondary"], bottom=palette["primary"], span=(cy - 200, cy + 200),
                   melt=self.melt)
        for circle, (_, rx, ry, turns, phase) in zip(circles, blobs, strict=True):
            if rx or ry:
                self.attach(circle, drift, rx=rx, ry=ry, turns=turns, phase=phase, period=self.duration)
        doc += glint(circles[0])
        doc.height = backdrop.height = page.bbox.bottom + 40


# %% [markdown]
# The controls: how many blobs, how far they reach for each other (the goo filter's `melt`), how fast they
# move, and the page's headline, button text and product name. The function bakes the scene into an animated
# document, so `svgwriter preview` shows the form and plays the result, and `svg.explore` does the same in a
# notebook.

# %%
@svg.widgets.controls(
    count=svg.widgets.Slider(1, len(BLOBS), label="blobs", integer=True),
    melt=svg.widgets.Slider(4, 30, step=1, label="gooeyness"),
    speed=svg.widgets.Slider(0.5, 3, step=0.25),
    headline=svg.widgets.TextInput(),
    action=svg.widgets.TextInput(label="button"),
    brand=svg.widgets.TextInput(label="product"),
)
def home_page(doc: svg.Document, *, count: int = 5, melt: float = MELT, speed: float = 1.0,
              headline: str = HEADLINE, action: str = ACTION, brand: str = NAME) -> svg.Document:
    """The home page for these controls, baked into an animated document."""
    return HomePage(count, melt, speed, headline, action, brand).bake()


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
