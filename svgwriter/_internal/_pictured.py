"""
Pictures for svgwriter's own value objects (colors, path data, boxes, matrices, pixels) and their notebook display.
"""

from __future__ import annotations

import hashlib
import re
import warnings
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any, Final

from ._constants import (
    GHOST,
    GRID,
    GRID_STEP,
    ID_ATTRIBUTE_RE,
    INLINE_STYLE,
    OUTLINE,
    ROLE_CLASS_RE,
    SCRUB_SCRIPT,
    SCRUB_TRACK,
    STROKE,
    SWATCH,
    TIMING_ATTRIBUTE_RE,
)

__all__ = ["REDIRECT", "VIEWERS", "Pictured", "inline_html", "notebook_markup", "scrub_script", "shows_on_github"]

VIEWERS: Final[dict[str, Callable[..., Any]]] = {}
"""How drawings are shown, filled in by ``svgwriter.tools.show``: ``"show"`` is :func:`svgwriter.show`."""
REDIRECT: Final[ContextVar[Callable[..., Any] | None]] = ContextVar("REDIRECT", default=None)
"""While set, the viewer of every ``show`` given none; ``svgwriter run`` keeps the pictures with it."""


class Pictured:
    """Mixin: ``__svgwriter__`` builds an element picture; ``_repr_svg_``/``_repr_png_`` show it in notebooks."""

    __slots__ = ()

    def __svgwriter__(self) -> Any:
        raise NotImplementedError

    def _repr_svg_(self) -> str | None:
        return self.__svgwriter__()._repr_svg_()  # type: ignore[no-any-return]

    def _repr_png_(self) -> bytes | None:
        return self.__svgwriter__()._repr_png_()  # type: ignore[no-any-return]

    def show(self, *, seconds: float | None = None, window: bool = False, viewer: Any = None) -> None:
        """Show the picture now: inline in a notebook, else in the script's live browser tab.

        Parameters
        ----------
        seconds : float, optional
            Show this moment of the animation as a still. Defaults to None.
        window : bool, optional
            Open a desktop window with the picture as PNG instead (needs Tk). Defaults to False.
        viewer : callable, optional
            Takes the document to show instead. Defaults to None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> shown = []
        >>> svg.Color("gold").show(viewer=shown.append)
        >>> len(shown)
        1
        """
        VIEWERS["show"](self, seconds=seconds, window=window, viewer=viewer)


def color_swatch(color: Any) -> Any:
    """A square of the color over a checkerboard, so transparency shows."""
    from ..model.elements.structure import Group

    half = SWATCH / 2
    group = Group()
    group.rect(0, 0, SWATCH, SWATCH, fill="white", stroke=GHOST, stroke_width=STROKE)
    group.rect(0, 0, half, half, fill=GHOST)
    group.rect(half, half, half, half, fill=GHOST)
    group.rect(0, 0, SWATCH, SWATCH, fill=color)
    return group


def path_picture(data: Any) -> Any:
    """The outline drawn with a thin stroke and no fill."""
    from ..model.elements.shapes import Path

    return Path(data, fill="none", stroke=OUTLINE, stroke_width=STROKE)


def box_picture(box: Any) -> Any:
    """The box as a dashed rectangle with its corner marked."""
    from ..model.elements.structure import Group

    group = Group()
    group.rect(box.x, box.y, box.width, box.height, fill="none", stroke=OUTLINE, stroke_width=STROKE,
               stroke_dasharray="3 2")
    group.circle(box.x, box.y, STROKE * 2, fill=OUTLINE)
    return group


