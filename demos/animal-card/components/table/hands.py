"""The two hands: the player's held up close and fanned towards the viewer, the opponent's held up across the mat
with the backs towards us."""

from collections.abc import Sequence

import svgwriter as svg
from svgwriter import scene3d

from .stage import CARD, FRAME, MAT, Stage, upright, vec

FAN = 9.0
"""Degrees between two neighbors in a fan."""
NEAR_SCALE = 0.78
"""Size of a card in the player's hand, as a share of the card drawing."""
SHOWN = 0.72
"""Share of the middle card of the player's hand above the bottom edge of the picture."""
LEAN = 18
"""Degrees the opponent's hand leans back from upright."""
REACH = 2.0
"""Distance from the player's cards to the point they fan about, in card heights."""


def player_hand(cards: Sequence[svg.Element], width: float, height: float) -> svg.Group:
    """*cards* (each drawn *width* by *height*) fanned at the bottom of the picture, their lower part out of view."""
    hand = svg.Group()
    count = len(cards)
    scale = NEAR_SCALE
    middle = (FRAME[0] / 2, FRAME[1] - height * scale * SHOWN + height * scale / 2)
    pivot = (middle[0], middle[1] + height * scale * REACH)
    for index, card in enumerate(cards):
        angle = (index - (count - 1) / 2) * FAN
        left, top = middle[0] - width * scale / 2, middle[1] - height * scale / 2
        for spread, darkness in ((10, 0.08), (5, 0.12)):
            shade = svg.rect(left - spread, top + 14 - spread, width * scale + 2 * spread, height * scale + 2 * spread,
                             rx=12 + spread, fill="#000000", opacity=darkness)
            hand.add(shade.rotate(angle, about=pivot))
        card.apply(svg.Matrix(scale, 0, 0, scale, left, top))
        hand.add(card.rotate(angle, about=pivot))
    return hand


def opponent_hand(stage: Stage, backs: Sequence[svg.Element], width: float, height: float) -> svg.Group:
    """*backs* held up past the far edge of the mat, fanned, leaning back a little, seen from behind."""
    held = scene3d.Group3D().translate(0, -1.05, -MAT[1] / 2 - 0.5).rotate_x(-LEAN)
    fan = held.add(scene3d.Arc3D(*(scene3d.Node() for _ in backs), axis="z", radius=CARD[1] * 1.15, step=FAN * 1.2))
    hand = svg.Group()
    for index, (back, slot) in enumerate(zip(backs, fan, strict=True)):
        hand.add(stage.decal(back, width, height, upright(slot, nudge=vec(0, 0, -0.004 * index))))
    return hand
