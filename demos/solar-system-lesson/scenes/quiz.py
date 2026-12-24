"""The quiz: three numbered question cards, each answer fading in when its card is clicked."""

import svgwriter as svg

from .base import MARGIN, LessonSlide

QUESTIONS = (("Which planet is farthest from the Sun?", "Neptune, about 30 AU away"),
             ("How many Suns would fit across Betelgeuse?", "About 700"),
             ("Why are the planets drawn bigger than they are?", "At true size they would be invisible specks"))
BADGE = 48
"""Diameter of a card's number disc."""


class Quiz(LessonSlide):
    """Check your understanding: click a question to show its answer."""

    duration = 1.0
    title = "Check your understanding"
    subtitle = "Click a question to reveal its answer"

    def draw(self, doc: svg.Document) -> None:
        cards = []
        for number, (question, answer) in enumerate(QUESTIONS, start=1):
            digit = svg.text(str(number), font_size=BADGE * 0.5).as_role("on_star")
            badge = svg.VStack(digit, width=BADGE, height=BADGE, align="center", justify="center", fill="sun",
                               corner_radius=BADGE / 2)
            reveal = svg.text(answer, font_size=26, opacity=0).as_role("answer")
            lines = svg.VStack(svg.text(question, font_size=30).as_role("text"), reveal, gap=14, align="start")
            card = svg.HStack(badge, lines, gap=28, align="center", padding=(22, 32), width=self.page.width - 2 * MARGIN,
                              fill="card", corner_radius=16)
            card.interact.hover(opacity=0.9)
            reveal.animate.on("click", card).fade_in(0.4)
            cards.append(card)
        deck = doc.add(svg.VStack(*cards, gap=24))
        deck.below(self.header, gap=48, align="left")