def matrix_picture(matrix: Any) -> Any:
    """A unit grid before (light) and after (dark) the transform, with the transformed x axis marked."""
    from ..model.elements.structure import Group

    size = GRID * GRID_STEP
    group = Group()
    for layer, color, transform in (("before", GHOST, None), ("after", OUTLINE, matrix)):
        grid = group.group(stroke=color, stroke_width=STROKE / 2, fill="none", id=None)
        for step in range(GRID + 1):
            grid.line(step * GRID_STEP, 0, step * GRID_STEP, size)
            grid.line(0, step * GRID_STEP, size, step * GRID_STEP)
        if transform is not None:
            if hasattr(transform, "homography"):
                grid.matrix3d = transform
            else:
                grid.matrix = transform
            grid.line(0, 0, size, 0, stroke="crimson", stroke_width=STROKE)
        del layer
    return group


def pixels_picture(pixels: Any) -> Any:
    """The pixels as an ``<image>`` at their size."""
    from ..model.elements.structure import Image

    return Image(pixels.rgba())


GITHUB_UNSAFE_RE = re.compile(r"""<filter[\s>]|href=["']data:""")


def shows_on_github(markup: str) -> bool:
    """Whether GitHub's notebook preview draws *markup* as Jupyter does.

    Its sanitizer empties every ``<filter>`` (the element then shows unfiltered) and drops ``data:`` URIs
    from ``<image href>`` (embedded pictures vanish). No attribute rewrite brings those back, so the repo's
    notebook build stores the PNG rendering of such outputs instead (live Jupyter keeps the SVG).

    Examples
    --------
    >>> shows_on_github('<svg><circle r="1"/></svg>')
    True
    >>> shows_on_github('<svg><image href="data:image/png;base64,AA"/></svg>')
    False
    """
    return GITHUB_UNSAFE_RE.search(markup) is None


def inline_html(markup: str) -> str:
    """*markup* inside the inline block a notebook shows a drawing in, so its text stays selectable.

    A drawing with a scrub (``el.interact.scrub``) gets the page script that lets the knob be dragged.
    """
    return f'<div style="{INLINE_STYLE}">{markup}</div>{scrub_script(markup)}'


def scrub_script(markup: str) -> str:
    """The page script that drives the scrubs of the SVG *markup*, or "" when it has none.

    Examples
    --------
    >>> scrub_script('<svg><circle data-scrub-track="#t"/></svg>').startswith("<script>"), scrub_script("<svg/>")
    (True, '')
    """
    return SCRUB_SCRIPT if SCRUB_TRACK in markup else ""


def notebook_markup(markup: str) -> str:
    """*markup* ready for a notebook output: it degrades well in sanitizing viewers, ids and role classes made unique.

    Some notebook viewers sanitize SVG outputs. GitHub's preview drops ``<style>`` sheets, every filter
    primitive (a ``<filter>`` arrives empty), and the ``from``, ``to``, ``by`` and ``type`` animation attributes.
    So that the picture still reads there:

    - every value set by a sheet is also written as a presentation attribute (theme roles keep their colors
      and fonts); the CSS stays, and outranks the attributes, so viewers that apply it (Jupyter, VS Code) show
      the same picture with ``:hover`` rules;
    - ``filter`` references move into the sheet, because an emptied filter would hide its element; stripped,
      the element shows unfiltered;
    - ``fill`` and ``stroke`` references to gradients and patterns get a representative fallback color
      (``url(#g) #fb5607``), used wherever the reference cannot be resolved;
    - ``<animate>`` written with ``from`` and ``to`` is written with the equivalent ``values``.

    Notebook pages put every SVG output in one HTML page, so a second drawing's ``url(#filter1)`` would use
    the first drawing's filter, and theme rules (``.role-title``) of one drawing restyle the others. Ids and role
    classes get a prefix from a hash of the drawing, and every reference
    (``#id``, ``url(#id)``, ``id.begin`` timing) follows. Viewers that mishandle non-ASCII in SVG outputs
    (GitHub shows escaped bytes) still read character references.
    """
    prefix = "s" + hashlib.blake2s(markup.encode("utf-8"), digest_size=3).hexdigest() + "_"
    if any(token in markup for token in ("<style", " style=", "url(", " from=")):
        markup = _sanitizer_safe(markup, prefix)
    markup = ROLE_CLASS_RE.sub(lambda match: match[1] + prefix + match[2], markup)
    ids = set(ID_ATTRIBUTE_RE.findall(markup))
    if ids:
        names = "|".join(re.escape(name) for name in sorted(ids, key=len, reverse=True))
        references = re.compile(rf"""((?<![\w-])id="|#)({names})(?=["'\s){{,:.>+~]|$)""")
        timing = re.compile(rf"(?<![\w.-])({names})(?=\.)")
        markup = references.sub(rf"\g<1>{prefix}\g<2>", markup)
        markup = TIMING_ATTRIBUTE_RE.sub(
            lambda match: match[1] + '="' + timing.sub(prefix + r"\g<1>", match[2]) + '"', markup)
    return markup.encode("ascii", "xmlcharrefreplace").decode("ascii")


