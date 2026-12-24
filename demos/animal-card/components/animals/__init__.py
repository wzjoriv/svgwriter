"""The animal drawings: one module per animal, each with ``draw(doc)`` that draws it in a 120 x 120 box, built from
one main shape with boolean operations, offsets and points on its outline (see ``_parts``).

Adding an animal is one module here and one row in ``assets/data/animals.csv``; the module's name, capitalized,
is the animal's name on the card.
"""

import importlib
import pkgutil
from collections.abc import Callable

import svgwriter as svg

Drawing = Callable[[svg.Group], None]


def _drawings() -> dict[str, Drawing]:
    """Every public module of this package, as ``{"Fox": fox.draw, ...}``."""
    found = {}
    for module in pkgutil.iter_modules(__path__):
        if not module.name.startswith("_"):
            found[module.name.capitalize()] = importlib.import_module(f"{__name__}.{module.name}").draw
    return found


DRAWINGS = _drawings()
"""Each animal's drawing function, by its card name."""

__all__ = ["DRAWINGS", "Drawing"]
