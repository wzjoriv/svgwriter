"""# Hero banner

A website hero banner: a headline, a line of text and a "Get started" button beside gooey metaballs. The
circles drift on closed loops inside one group under `svg.filters.goo`, which blurs the group and sharpens
its edge again, so blobs that come close stretch a bridge, merge, and split apart. The banner is written as a
looping animated SVG (for the page) and a GIF (for previews and social posts).
"""

# %%
from animations import drift
from components import cta_button, glint, goo, headline_block

import svgwriter as svg

LOOP = 4.0          # seconds before the scene repeats at normal speed
PAD = 64            # left margin of the words
HEADLINE = "Ideas that flow"
TAGLINE = "Sketch, iterate and ship drawings from plain Python."
ACTION = "Get started"
MELT = 14           # how far apart blobs still reach for each other
BLOBS = (           # radius, loop width, loop height, turns, phase; the first is the large one
    (46, 0, 0, 1, 0.0),
    (30, 120, 40, 1, 0.0),
    (26, 110, 50, 1, 3.1),
    (22, 80, 70, 2, 1.6),
    (18, 160, 30, 1, 4.7),
    (24, 140, 60, 1, 1.1),
    (16, 100, 80, 2, 5.4),
    (20, 170, 20, 1, 2.3),
    (14, 60, 90, 1, 3.9),
)

# %% [markdown]
# The `drift` per-frame animation from `animations/` moves each circle; `self.attach` checks its options. Every
# loop is a whole number of turns in one period, so the GIF and the baked SVG loop seamlessly. A faster
# `speed` shortens the period, so the loop stays seamless at any speed.

# %%
class HeroBanner(svg.video.Scene):
    """A hero banner: blobs merging and splitting around a large one, beside a headline and a button."""

    width, height = 960, 400
    fps = 15
    loop = True         # the motion is seamless, so the baked SVG repeats forever

    def __init__(self, count: int = 5, melt: float = MELT, speed: float = 1.0, headline: str = HEADLINE,
                 action: str = ACTION) -> None:
        self.count, self.melt = count, melt
        self.headline, self.action = headline, action
        self.duration = LOOP / speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, self.width, self.height).as_role("background")
        palette = doc.theme.palette
        cx, cy = self.width * 0.72, self.height / 2
        blobs = BLOBS[:self.count]
        circles = [svg.circle(cx, cy, radius) for radius, *_ in blobs]
        doc += goo(circles, top=palette["secondary"], bottom=palette["primary"], height=self.height, melt=self.melt)
        for circle, (_, rx, ry, turns, phase) in zip(circles, blobs, strict=True):
            if rx or ry:
                self.attach(circle, drift, rx=rx, ry=ry, turns=turns, phase=phase, period=self.duration)
        doc += glint(cx - 14, cy - 18)
        copy = headline_block(self.headline, TAGLINE, x=PAD, y=150)
        doc += copy
        doc += cta_button(self.action, x=PAD, y=0).below(copy, gap=32, align="left")


# %% [markdown]
# The controls: how many blobs, how far they reach for each other (the goo filter's `melt`), how fast they
# move, and the banner's headline and button text. The button dims on hover and flashes when pressed in the
# SVG (`interact.button()`). The function bakes the scene into an animated document, so `svgwriter preview` shows the
# form and plays the result, and `svg.explore` does the same in a notebook.

# %%
@svg.widgets.controls(
    count=svg.widgets.Slider(1, len(BLOBS), label="blobs", integer=True),
    melt=svg.widgets.Slider(4, 30, step=1, label="gooeyness"),
    speed=svg.widgets.Slider(0.5, 3, step=0.25),
    headline=svg.widgets.TextInput(),
    action=svg.widgets.TextInput(label="button"),
)
def hero_banner(doc: svg.Document, *, count: int = 5, melt: float = MELT, speed: float = 1.0,
                headline: str = HEADLINE, action: str = ACTION) -> svg.Document:
    """The hero banner for these controls, baked into an animated document."""
    return HeroBanner(count, melt, speed, headline, action).bake()


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
