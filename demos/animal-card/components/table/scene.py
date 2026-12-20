"""The table scene at one moment of the loop: the table and mat, both decks and discard piles, the dealt cards on
their way or in their slots, and both hands.

The picture keeps the same elements in the same order on every frame, only their transforms and opacities
change, so the animated SVG keeps one copy of each card and animates it.
"""

import math
from collections.abc import Callable, Sequence
from typing import NamedTuple

import numpy as np
from animations import table as timeline

import svgwriter as svg

from .hands import opponent_hand, player_hand
from .mat import ZONES, markings, zone
from .stage import CARD, DECK, FRAME, MAT_TOP, Placement, Stage, stage, vec

ROOM = svg.LinearGradient(svg.Stop(0, "#0b1020"), svg.Stop(1, "#26324d"), x1=0, y1=0, x2=0, y2=1)
"""The dark room behind the table."""
LAMP = svg.RadialGradient(svg.Stop(0.55, "#000000", 0), svg.Stop(1, "#000000", 0.55), cx=0.5, cy=0.42, r=0.75)
"""The lamp over the table: the light falls off towards the corners of the picture."""
ARC = 0.45
"""How high a dealt card rises at the middle of its flight."""
RISE = 0.22
"""How high the active card floats once it lifts."""


class Deal(NamedTuple):
    """One dealt card: whose it is, the zone it goes to, the animal on it and whether it lands face up."""

    opponent: bool
    zone: str
    animal: str
    face_up: bool


class Hands(NamedTuple):
    """What the table shows besides the deal: the player's hand and each side's discard pile."""

    player: Sequence[str]
    opponent_count: int
    discards: tuple[str, str]


Art = Callable[[str], svg.Element]
"""Gives a fresh copy of a card's drawing: an animal's front by name, or the back for ``"back"``."""


def _turned(where: Placement, turn: float, rise: float) -> tuple[Placement, Placement, bool]:
    """*where* turned *turn* (0 to 1) of the way over about its long edge and raised by *rise*.

    Returns the back's placement, the front's (mirrored back, so the front never shows reversed) and whether
    the front is the side facing up.
    """
    angle = math.pi * turn
    up = vec(0, 1, 0)
    across = where.across * math.cos(angle) + up * math.sin(angle)
    lift = up * (rise + CARD[0] / 2 * math.sin(angle))
    back = Placement(where.center + lift, across, where.down, where.size)
    front = Placement(where.center + lift, -across, where.down, where.size)
    return back, front, turn > 0.5


def _card(view: Stage, art: Art, animal: str, where: Placement, *, turn: float, rise: float, width: float,
          height: float, glint: svg.Element | None = None) -> svg.Group:
    """One card with its shadow: its back and front both kept, the side facing down not displayed."""
    back_at, front_at, face_up = _turned(where, turn, rise)
    shadow = view.shadow(Placement(where.center + vec(0, rise, 0), where.across, where.down, where.size))
    back = view.decal(art("back"), width, height, back_at)
    front_art = art(animal)
    if glint is not None:
        front_art = svg.Group(front_art, glint)
    front = view.decal(front_art, width, height, front_at)
    back.set("display", "none" if face_up else "inline")
    front.set("display", "inline" if face_up else "none")
    return svg.Group(shadow, back, front)


def _flight(start: Placement, end: Placement, share: float) -> Placement:
    """A card *share* of the way from *start* to *end*, its center on an arc."""
    center = start.center + (end.center - start.center) * share + vec(0, ARC * math.sin(math.pi * share), 0)
    across = start.across + (end.across - start.across) * share
    across = across / np.linalg.norm(across)
    down = np.cross(across, vec(0, 1, 0))
    return Placement(center, across, down, end.size)


def table_scene(t: float, art: Art, deals: Sequence[Deal], hands: Hands, *, width: float, height: float,
                glint: Callable[[float], svg.Element]) -> svg.Group:
    """The table at *t* seconds into the loop; card drawings come from *art*, each *width* by *height*.

    *glint* gives the band of light at a share of the way across a card, for the active card.
    """
    decks = (ZONES["deck"], (-ZONES["deck"][0], -ZONES["deck"][1]))
    view = stage(decks)
    picture = svg.Group(svg.rect(0, 0, *FRAME, fill=ROOM), view.view.copy())
    picture.add(view.planks())
    picture.add(markings(view))
    for opponent in (False, True):
        top = zone("deck", opponent=opponent, y=MAT_TOP + DECK + 0.002)
        picture.add(view.decal(art("back"), width, height, top))
    picture.add(opponent_hand(view, [art("back") for _ in range(hands.opponent_count)], width, height))
    for opponent, animal in zip((False, True), hands.discards, strict=True):
        spot = zone("discard", opponent=opponent)
        picture.add(_card(view, art, animal, spot, turn=1, rise=0, width=width, height=height))
    shown = timeline.shown(t)
    for index, deal in enumerate(deals):
        start = zone("deck", opponent=deal.opponent, y=MAT_TOP + DECK + 0.004)
        end = zone(deal.zone, opponent=deal.opponent)
        share = timeline.dealt(index, t) if t >= timeline.FIRST_DEAL else 1.0
        where = _flight(start, end, share)
        active = deal.zone == "active" and not deal.opponent
        if active:
            turn, rise = timeline.flipped(t), RISE * timeline.lifted(t)
        else:
            turn, rise = (share if deal.face_up else 0.0), 0.0
        sheen = glint(timeline.glinting(t)) if active else None
        card = _card(view, art, deal.animal, where, turn=turn, rise=rise, width=width, height=height, glint=sheen)
        waiting = timeline.FIRST_DEAL <= t < timeline.FIRST_DEAL + index * timeline.DEAL_STEP
        card.opacity = shown if t < timeline.FIRST_DEAL else 1.0
        card.set("display", "none" if waiting or shown == 0 else "inline")
        picture.add(card)
    picture.add(svg.rect(0, 0, *FRAME, fill=LAMP))
    picture.add(player_hand([art(name) for name in hands.player], width, height))
    return picture.clip(svg.rect(0, 0, *FRAME))
