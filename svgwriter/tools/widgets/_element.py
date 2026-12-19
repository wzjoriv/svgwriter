"""
``element.explore()``: controls inferred from an element's current attributes or a component's parameters.
"""

from __future__ import annotations

from collections.abc import Callable
from numbers import Real
from typing import TYPE_CHECKING, Any

from ...model.color import Color
from ...model.units import Length
from ._choices import ColorPicker, TextInput
from ._constants import DEBOUNCE_SECONDS, OPACITY_NAMES, PAINT_NAMES, TEXT_CONTROL
from ._control import Control
from ._infer import control
from ._interact import Backend, Interactive, default_backend
from ._numbers import Slider

if TYPE_CHECKING:
    from ...model.elements import Element

__all__ = ["element_controls", "explore_element"]


def _parameters(element: Element) -> tuple[str, ...]:
    names = getattr(type(element), "parameters", ())
    return tuple(name for name in names if name in element.__dict__)


def _color(value: Any) -> Color | None:
    if isinstance(value, Color):
        return value
    if not isinstance(value, str) or value in ("none", "currentColor") or value.startswith("url("):
        return None
    try:
        return Color(value)
    except (TypeError, ValueError):
        return None


def _number(value: Any) -> float | Length | None:
    if isinstance(value, Length):
        return value
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return value
    if isinstance(value, Real):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value) if "." in value else int(value)
        except ValueError:
            return None
    return None


def _attribute_control(name: str, value: Any) -> Control | None:
    if name in PAINT_NAMES:
        color = _color(value)
        return ColorPicker(color) if color is not None else None
    number = _number(value)
    if number is None:
        return None
    if name in OPACITY_NAMES and not isinstance(number, Length):
        return Slider(0.0, 1.0, value=float(number))
    try:
        return control(number)
    except (TypeError, ValueError):
        return None


def element_controls(element: Element) -> dict[str, Control]:
    """The controls *element* gives from what it holds now, by keyword name.

    A component gives one per parameter whose value has a shorthand; another element one per number
    (opacities from 0 to 1), one color picker per paint, and a text box for text it holds directly.

    Parameters
    ----------
    element : Element
        The element.

    Returns
    -------
    dict of str to Control
        Labeled by name, starting at the current values.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.widgets._element import element_controls
    >>> found = element_controls(svg.rect(0, 0, 40, 20, fill="red", opacity=0.5))
    >>> {name: type(c).__name__ for name, c in found.items()}
    {'fill': 'ColorPicker', 'opacity': 'Slider', 'x': 'Slider', 'y': 'Slider', 'width': 'Slider', 'height': 'Slider'}
    """
    found: dict[str, Control] = {}
    parameters = _parameters(element)
    if parameters:
        for name in parameters:
            value = element.__dict__[name]
            if value is None:
                continue
            try:
                found[name] = control(value)
            except (TypeError, ValueError):
                continue
    else:
        for key, value in element.attributes.items():
            made = _attribute_control(key, value)
            if made is not None:
                found[key.replace("-", "_")] = made
        if element.children and all(isinstance(child, str) for child in element.children):
            found[TEXT_CONTROL] = TextInput(element.text_content)
    return {name: item.titled(name) for name, item in found.items()}


def _settable(element: Element, name: str) -> bool:
    return name in _parameters(element) or isinstance(getattr(type(element), name, None), property)


def _current(element: Element, name: str) -> Any:
    if _settable(element, name):
        return getattr(element, name)
    if name == TEXT_CONTROL:
        return element.text_content
    return element.get(name.replace("_", "-"))


def _editor(element: Element, controls: dict[str, Control], views: list[Interactive]) -> Callable[..., Any]:
    """Apply the values that changed since the last call, then show every control the element's current value.

    Only changed values are applied, so one edit that moves others (a square's ``size`` sets its width and
    height) is not undone by their stale values; the panel then shows what the element holds.
    """
    parameters = set(_parameters(element))
    applied = {name: _current(element, name) for name in controls}

    def edit(**values: Any) -> Element:
        for name, value in values.items():
            if applied.get(name) == value:
                continue
            if _settable(element, name):
                setattr(element, name, value)
            elif name == TEXT_CONTROL and not parameters:
                element.text_content = value
            else:
                element.set(name.replace("_", "-"), value)
        moved = {}
        for name, item in controls.items():
            current = _current(element, name)
            if isinstance(current, float) and current.is_integer():
                current = int(current)
            try:
                now = item.check(current)
            except (TypeError, ValueError):
                now = values.get(name)
            applied[name] = now
            if name in values and now != values[name]:
                moved[name] = now
        if moved and views:
            views[0].adopt(moved)
        return element.clone()

    edit.__name__ = type(element).__name__
    return edit


def explore_element(element: Element, *, backend: Backend | None = None, delay: float = DEBOUNCE_SECONDS,
                    **controls: Any) -> Interactive:
    """Controls for *element*'s attributes (or a component's parameters), editing the element itself.

    Parameters
    ----------
    element : Element
        The element to edit.
    backend : Backend, optional
        What shows the panel. Defaults to None: ipywidgets in a notebook, else the live browser tab.
    delay : float, optional
        Seconds to wait after the last change before redrawing. Defaults to 0.08.
    **controls : object
        Further controls or shorthands, by keyword name; they win over inferred ones of the same name. A
        name the element's class has a property for (``size`` on a square) edits through that property.

    Returns
    -------
    Interactive
        ``.values``, ``.document`` and ``.code()`` for the current state.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.widgets._element import explore_element
    >>> box = svg.rect(0, 0, 40, 20, fill="red")
    >>> view = explore_element(box, width=(10, 200), backend=svg.widgets.Recorder())
    >>> view.update(width=120).code()
    "Rect(fill='#ff0000', x=0, y=0, width=120, height=20)"
    >>> box.get("width")
    120
    """
    chosen = element_controls(element)
    for name, spec in controls.items():
        made = control(spec).titled(name)
        value = _current(element, name)
        if getattr(made, "value", None) in (None, ()) and value is not None:
            made = made.starting_at(value)
        chosen[name] = made
    shown, delay = default_backend(backend, delay)
    views: list[Interactive] = []
    view = Interactive(_editor(element, chosen, views), chosen, shown, delay, cache=False)
    views.append(view)
    view.show()
    return view
