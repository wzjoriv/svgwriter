"""This project's animation presets; importing the package registers them for ``element.animate.<name>()``."""

from .flip import flip
from .scroll import scroll
from .twinkle import twinkle

__all__ = ["flip", "scroll", "twinkle"]
