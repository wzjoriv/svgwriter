"""The menu cursor: a small pixel arrow that blinks beside the chosen entry."""

import svgwriter as svg

from ..pixels import sprite

ARROW = ("Y...", "YY..", "YYY.", "YYYY", "YYY.", "YY..", "Y...")


def cursor(*, cell: float = 3, beat: float = 1.0) -> svg.batch.Batch:
    """The arrow, lit most of each *beat* seconds and dark for its last quarter."""
    arrow = sprite(ARROW, {"Y": "#ffd166"}, cell=cell)
    arrow.add(svg.Animate(attribute_name="opacity", values="1;1;1;0", dur=beat, calc_mode="discrete",
                           repeat_count="indefinite"))
    return arrow
