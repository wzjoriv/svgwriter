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
        centre_x = self.width / 2
        radius = SUN * WIDER
        top = self.height - VISIBLE
        glow = svg.gradients.blend(palette["star_surface"], palette["accent"], palette["star_core"],
                                   gradient_units="userSpaceOnUse", x1=0, y1=top, x2=0, y2=self.height)
        star = doc.circle(centre_x, top + radius, radius, fill=glow)   # only its top shows: the gradient spans that
        star.filter = svg.filters.glow(24, color=palette["accent"], opacity=0.6)
        star.animate.breathe(amount=0.01, period=3)
        star.animate.fade_in(1.2, begin=0.3)
        doc.text(f"Betelgeuse: {WIDER} Suns across, far wider than this slide", x=centre_x, y=self.height - 60,
                 text_anchor="middle", font_size=26).as_role("on_star")
        self.row_y = self.height - 300
        self.row_x = centre_x - ROW * SUN
        self.suns = doc.group().as_role("sun")
        doc.circle(self.row_x - 40, self.row_y, SUN).as_role("sun")
        doc.text("1 Sun", x=self.row_x - 52, y=self.row_y + 6, text_anchor="end").as_role("caption")
        doc.text(f"a row of {ROW} Suns", x=centre_x, y=self.row_y - 24, text_anchor="middle").as_role("caption")
        self.counter = Counter(doc, x=self.width - MARGIN - 3 * 40, y=MARGIN + 60, places=3, size=64)
        doc.text("Suns in a row", x=self.width - MARGIN, y=MARGIN + 110, text_anchor="end").as_role("caption")

    def update(self, seconds: float) -> None:
        start, length = COUNT
        counted = min(max((seconds * self.speed - start) / length, 0.0), 1.0) * ROW
        while len(self.suns.children) < int(counted):
            index = len(self.suns.children)
            self.suns += svg.circle(self.row_x + 2 * SUN * index + SUN, self.row_y, SUN)
        self.counter.show(counted)
