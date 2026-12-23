"""The phone: the built-in phone mockup, on the dark side of the theme, around a screen filled with the evening sky."""

import svgwriter as svg

SCREEN = (360, 760)
"""Width and height of a screen."""


def phone(content: svg.Element, *, backdrop: svg.types.PaintLike) -> svg.mockups.Phone:
    """*content*, drawn in screen coordinates, on a sky of *backdrop* inside a dark phone mockup.

    The phone draws the status bar and the home indicator over the screen and clips it to its rounded corners. The
    phone shows the theme's dark side; the screen goes back to the light side, whose roles it is styled with.
    """
    screen = svg.Group(svg.rect(0, 0, *SCREEN, fill=backdrop), content, color_scheme="light")
    return svg.mockups.Phone(screen, SCREEN, color_scheme="dark")
