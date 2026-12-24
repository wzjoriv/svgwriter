"""700× wider: the Sun beside Betelgeuse to scale, with a row of 100 Suns counted up."""

from components import Counter

import svgwriter as svg

from .base import MARGIN, LessonSlide

WIDER = 700                # Betelgeuse's diameter in Suns
ROW = 100                  # Suns counted in the row
SUN = 1.0                  # the Sun's radius in pixels at this scale
VISIBLE = 260              # how much of Betelgeuse rises above the bottom edge
COUNT = (1.5, 3.0)         # the count starts at 1.5 s and takes 3 s, before speed


class Betelgeuse(LessonSlide):
    """The Sun beside Betelgeuse, and a row of Suns counted up."""

    duration = 6.0
    title = "700× wider"
    subtitle = "Betelgeuse beside the Sun, to scale"

    def draw(self, doc: svg.Document) -> None:
        palette = doc.theme.palette
        radius = SUN * WIDER
        glow = svg.gradients.blend(palette["star_surface"], palette["accent"], palette["star_core"],
                                   x1=0, y1=0, x2=0, y2=VISIBLE / (2 * radius))   # only its top shows
        star = doc.circle(0, 0, radius, fill=glow)
        star.place(self.page.bottom_center - (0, VISIBLE), at="top_center")
        star.filter = svg.filters.glow(24, color=palette["accent"], opacity=0.6)
        star.animate.breathe(amount=0.01, period=3)
        star.animate.fade_in(1.2, begin=0.3)
        name = doc.text(f"Betelgeuse: {WIDER} Suns across, far wider than this slide", font_size=26).as_role("on_star")
        name.place(self.page.bottom_center - (0, VISIBLE * 0.3))

        self.row = svg.line(0, 0, 2 * SUN * ROW, 0)   # where the counted Suns go; never drawn
        self.row.place(star.top_center - (0, VISIBLE * 0.15))
        self.suns = doc.group().as_role("sun")
        doc.text(f"a row of {ROW} Suns").as_role("caption").place(self.row.top_center - (0, 18), at="bottom_center")
        one = doc.circle(0, 0, SUN).as_role("sun")
        one.place(self.row.center_left - (40, 0))
        doc.text("1 Sun").as_role("caption").left_of(one, gap=12)

        self.counter = Counter(places=3, size=64)
        tally = doc.add(svg.VStack(self.counter.group, svg.text("Suns in a row").as_role("caption"), gap=12,
                                   align="end"))
        tally.place((self.page.right - MARGIN, self.header.top), at="top_right")

    def step(self, seconds: float) -> None:
        start, length = COUNT
        counted = min(max((seconds * self.speed - start) / length, 0.0), 1.0) * ROW
        left = self.row.center_left
        while len(self.suns.children) < int(counted):
            index = len(self.suns.children)
            self.suns += svg.circle(left.x + 2 * SUN * index + SUN, left.y, SUN)
        self.counter.show(counted)
