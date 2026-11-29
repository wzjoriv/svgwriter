"""The animals: each one's card text and a flat drawing made of simple shapes in a 120 x 120 box."""

from collections.abc import Callable
from typing import NamedTuple

import svgwriter as svg

INK = "#1e293b"
WHITE = "#ffffff"


def fox(doc: svg.Document) -> None:
    """A fox's face: pointed ears, an orange head narrowing to the nose, white cheeks."""
    orange, dark = "#f97316", "#9a3412"
    doc.polygon([(20, 46), (28, 8), (54, 32)], fill=orange)
    doc.polygon([(92, 8), (100, 46), (66, 32)], fill=orange)
    doc.polygon([(27, 38), (31, 18), (45, 32)], fill=dark)
    doc.polygon([(89, 18), (93, 38), (75, 32)], fill=dark)
    doc.path("M16 44 Q60 18 104 44 L60 108 Z", fill=orange)
    doc.path("M16 44 Q36 74 60 80 Q84 74 104 44 L60 108 Z", fill=WHITE)
    for x in (44, 76):
        doc.circle(x, 58, 5, fill=INK)
    doc.circle(60, 102, 6, fill=INK)


def owl(doc: svg.Document) -> None:
    """An owl: ear tufts, a round body with a pale belly, big eyes and a small beak."""
    brown, belly, beak = "#a16207", "#fde68a", "#f59e0b"
    doc.polygon([(26, 30), (30, 6), (48, 26)], fill=brown)
    doc.polygon([(94, 30), (90, 6), (72, 26)], fill=brown)
    doc.ellipse(60, 66, 38, 46, fill=brown)
    doc.ellipse(60, 84, 24, 26, fill=belly)
    for x in (44, 76):
        doc.circle(x, 48, 15, fill=WHITE)
        doc.circle(x, 49, 7, fill=INK)
    doc.polygon([(54, 60), (66, 60), (60, 72)], fill=beak)
    for x in (48, 72):
        doc.rect(x - 6, 108, 12, 6, rx=3, fill=beak)


def turtle(doc: svg.Document) -> None:
    """A turtle from the side: a domed shell with plates, a round head, short legs and a tail."""
    shell, rim, plate, skin = "#16a34a", "#15803d", "#4ade80", "#86efac"
    for x in (26, 48, 70):
        doc.rect(x, 80, 14, 20, rx=6, fill=skin)
    doc.polygon([(6, 84), (20, 78), (20, 88)], fill=skin)
    doc.circle(100, 68, 14, fill=skin)
    doc.circle(104, 64, 3, fill=INK)
    doc.path("M14 86 A44 44 0 0 1 98 86 Z", fill=shell)
    doc.circle(56, 64, 11, fill=plate)
    doc.circle(34, 76, 7, fill=plate)
    doc.circle(78, 76, 7, fill=plate)
    doc.rect(10, 84, 92, 7, rx=3.5, fill=rim)


class Animal(NamedTuple):
    """One card's content: the habitat badge, the three stats out of ten, the fun fact and the drawing."""

    habitat: str
    stats: dict[str, int]
    fact: tuple[str, str]
    draw: Callable[[svg.Document], None]


ANIMALS = {
    "Fox": Animal("Forest", {"speed": 8, "size": 4, "smarts": 9},
                  ("Uses the Earth's magnetic field", "to aim its pounce."), fox),
    "Owl": Animal("Night sky", {"speed": 6, "size": 3, "smarts": 7},
                  ("Can turn its head about", "270 degrees."), owl),
    "Turtle": Animal("Pond", {"speed": 2, "size": 5, "smarts": 5},
                     ("Some kinds can breathe", "through their tail end."), turtle),
}
"""The animals the card can show, by name."""
