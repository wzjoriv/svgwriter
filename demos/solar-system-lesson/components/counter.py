"""A mechanical counter: one wheel of digits per place, rolling like an odometer."""

import svgwriter as svg


class Counter:
    """*places* digit wheels behind a window *size* tall; :attr:`group` is the window, ready to place or stack.

    :meth:`show` turns the wheels to a value; a higher wheel turns only while the wheel below it rolls
    from 9 to 0, as on an odometer. The wheels below the window are clipped away, so layouts measure only
    the window.
    """

    def __init__(self, *, places: int, size: float) -> None:
        self.size = size
        width = size * 0.62
        self.group = svg.Group()
        self.wheels = []
        for place in range(places):
            wheel = svg.Group()
            for digit in range(11):
                wheel += svg.text(str(digit % 10), x=width * (places - 0.5 - place), y=size * (0.8 + digit),
                                  font_size=size, text_anchor="middle").as_role("title")
            self.group += wheel
            self.wheels.append(wheel)
        self.group.clip(svg.rect(0, 0, width * places, size))

    def show(self, value: float) -> None:
        """Turn the wheels to *value*; fractions roll the lowest wheel part of the way."""
        for place, wheel in enumerate(self.wheels):
            unit = 10 ** place
            position = value // unit % 10
            below = value % unit
            position += min(max(below - (unit - 1), 0.0), 1.0) if place else value % 1
            wheel.matrix = svg.Matrix.translate(0, -position * self.size)
