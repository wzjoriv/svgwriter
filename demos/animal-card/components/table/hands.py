"""The two hands: the player's held up close and fanned towards the viewer, the opponent's held up across the mat
with the backs towards us."""

import math
from collections.abc import Sequence

import svgwriter as svg

from .stage import CARD, FRAME, MAT, Placement, Stage, vec

FAN = 9.0
"""Degrees between two neighbors in a fan."""
NEAR_SCALE = 0.78
"""Size of a card in the player's hand, as a share of the card drawing."""
SHOWN = 0.72
"""Share of the middle card of the player's hand above the bottom edge of the picture."""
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
    hand = svg.Group()
    count = len(backs)
    lean = math.radians(18)
    up = vec(0, math.cos(lean), -math.sin(lean))
    pivot = vec(0, -1.05, -MAT[1] / 2 - 0.5)
    for index, back in enumerate(backs):
        angle = math.radians((index - (count - 1) / 2) * FAN * 1.2)
        rise = up * math.cos(angle) + vec(math.sin(angle), 0, 0)
        across = vec(math.cos(angle), 0, 0) - up * math.sin(angle)
        center = pivot + rise * (CARD[1] * 1.15) + vec(0, 0, -0.004 * index)
        hand.add(stage.decal(back, width, height, Placement(center, across, -rise)))
    return hand
