"""The title slide: the lesson's name and its goals, each fading in after the last."""

import svgwriter as svg

from .base import MARGIN, LessonSlide

GOALS = ("How far the planets are from the Sun", "How big the Sun is next to another star",
         "Why scale models help us compare")


class TitleSlide(LessonSlide):
    """The lesson's name and what students will learn."""

    duration = 4.0
    title = "The Solar System"
    subtitle = "Science, lesson 4: distances and sizes"
    heading_top = MARGIN + 80

    def draw(self, doc: svg.Document) -> None:
        doc.text("Today we will learn", x=MARGIN, y=MARGIN + 260, font_size=36).as_role("subtitle")
        for index, goal in enumerate(GOALS):
            line = doc.text(f"•  {goal}", x=MARGIN + 20, y=MARGIN + 330 + index * 64, font_size=32).as_role("text")
            line.animate.fade_in(0.6, begin=(0.8 + index * 0.6) / self.speed)
