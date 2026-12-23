"""Keep the Inkscape extensions' icon and theme menus in step with svg.icons and svg.themes."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from ._inkscape import PLUGIN

__all__ = ["check", "write"]


def _label(name: str) -> str:
    return name.replace("_", " ").capitalize()


def _icons() -> list[tuple[str, str]]:
    import svgwriter as svg

    return [(name, f"{_label(name.split('.')[0])}: {_label(name.split('.', 1)[1])}")
            for name in svg.icons.list() if "." in name]


def _themes() -> list[tuple[str, str]]:
    import svgwriter as svg

    return [(name, name.replace("-", " ").replace("_", " ").title()) for name in svg.themes.list()]


MENUS: dict[tuple[str, str], Callable[[], list[tuple[str, str]]]] = {
    ("svgwriter_icon.inx", "name"): _icons,
    ("svgwriter_theme.inx", "theme"): _themes,
}
"""Each generated menu, by extension file and parameter, and the choices it lists."""


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _rewritten(text: str, param: str, options: list[tuple[str, str]]) -> str:
    """*text* with the options of the ``<param name=param>`` menu replaced by *options*."""
    block = re.compile(rf'(<param name="{re.escape(param)}"[^>]*>\n)((?:[ \t]*<option [^\n]*\n)*)')
    found = block.search(text)
    if found is None:
        raise RuntimeError(f"no <param name={param!r}> menu with options")
    indent = re.match(r"[ \t]*", found.group(2)).group() if found.group(2) else "    "  # type: ignore[union-attr]
    lines = "".join(f'{indent}<option value="{_escape(value)}">{_escape(label)}</option>\n' for value, label in options)
    return text[:found.start(2)] + lines + text[found.end(2):]


def _updates() -> dict[Path, str]:
    changed: dict[Path, str] = {}
    for (name, param), choices in MENUS.items():
        path = PLUGIN / name
        text = changed.get(path) or path.read_text(encoding="utf-8")
        new = _rewritten(text, param, choices())
        if new != path.read_text(encoding="utf-8"):
            changed[path] = new
    return changed


def write() -> list[Path]:
    """Rewrite the generated menus; return the files that changed."""
    changed = _updates()
    for path, text in changed.items():
        path.write_bytes(text.encode("utf-8"))
    return list(changed)


def check() -> list[Path]:
    """The extension files whose generated menus are stale."""
    return list(_updates())
