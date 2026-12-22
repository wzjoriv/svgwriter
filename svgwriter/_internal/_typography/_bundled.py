"""
The font family shipped in the package: DejaVu Sans, cut down to Latin, Greek and common symbols.

It is registered as a built-in ``svg.registry.font`` family, so ``font_family="DejaVu Sans"`` draws the same
glyphs on every system. In the browser, where no fonts are installed, it is also the font of generic and
unknown family names. Its files are read on first use. DejaVu Sans is free to use and redistribute; its
license is ``fonts/LICENSE_DEJAVU`` next to this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

__all__ = ["BUNDLED_FAMILY", "BUNDLED_FILES", "BUNDLED_FOLDER", "bundled_files"]

BUNDLED_FAMILY: Final = "DejaVu Sans"
"""The family name of the bundled font."""
BUNDLED_FOLDER: Final = Path(__file__).resolve().parent / "fonts"
BUNDLED_FILES: Final = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
"""The regular and bold faces, made by ``python scripts/dev.py svgwriter bundled-font``."""


def bundled_files() -> list[Path]:
    """The bundled font files, regular first.

    Returns
    -------
    list of pathlib.Path
        One ``.ttf`` file per face.

    Examples
    --------
    >>> from svgwriter._internal._typography._bundled import bundled_files
    >>> [path.name for path in bundled_files()]
    ['DejaVuSans.ttf', 'DejaVuSans-Bold.ttf']
    """
    return [BUNDLED_FOLDER / name for name in BUNDLED_FILES]

