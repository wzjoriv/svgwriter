"""The hero's words: the headline with its tagline, and the call-to-action button."""

import svgwriter as svg

BUTTON = (168, 52)   # width and height of the button
LABEL_SIZE = 18


def headline_block(headline: str, tagline: str, *, x: float, y: float) -> svg.Group:
    """The bold *headline* with its baseline at (*x*, *y*) and *tagline* below it."""
    block = svg.Group()
    block.text(headline, x=x, y=y, font_size=44, font_weight="bold").as_role("title")
    block.text(tagline, x=x, y=y + 42, font_size=18).as_role("subtitle")
    return block


def cta_button(label: str, *, x: float, y: float) -> svg.Group:
    """A pill button with its top-left corner at (*x*, *y*) that dims on hover and flashes when pressed."""
    width, height = BUTTON
    button = svg.Group()
    button.rect(x, y, width, height, rx=height / 2).as_role("button")
    button.text(label, x=x + width / 2, y=y + height / 2 + LABEL_SIZE / 3, font_size=LABEL_SIZE,
                font_weight="bold", text_anchor="middle").as_role("button.label")
    button.interact.button()
    return button
