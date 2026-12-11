"""Install the Inkscape extensions from plugins/inkscape into this user's Inkscape extensions folder."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

__all__ = ["PLUGIN", "install", "target_folder"]

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "inkscape"
PATTERNS = ("*.inx", "*.py")
FOLDER_NAME = "svgwriter"


def target_folder() -> Path:
    """Inkscape's user extensions folder for svgwriter: %APPDATA%/inkscape/extensions on Windows,
    ~/Library/Application Support/org.inkscape.Inkscape/config/inkscape/extensions on macOS,
    $XDG_CONFIG_HOME (or ~/.config)/inkscape/extensions elsewhere."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "org.inkscape.Inkscape" / "config"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "inkscape" / "extensions" / FOLDER_NAME


def install(target: Path, *, dry_run: bool = False) -> list[Path]:
    """Copy every extension file into *target*, replacing older copies; return the files written."""
    sources = sorted(path for pattern in PATTERNS for path in PLUGIN.glob(pattern))
    written = [target / source.name for source in sources]
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)
        for source, destination in zip(sources, written, strict=True):
            shutil.copy2(source, destination)
    return written