def _sanitizer_safe(markup: str, prefix: str) -> str:
    """*markup* rewritten to degrade well in viewers that strip sheets, filter primitives and ``from``/``to``."""
    from ..formats.io.parser import parse
    from ..model.attributes.cascade import resolve_styles, rules_of
    from ..model.elements.structure import StyleTag
    from ._errors import ComponentWarning

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ComponentWarning)
            root = parse(markup)
    except ValueError:
        return markup
    if "<style" in markup or " style=" in markup:
        resolve_styles(root, keep_css=True)
    rules = rules_of(root)
    sheet = []
    for element in root.iter():
        attributes = element.attributes
        value = str(attributes.get("filter", ""))
        if "url(" in value:
            del attributes["filter"]
            if "style" in attributes:
                style = re.sub(r"(?:^|;)\s*filter\s*:[^;]*", "", str(attributes["style"])).strip("; ")
                if style:
                    attributes["style"] = style
                else:
                    del attributes["style"]
            name = f"{prefix}filtered-{len(sheet) + 1}"
            attributes["class"] = f"{attributes['class']} {name}" if attributes.get("class") else name
            sheet.append(f".{name}{{filter:{value}}}")
        for paint in ("fill", "stroke"):
            text = str(attributes.get(paint, "")).strip()
            if text.startswith("url(") and text.endswith(")"):
                fallback = _paint_fallback(element, text, rules)
                if fallback:
                    attributes[paint] = f"{text} {fallback}"
        if element.tag == "animate" and "from" in attributes and "to" in attributes and "values" not in attributes:
            attributes["values"] = f"{attributes.pop('from')};{attributes.pop('to')}"
    if sheet:
        root.insert(0, StyleTag("".join(sheet)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ComponentWarning)  # the styles were moved here, not edited by the user
        return root.to_string(xml_declaration=False)


def _paint_fallback(element: Any, reference: str, rules: list) -> str | None:
    """A solid color standing in for the gradient or pattern *reference* names, or None."""
    from collections import Counter

    from ..model.color.color import as_color
    from ._flat._paints import _mean_color, _stops
    from ._tree import resolve

    server = resolve(element, reference)
    seen = set()
    while server is not None and id(server) not in seen:
        seen.add(id(server))
        if server.tag in ("linearGradient", "radialGradient"):
            stops = _stops(server, rules)
            if stops:
                return _mean_color(stops).svg_value()
        elif server.tag == "pattern":
            counts: Counter[str] = Counter()
            for leaf in server.iter():
                fill = str(leaf.attributes.get("fill", "")).strip()
                if fill and fill not in ("none", "currentColor", "inherit") and not fill.startswith("url("):
                    try:
                        counts[as_color(fill).svg_value()] += 1
                    except (TypeError, ValueError):
                        continue
            if counts:
                return counts.most_common(1)[0][0]
        else:
            return None
        server = resolve(server, server.attributes.get("href", server.attributes.get("xlink:href")))
    return None
