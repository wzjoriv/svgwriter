"""The quiz: three question cards, each answer fading in when its card is clicked."""

import svgwriter as svg

from .base import MARGIN, LessonSlide

QUESTIONS = (("Which planet is farthest from the Sun?", "Neptune, about 30 AU away"),
             ("How many Suns would fit across Betelgeuse?", "About 700"),
             ("Why are the planets drawn bigger than they are?", "At true size they would be invisible specks"))


class Quiz(LessonSlide):
    """Check your understanding: click a question to show its answer."""

    duration = 1.0
    title = "Check your understanding"
    subtitle = "Click a question to reveal its answer"

    def draw(self, doc: svg.Document) -> None:
        for index, (question, answer) in enumerate(QUESTIONS):
            top = MARGIN + 170 + index * 150
            card = doc.group()
            card.rect(MARGIN, top, self.width - 2 * MARGIN, 120, rx=16).as_role("card")
            card.text(question, x=MARGIN + 32, y=top + 50, font_size=30).as_role("text")
            card.interact.hover(opacity=0.9)
            reveal = doc.text(answer, x=MARGIN + 32, y=top + 96, font_size=28, opacity=0).as_role("answer")
            reveal.animate.on("click", card).fade_in(0.4)
