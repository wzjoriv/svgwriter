"""The parts of the demo: the animal drawings (one module each), the card (``card/``) and the table (``table/``)."""

from .animals import DRAWINGS
from .card import MARGIN, RARITIES, Animal, card_back, card_face

__all__ = ["DRAWINGS", "MARGIN", "RARITIES", "Animal", "card_back", "card_face"]
