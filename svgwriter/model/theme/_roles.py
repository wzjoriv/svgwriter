"""
The standard derived palette entries and role styles shared by every built-in theme.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ._constants import (
    BAND_ALPHA,
    BORDER_MIX,
    CARD_BORDER_MIX,
    CARD_RADIUS,
    CHART_EDGE_WIDTH,
    CHART_LINE_WIDTH,
    CHART_SERIES,
    CODE_HIGHLIGHT_ALPHA,
    CODE_TOKENS,
    ELEVATION_ROLES,
    FRAME_CAMERA,
    FRAME_CHROME_MIX,
    FRAME_FIELD_MIX,
    FRAME_SELECTION_ALPHA,
    FRAME_SIDEBAR_MIX,
    HEADING_LEVELS,
    HEADING_TOP_STEPS,
    LINE_WIDTH,
    MUTED_MIX,
    RULE_DASH,
    SCOPE_ROLE,
    SERIES_TINT,
    SHADOW_ALPHA,
    THIN_LINE_WIDTH,
    UI_ON_CONTRAST,
    UI_TONE_INK,
    UI_TONE_SOFT,
    UI_TONES,
    UI_TRACK_MIX,
    UI_ZEBRA_ALPHA,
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
    "series_1": "{palette.primary}",
    "series_2": "{palette.secondary}",
    "series_3": "{palette.accent}",
    "series_4": "{palette.error}",
    "series_5": "{palette.success}",
    "series_6": "{palette.warning}",
    "series_7": f"=mix({{palette.primary}}, {{palette.background}}, {SERIES_TINT})",
    "series_8": f"=mix({{palette.secondary}}, {{palette.background}}, {SERIES_TINT})",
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


def _elevated(role: str) -> dict[str, object]:
    ground = "{palette.background}" if role == "overlay" else "{palette.surface}"
    return {"fill": ground, "stroke": f"=mix({{palette.border}}, {ground}, {CARD_BORDER_MIX})", "stroke-width": THIN_LINE_WIDTH, "rx": CARD_RADIUS,
            "effect": {"name": "elevation", "level": ELEVATION_ROLES[role]}}


def _stroke(color: str, width: float = LINE_WIDTH) -> dict[str, object]:
    return {"fill": "none", "stroke": color, "stroke-width": width}


def _frame_roles() -> dict[str, dict[str, object]]:
    """The device frame roles (``frame.bezel``, ...); a dark frame takes them from the dark theme it is scoped to."""
    def ink(color: str, weight: str) -> dict[str, object]:
        return {"fill": color, "color": color, "stroke": "none", "font-family": "{fonts.family}",
                "font-weight": "{fonts.weights." + weight + "}"}

    light: dict[str, dict[str, object]] = {
        "bezel": {"fill": "{palette.surface}", "stroke": "{palette.border}", "stroke-width": THIN_LINE_WIDTH},
        "edge": _stroke("{palette.border}", THIN_LINE_WIDTH),
        "screen": _fill("{palette.background}"),
        "chrome": _fill(f"=mix({{palette.foreground}}, {{palette.background}}, {FRAME_CHROME_MIX})"),
        "toolbar": _fill("{palette.background}"),
        "field": _fill(f"=mix({{palette.foreground}}, {{palette.background}}, {FRAME_FIELD_MIX})"),
        "status": ink("{palette.foreground}", "bold"),
        "text": ink("{palette.foreground}", "regular"),
        "icon": ink("{palette.muted}", "regular"),
        "control": _fill("{palette.border}"),
    }
    return {**{f"frame.{name}": style for name, style in light.items()}, "frame.camera": _fill(FRAME_CAMERA)}


def _window_roles() -> dict[str, dict[str, object]]:
    """The extra roles of the window frames (``frame.sidebar``, ...)."""
    colors = {"sidebar": f"=mix({{palette.foreground}}, {{palette.background}}, {FRAME_SIDEBAR_MIX})",
             "selection": f"=alpha({{palette.primary}}, {FRAME_SELECTION_ALPHA})", "accent": "{palette.primary}"}
    return {f"frame.{name}": _fill(color) for name, color in colors.items()}


def _code_roles() -> dict[str, dict[str, object]]:
    """The roles of code (``code.keyword``, ``code.gutter``, ...).

    Token roles set only the color and the style, so a token takes its line's font and size.
    """
    def token(color: str, style: str) -> dict[str, object]:
        look: dict[str, object] = {"fill": color, "stroke": "none"}
        if style == "italic":
            look["font-style"] = "italic"
        elif style != "regular":
            look["font-weight"] = "{fonts.weights." + style + "}"
        return look

    roles: dict[str, dict[str, object]] = {
        "code.gutter": _fill("{palette.muted}"),
        "code.highlight": _fill(f"=alpha({{palette.primary}}, {CODE_HIGHLIGHT_ALPHA})"),
        "code.background": {"fill": "{palette.surface}", "stroke": "{palette.border}", "stroke-width": THIN_LINE_WIDTH},
    }
    for name, (base, mix, style) in CODE_TOKENS.items():
        color = f"{{palette.{base}}}" if not mix else f"=mix({{palette.{base}}}, {{palette.foreground}}, {mix})"
        roles[f"code.{name}"] = token(color, style)
    return roles


def _ui_roles() -> dict[str, dict[str, object]]:
    """The roles of the interface components (``ui.text``, ``ui.success.soft``, ...).

    Text roles set the color and the family, so each component sets its own size and weight. Every tone has a
    full fill, the text on it, a soft fill, text in the tone and an outline.
    """
    def ink(color: str) -> dict[str, object]:
        return {"fill": color, "color": color, "stroke": "none", "font-family": "{fonts.family}"}

    track = f"=mix({{palette.foreground}}, {{palette.background}}, {UI_TRACK_MIX})"
    roles: dict[str, dict[str, object]] = {
        "ui.text": ink("{palette.foreground}"),
        "ui.muted": ink("{palette.muted}"),
        "ui.track": {**_fill(track), "color": track},
        "ui.control": _fill("{palette.border}"),
        "ui.knob": _fill("{palette.background}"),
        "ui.field": {"fill": "{palette.background}", "stroke": "{palette.border}", "stroke-width": THIN_LINE_WIDTH},
        "ui.line": _stroke("{palette.border}", THIN_LINE_WIDTH),
        "ui.stripe": _fill(f"=alpha({{palette.foreground}}, {UI_ZEBRA_ALPHA})"),
        "ui.key": {"fill": "{palette.surface}", "stroke": "{palette.border}", "stroke-width": THIN_LINE_WIDTH},
        "ui.key.edge": _fill("{palette.border}"),
        "ui.star": _fill("{palette.accent}"),
        "ui.star.empty": _fill(track),
    }
    for tone, base in UI_TONES.items():
        color = f"{{palette.{base}}}"
        mix = UI_TONE_INK[tone]
        own = ("{palette.on_primary}" if tone == "primary"
               else f"readable({color}, {{palette.background}}, {{palette.foreground}})")
        on = f"=if(contrast({own}, {color}) >= {UI_ON_CONTRAST}, {own}, readable({color}, #ffffff, #000000))"
        roles[f"ui.{tone}"] = {**_fill(color), "color": color}
        roles[f"ui.{tone}.on"] = ink(on)
        roles[f"ui.{tone}.soft"] = _fill(f"=mix({color}, {{palette.background}}, {UI_TONE_SOFT})")
        roles[f"ui.{tone}.ink"] = ink("{palette.foreground}" if mix >= 1
                                      else f"=mix({color}, {{palette.foreground}}, {mix})")
        roles[f"ui.{tone}.edge"] = _stroke(color, THIN_LINE_WIDTH)
    return roles


STANDARD_ROLES: dict[str, dict[str, object] | Callable[[Theme], object]] = {
    **{role: _elevated(role) for role in ELEVATION_ROLES},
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
    SCOPE_ROLE: {"fill": "{palette.foreground}", "color": "{palette.foreground}"},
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
    "chart.axis": _stroke("{palette.muted}", THIN_LINE_WIDTH),
    "chart.grid": _stroke("{palette.border}", THIN_LINE_WIDTH),
    "chart.tick": _text("{palette.muted}", "caption"),
    "chart.label": _text("{palette.muted}", "caption"),
    "chart.value": _text("{palette.foreground}", "caption"),
    "chart.inside": _text("{palette.on_primary}", "caption", "bold"),
    "chart.legend": _text("{palette.foreground}", "caption"),
    "chart.title": _text("{palette.foreground}", "subtitle", "bold"),
    "chart.subtitle": _text("{palette.muted}", "caption"),
    **{f"chart.series.{index}": _fill(f"{{palette.series_{index}}}") for index in range(1, CHART_SERIES + 1)},
    **{f"chart.line.{index}": {**_stroke(f"{{palette.series_{index}}}", CHART_LINE_WIDTH),
                               "stroke-linejoin": "round", "stroke-linecap": "round"}
       for index in range(1, CHART_SERIES + 1)},
    "chart.highlight": _fill("{palette.accent}"),
    "chart.dim": _fill("{palette.border}"),
    "chart.line.highlight": {**_stroke("{palette.accent}", CHART_LINE_WIDTH),
                             "stroke-linejoin": "round", "stroke-linecap": "round"},
    "chart.line.dim": {**_stroke("{palette.border}", CHART_LINE_WIDTH),
                       "stroke-linejoin": "round", "stroke-linecap": "round"},
    "chart.rule": {**_stroke("{palette.muted}", THIN_LINE_WIDTH), "stroke-dasharray": RULE_DASH},
    "chart.band": _fill(f"=alpha({{palette.muted}}, {BAND_ALPHA})"),
    "chart.note": _text("{palette.foreground}", "caption"),
    "chart.arrow": {**_stroke("{palette.muted}", THIN_LINE_WIDTH), "stroke-linecap": "round"},
    "chart.edge": {"stroke": "{palette.background}", "stroke-width": CHART_EDGE_WIDTH},
    **_frame_roles(),
    **_window_roles(),
    **_code_roles(),
    **_ui_roles(),
}
