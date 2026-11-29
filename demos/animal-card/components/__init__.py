"""The parts of the card: the animal drawings (one module each), the stat bars and the card face that holds them."""

from .animals import DRAWINGS
from .card import MARGIN, Animal, card_face
from .stats import stat_bar

__all__ = ["DRAWINGS", "MARGIN", "Animal", "card_face", "stat_bar"]
