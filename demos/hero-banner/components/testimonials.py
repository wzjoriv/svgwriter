"""Two quotes in speech bubbles, and the closing call to action under them."""

import svgwriter as svg

from .hero import cta_button

QUOTES = (
    ("It replaced three tools in our design review. Everything lines up without a single pixel nudge.",
     "Ana Ruiz, design lead"),
    ("We rebuilt the whole brand kit in an afternoon, and it exports to every format we need.",
     "Kofi Mensah, studio owner"),
)
BORDER = 1.5
"""Stroke width of the bubbles (the theme's ``quote`` role); half of it lies outside each bubble."""


def quote(words: str, who: str, *, width: float) -> svg.VStack:
    """A bubble holding *words* and the speaker *who* under it."""
    words = svg.TextBlock(words, width=width - 52, font_size=18, line_height=1.5).as_role("text")
    bubble = svg.Callout(words, font_size=18, padding=26, tail="bottom-left", tail_offset=(40, 18), corner_radius=20,
                         fill="quote")
    return svg.VStack(bubble, svg.text(who, font_size=16, font_weight="bold").as_role("caption"), gap=14)


def testimonials(*, href: str, width: float) -> svg.VStack:
    """The quotes side by side over a call-to-action band, *width* wide."""
    each = (width - 32) / 2 - BORDER
    row = svg.HStack(*(quote(*entry, width=each) for entry in QUOTES), gap=32, align="start")
    band = svg.VStack(svg.text("Ready to make something?", font_size=32, font_weight="bold").as_role("band.title"),
                      cta_button("Start free", href=f"{href}/start", role="button.light"), gap=22, align="center",
                      width=width, padding=(44, 0), corner_radius=24, fill="band")
    return svg.VStack(row, band, gap=56, align="stretch", width=width)
