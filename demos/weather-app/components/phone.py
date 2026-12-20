"""The phone: a dark bezel with rounded corners around a screen, a status bar and a home bar."""

import svgwriter as svg

SCREEN = (360, 760)
"""Width and height of a screen."""
BEZEL = 12
"""Width of the frame around the screen."""
CORNER = 46
"""Corner radius of the screen; the frame's is this plus the bezel."""


def status_bar(width: float) -> svg.Group:
    """The clock at the left, the camera pill in the middle, signal bars and a battery at the right."""
    clock = svg.text("9:41", x=34, y=31, font_size=15, font_weight="bold").as_role("screen.text")
    pill = svg.rect(width / 2 - 52, 12, 104, 30, rx=15).as_role("phone.bezel")
    bars = [svg.rect(width - 96 + 6 * step, 28 - 3 * step, 4, 4 + 3 * step, rx=1).as_role("screen.icon")
            for step in range(4)]
    battery = [svg.rect(width - 64, 19, 26, 13, rx=4, fill="none", stroke_width=1.4).as_role("screen.outline"),
               svg.rect(width - 62, 21, 18, 9, rx=2).as_role("screen.icon"),
               svg.rect(width - 37, 23, 2, 5, rx=1).as_role("screen.icon")]
    return svg.Group(clock, pill, *bars, *battery)


def phone(content: svg.Element, *, backdrop: svg.types.PaintLike) -> svg.Group:
    """*content*, drawn in screen coordinates, inside a phone frame whose corner is at the origin.

    The screen is filled with *backdrop* and everything on it is clipped to its rounded corners.
    """
    width, height = SCREEN
    screen = svg.Group(svg.rect(0, 0, width, height, fill=backdrop), content, status_bar(width),
                       svg.rect(width / 2 - 66, height - 16, 132, 5, rx=2.5).as_role("screen.icon"))
    screen.clip(svg.rect(0, 0, width, height, rx=CORNER))
    screen.translate(BEZEL, BEZEL)
    frame = svg.rect(0, 0, width + 2 * BEZEL, height + 2 * BEZEL, rx=CORNER + BEZEL).as_role("phone.bezel")
    edge = svg.rect(1.5, 1.5, width + 2 * BEZEL - 3, height + 2 * BEZEL - 3, rx=CORNER + BEZEL - 1.5,
                    fill="none").as_role("phone.edge")
    return svg.Group(frame, edge, screen)
