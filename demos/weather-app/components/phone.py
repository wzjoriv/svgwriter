"""The phone: the built-in dark phone frame around a screen filled with the evening sky."""

import svgwriter as svg

SCREEN = (360, 760)
"""Width and height of a screen."""


def phone(content: svg.Element, *, backdrop: svg.types.PaintLike) -> svg.frames.DeviceFrame:
    """*content*, drawn in screen coordinates, on a sky of *backdrop* inside a dark phone frame.

    The frame draws the status bar and the home indicator over the screen and clips it to its rounded corners.
    """
    screen = svg.Group(svg.rect(0, 0, *SCREEN, fill=backdrop), content)
    return svg.frames.phone(screen, SCREEN, dark=True)
