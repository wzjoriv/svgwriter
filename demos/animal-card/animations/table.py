"""The table's timeline: when each card is dealt, when the active card flips, lifts and glints, and when the table
clears for the next round. Each function maps the loop's clock *t* (seconds) to a share from 0 to 1.

The loop starts on a full table, so its first and last frames match: the cards fade away, are dealt again one by
one, the active card turns face up and rises, and a glint crosses it.
"""

LOOP = 8.0
"""Seconds before the animation repeats."""
CLEAR = (0.9, 0.6)
"""When the dealt cards fade away, and for how long."""
FIRST_DEAL, DEAL_STEP, FLIGHT = 1.7, 0.42, 0.55
"""When the first card leaves its deck, the time between two cards, and how long one is in the air."""
FLIP = (5.3, 0.6)
LIFT = (6.1, 0.5)
GLINT = (6.7, 1.0)
"""When the active card turns face up, rises, and catches the light, and how long each takes."""


def smooth(share: float) -> float:
    """*share*, clamped to 0..1, eased in and out."""
    share = min(max(share, 0.0), 1.0)
    return share * share * (3 - 2 * share)


def between(t: float, span: tuple[float, float]) -> float:
    """How far *t* is through ``span = (start, duration)``, eased."""
    return smooth((t - span[0]) / span[1])


def dealt(index: int, t: float) -> float:
    """How far card *index* of the deal is on its way from its deck to its slot."""
    return between(t, (FIRST_DEAL + index * DEAL_STEP, FLIGHT))


def shown(t: float) -> float:
    """How much of the dealt cards shows: all of them until the table clears, none until they are dealt again."""
    return 1 - between(t, CLEAR) if t < FIRST_DEAL else 1.0


def flipped(t: float) -> float:
    """How far the active card has turned over: 0 face down, 1 face up."""
    return 1.0 if t < FIRST_DEAL else between(t, FLIP)


def lifted(t: float) -> float:
    """How high the active card floats: 1 risen, 0 lying on the mat."""
    return 1 - between(t, CLEAR) if t < FIRST_DEAL else between(t, LIFT)


def glinting(t: float) -> float:
    """Where the glint is across the active card: 0 before it, 1 past it."""
    return between(t, GLINT)
