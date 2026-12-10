"""This project's per-frame animations; importing the package registers them for ``element.animate.<name>()``."""

from .orbit import orbit

__all__ = ["orbit"]
