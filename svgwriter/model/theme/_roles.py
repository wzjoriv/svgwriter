"""
The standard derived palette entries and role styles shared by every built-in theme.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ._constants import (
    BORDER_MIX,
    HEADING_LEVELS,
    HEADING_TOP_STEPS,
    LINE_WIDTH,
    MUTED_MIX,
    SHADOW_ALPHA,
    THIN_LINE_WIDTH,
)

if TYPE_CHECKING:
    from .theme import Theme

__all__ = ["DERIVED_PALETTE", "STANDARD_ROLES"]


DERIVED_PALETTE: dict[str, str] = {
    "border": f"=mix({{palette.foreground}}, {{palette.background}}, {BORDER_MIX})",
    "muted": f"=mix({{palette.foreground}}, {{palette.background}}, {MUTED_MIX})",
    "shadow": f"=alpha({{palette.foreground}}, {SHADOW_ALPHA})",
    "on_primary": "=readable({palette.primary}, {palette.background}, {palette.foreground})",
    "link": "{palette.secondary}",
}


def _text(color: str, size: str, weight: str = "regular", family: str = "{fonts.family}") -> dict[str, object]:
    return {"fill": color, "stroke": "none", "font-family": family,
            "font-size": "{fonts.sizes." + size + "}", "font-weight": "{fonts.weights." + weight + "}"}


def _scaled(steps: int) -> str:
    """The font size *steps* scale steps from ``fonts.scale.base`` (negative steps are smaller)."""
    if steps == 0:
        return "{fonts.scale.base}"
    factor = " * ".join(["{fonts.scale.ratio}"] * abs(steps))
    return "={fonts.scale.base} " + ("* " if steps > 0 else "/ (") + factor + ("" if steps > 0 else ")")


def _scale_text(color: str, steps: int, weight: str = "regular", **extra: object) -> dict[str, object]:
    return {"fill": color, "stroke": "none", "font-family": "{fonts.family}", "font-size": _scaled(steps),
            "font-weight": "{fonts.weights." + weight + "}", **extra}


def _fill(color: str) -> dict[str, object]:
    return {"fill": color, "stroke": "none"}


def _stroke(color: str, width: float = LINE_WIDTH) -> dict[str, object]:
    return {"fill": "none", "stroke": color, "stroke-width": width}


STANDARD_ROLES: dict[str, dict[str, object] | Callable[[Theme], object]] = {
    "background": _fill("{palette.background}"),
    "surface": _fill("{palette.surface}"),
    "box": {"fill": "{palette.surface}", "stroke": "{palette.border}", "stroke-width": THIN_LINE_WIDTH},
    "shape": _fill("{palette.primary}"),
    "accent": _fill("{palette.accent}"),
    "shadow": _fill("{palette.shadow}"),
    "outline": _stroke("{palette.border}", THIN_LINE_WIDTH),
    "line": _stroke("{palette.primary}"),
    "grid": _stroke("{palette.border}", THIN_LINE_WIDTH),
    "dot": {"fill": "{palette.accent}", "stroke": "{palette.primary}", "stroke-width": THIN_LINE_WIDTH},
    "pattern": _fill("{palette.primary}"),
    "filter.shadow": {"flood-color": "{palette.shadow}"},
    "filter.ink": {"flood-color": "{palette.foreground}"},
    "ink": {"stroke": "{palette.foreground}"},
    "arrow.line": _stroke("{palette.foreground}"),
    "arrow.head": _fill("{palette.foreground}"),
    "text": _text("{palette.foreground}", "text"),
    "title": _text("{palette.primary}", "title", "bold"),
    "subtitle": _text("{palette.muted}", "subtitle"),
    "caption": _text("{palette.muted}", "caption"),
    "code": _text("{palette.foreground}", "text", family="{fonts.monospace}"),
    "label": _text("{palette.on_primary}", "text", "bold"),
    "body": _scale_text("{palette.foreground}", 0),
    **{f"heading.{level}": _scale_text("{palette.foreground}", HEADING_TOP_STEPS + 1 - level, "bold")
       for level in range(1, HEADING_LEVELS + 1)},
    "quote": _scale_text("{palette.muted}", 0, **{"font-style": "italic"}),
    "list": _scale_text("{palette.foreground}", 0),
    "link": _scale_text("{palette.link}", 0, **{"text-decoration": "underline"}),
    "footnote": _scale_text("{palette.muted}", -1),
    "success": _fill("{palette.success}"),
    "warning": _fill("{palette.warning}"),
    "error": _fill("{palette.error}"),
}
