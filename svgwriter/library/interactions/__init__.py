"""
Ready-made interactions: ``el.interact.button()``, ``el.interact.highlight()``; add your own with
``@svg.registry.interaction``.

Interactions use hover styles and event-started SMIL only, so files stay plain SVG 1.1; still images, PDF and video
show the resting state.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._hover import add_hover_style as _add_hover_style
from ..._internal._presets import INTERACTIONS as _INTERACTIONS
from ..._internal._presets import browsing as _browsing
from ._constants import HOVER_OPACITY as _HOVER_OPACITY
from ._constants import HOVER_STROKE_WIDTH as _HOVER_STROKE_WIDTH
from ._constants import PRESS_OPACITY as _PRESS_OPACITY
from ._constants import PRESS_SECONDS as _PRESS_SECONDS

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements.core import Element
    from ...types import ColorLike, LengthLike

__all__ = ["button", "get", "highlight", "hover", "list"]


@_INTERACTIONS
def hover(element: Element, *, fill: ColorLike | None = None, stroke: ColorLike | None = None,
          stroke_width: LengthLike | None = None, opacity: float | None = None, fill_opacity: float | None = None,
          stroke_opacity: float | None = None, filter: str | Element | None = None, **properties: Any) -> None:
    """Style the element while the pointer is over it: ``el.interact.hover(fill="tomato", stroke_width=2)``.

    Written as a CSS ``:hover`` rule (``!important``, so theme roles and inline styles do not hide it); still
    images, PDF, video and office formats show the resting state. Calling it again adds to the hover style.
    Options left at ``None`` keep the resting value.

    Parameters
    ----------
    element : Element
        The element.
    fill, stroke : ColorLike, optional
        Paint under the pointer: a color, a theme palette name (``"foreground"``) or role name (``"outline"``), a
        ``url(#id)`` reference to paint already in the document, or a gradient or
        pattern element, which joins ``<defs>``.
    stroke_width : LengthLike, optional
        Stroke width under the pointer.
    opacity, fill_opacity, stroke_opacity : float, optional
        Opacities under the pointer, from 0 to 1.
    filter : str or Element, optional
        A CSS filter value, such as ``"url(#glow)"`` or ``"none"``, or a filter element (``svg.filters.glow()``),
        which joins ``<defs>`` like any other reference.
    **properties
        Any other presentation property by Python name (``stroke_dasharray``, ``visibility``, ``color``, ...).

    Raises
    ------
    ValueError
        If a name is not a presentation property (geometry cannot change on hover in SVG 1.1).

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=40, height=20)
    >>> _ = doc.rect(0, 0, 40, 20, id="b", fill="teal").interact.hover(fill="tomato")
    >>> "#b:hover { fill:tomato !important }" in doc.to_string()
    True
    """
    given = {"fill": fill, "stroke": stroke, "stroke_width": stroke_width, "opacity": opacity,
             "fill_opacity": fill_opacity, "stroke_opacity": stroke_opacity, "filter": filter}
    _add_hover_style(element, **{name: value for name, value in given.items() if value is not None}, **properties)


@_INTERACTIONS
def button(element: Element, *, hover_opacity: float = _HOVER_OPACITY, pressed_opacity: float = _PRESS_OPACITY,
           press_duration: float = _PRESS_SECONDS) -> None:
    """Dim under the pointer and flash when pressed, like a push button.

    Parameters
    ----------
    element : Element
        The button.
    hover_opacity : float, optional
        Opacity while the pointer is over it. Defaults to 0.85.
    pressed_opacity : float, optional
        Opacity at the bottom of the press flash. Defaults to 0.6.
    press_duration : float, optional
        Length of the press flash in seconds. Defaults to 0.15.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=30)
    >>> _ = doc.rect(5, 5, 50, 20, rx=6, fill="teal").interact.button()
    """
    _add_hover_style(element, opacity=hover_opacity)
    element.animate.on("press").tween("opacity", 1, pressed_opacity, duration=press_duration, freeze=False)


@_INTERACTIONS
def highlight(element: Element, *, stroke: ColorLike = "#f59e0b", stroke_width: float = _HOVER_STROKE_WIDTH) -> None:
    """Outline the element in *stroke* while the pointer is over it.

    Parameters
    ----------
    element : Element
        The element to highlight.
    stroke : Color or str, optional
        Outline color. Defaults to amber.
    stroke_width : float, optional
        Outline width in user units. Defaults to 3.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=40, height=40)
    >>> _ = doc.circle(20, 20, 12, id="dot").interact.highlight(stroke="crimson")
    >>> "#dot:hover { stroke:crimson !important;stroke-width:3 !important }" in doc.to_string()
    True
    """
    _add_hover_style(element, stroke=stroke, stroke_width=stroke_width)


get: Callable[[str], Callable[..., None]]
list, get = _browsing(_INTERACTIONS, __name__)[:2]  # pointer behavior has no still picture

from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
