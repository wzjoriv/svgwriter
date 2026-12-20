"""Three feature cards in a row: a drawn icon, a title and two lines of words."""

import svgwriter as svg

CARDS = (
    ("Sketch", "Describe a picture in plain Python and see it appear as you type.", "M-10 8 L-6 -8 L8 -12 L10 4 Z"),
    ("Iterate", "Change a number and the whole layout follows: nothing is placed by hand.", "M-10 0 A10 10 0 1 1 0 10"),
    ("Ship", "Export the same drawing as a web page, a deck, a print or a clip.", "M-10 10 L0 -12 L10 10 L0 5 Z"),
)


def card(title: str, words: str, outline: str, *, href: str, width: float) -> svg.VStack:
    """One card *width* wide: its icon in a soft circle, the *title* and the *words*, linking to *href*."""
    icon = svg.Overlay(svg.path(outline, fill="none").as_role("icon"), width=52, height=52, corner_radius=26, fill="badge")
    body = svg.VStack(icon, svg.text(title, font_size=24, font_weight="bold").as_role("heading"),
                      svg.TextBlock(words, font_size=17, line_height=1.5).as_role("text"),
                      gap=14, width=width, height=232, padding=28, corner_radius=20, fill="card")
    body.link(href, target="_top")
    body.interact.hover(opacity=0.85)
    return body


def features(heading: str, *, href: str, width: float) -> svg.VStack:
    """The *heading* above three cards that share *width* between them."""
    each = (width - 2 * 24) / 3
    row = svg.HStack(*(card(*entry, href=f"{href}/{entry[0].lower()}", width=each) for entry in CARDS), gap=24, align="stretch")
    return svg.VStack(svg.text(heading, font_size=36, font_weight="bold").as_role("heading"), row, gap=36,
                      align="center")
