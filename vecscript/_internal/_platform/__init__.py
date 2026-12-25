"""
The platform layer: operating system, Linux distribution, external programs, optional libraries and fonts.

Everything that differs between Windows, macOS, Linux distributions and Pyodide lives here; the rest of
the library asks this package instead of checking ``sys.platform`` or ``shutil.which`` itself.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ._browser import can_wait, defined, in_browser, javascript, page_clipboard, wait
    from ._capabilities import (
        Capabilities,
        Capability,
        available,
        capabilities,
        capability_of,
        find_executable,
        missing,
    )
    from ._fonts import (
        FontSummary,
        fallback_families,
        font_dirs,
        font_summary,
        generic_candidates,
        metric_aliases,
        scans_fallback,
    )
    from ._hints import install_hint, layouts_hint, system_packages_hint
    from ._process import Watchdog, kill_tree, open_tree, run_tree
    from ._system import (
        System,
        cache_dir,
        distro_system,
        has_display,
        in_notebook,
        open_browser,
        parse_os_release,
        system,
        temp_dir,
    )

_LAZY: dict[str, str] = {
    "can_wait": "._browser",
    "defined": "._browser",
    "in_browser": "._browser",
    "javascript": "._browser",
    "page_clipboard": "._browser",
    "wait": "._browser",
    "Capabilities": "._capabilities",
    "Capability": "._capabilities",
    "available": "._capabilities",
    "capabilities": "._capabilities",
    "capability_of": "._capabilities",
    "find_executable": "._capabilities",
    "missing": "._capabilities",
    "FontSummary": "._fonts",
    "fallback_families": "._fonts",
    "font_dirs": "._fonts",
    "font_summary": "._fonts",
    "generic_candidates": "._fonts",
    "metric_aliases": "._fonts",
    "scans_fallback": "._fonts",
    "install_hint": "._hints",
    "layouts_hint": "._hints",
    "system_packages_hint": "._hints",
    "Watchdog": "._process",
    "kill_tree": "._process",
    "open_tree": "._process",
    "run_tree": "._process",
    "System": "._system",
    "cache_dir": "._system",
    "distro_system": "._system",
    "has_display": "._system",
    "in_notebook": "._system",
    "open_browser": "._system",
    "parse_os_release": "._system",
    "system": "._system",
    "temp_dir": "._system",
}
"""Each name with its module, imported on first use so importing a font helper does not start subprocess or shutil."""

__all__ = [
    "Capabilities",
    "Watchdog",
    "Capability",
    "FontSummary",
    "System",
    "available",
    "cache_dir",
    "can_wait",
    "capabilities",
    "capability_of",
    "defined",
    "distro_system",
    "fallback_families",
    "find_executable",
    "font_dirs",
    "font_summary",
    "generic_candidates",
    "has_display",
    "in_browser",
    "in_notebook",
    "install_hint",
    "javascript",
    "kill_tree",
    "layouts_hint",
    "metric_aliases",
    "missing",
    "open_browser",
    "open_tree",
    "page_clipboard",
    "parse_os_release",
    "run_tree",
    "scans_fallback",
    "system",
    "system_packages_hint",
    "temp_dir",
    "wait",
]


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        value = getattr(importlib.import_module(_LAZY[name], __name__), name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
