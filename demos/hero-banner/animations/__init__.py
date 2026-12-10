"""This project's per-frame animations; importing the package registers them for ``element.animate.<name>()``."""

from .drift import drift

__all__ = ["drift"]
