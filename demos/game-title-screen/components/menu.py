"""The menu: a column of lit buttons that dim under the pointer and flash when pressed."""

import svgwriter as svg

BUTTON = (220, 36)   # width and height of a button
GAP = 12             # space between buttons
LABEL_SIZE = 18


def menu(labels: tuple[str, ...], *, effect: str) -> svg.VStack:
    """One button per entry of *labels*, each shape carrying *effect* and each label in the theme's ink."""
    width, height = BUTTON
    buttons = []
    for label in labels:
        button = svg.Group()
        button.rect(0, 0, width, height, rx=height / 2, stroke_width=2).effect(effect)
        button.text(label, x=width / 2, y=height / 2 + LABEL_SIZE / 3, font_size=LABEL_SIZE,
                    text_anchor="middle").as_role("label")
        button.interact.button()
        buttons.append(button)
    return svg.VStack(*buttons, gap=GAP, measure="geometry")   # the glows may bleed into the gaps
