"""Three feature cards in a row: an icon from the catalog, a title and two lines of words."""

import vecscript as vs

CARDS = (
    ("Sketch", "Describe a picture in plain Python and see it appear as you type.", "edit"),
    ("Iterate", "Change a number and the whole layout follows: nothing is placed by hand.", "refresh"),
    ("Ship", "Export the same drawing as a web page, a deck, a print or a clip.", "upload"),
)


def card(title: str, words: str, symbol: str, *, href: str, width: float) -> vs.VStack:
    """One card *width* wide: its icon in a soft circle, the *title* and the *words*, linking to *href*."""
    icon = vs.Overlay(vs.icon(symbol, 28).as_role("icon"), width=52, height=52, corner_radius=26, fill="badge")
    body = vs.VStack(icon, vs.text(title, font_size=24, font_weight="bold").as_role("heading"),
                      vs.TextBlock(words, font_size=17, line_height=1.5).as_role("text"),
                      gap=14, width=width, height=232, padding=28, corner_radius=20, fill="card")
    body.link(href, target="_top")
    body.interact.hover(opacity=0.85)
    return body


def features(heading: str, *, href: str, width: float) -> vs.VStack:
    """The *heading* above three cards that share *width* between them."""
    each = (width - 2 * 24) / 3
    row = vs.HStack(*(card(*entry, href=f"{href}/{entry[0].lower()}", width=each) for entry in CARDS), gap=24, align="stretch")
    return vs.VStack(vs.text(heading, font_size=36, font_weight="bold").as_role("heading"), row, gap=36,
                      align="center")
