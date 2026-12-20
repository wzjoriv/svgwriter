"""
CSS-wide keywords made explicit on a render copy: ``inherit`` and ``currentColor`` become concrete values,
and CSS Color 4 colors (``oklch()``, ``color(display-p3 ...)``, alpha forms) become sRGB hex.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._constants import COLOR_OPACITIES, COLOR_PROPERTIES, CURRENT_COLOR, INHERIT, LEGACY_COLOR_RE, NONE

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["resolve_colors", "resolve_keywords"]


def _text(value: object) -> str:
    svg_value = getattr(value, "svg_value", None)
    return str(svg_value() if svg_value is not None else value).strip()


def resolve_keywords(root: Element) -> None:
    """Replace ``inherit`` by the parent's computed value and ``currentColor`` by the computed ``color``.

    Works in place on a tree whose styles are already presentation attributes (see
    :func:`~svgwriter.model.attributes.cascade.resolve_styles`), so renderers that know neither
    keyword for a property (``stop-color`` and ``stop-opacity`` above all) draw it right.
    An ``inherit`` with nothing to inherit is dropped, leaving the initial value. An inherited
    ``currentColor`` resolves against each element's own ``color``, as in browsers, so a descendant
    that sets ``color`` gets its own paint.

    Parameters
    ----------
    root : Element
        A render copy; it is changed in place.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._keywords import resolve_keywords
    >>> group = svg.Group(svg.Rect(0, 0, 1, 1, fill="currentColor", stroke="inherit"), color="red", stroke="blue")
    >>> resolve_keywords(group)
    >>> rect = group[0]
    >>> str(rect.get("fill")), str(rect.get("stroke"))
    ('red', 'blue')
    >>> group = svg.Group(svg.Path("M0 0 L1 1", color="blue"), stroke="currentColor", color="red")
    >>> resolve_keywords(group)
    >>> str(group[0].get("stroke"))
    'blue'
    """
    from ...model.attributes.cascade import computed

    elements = list(root.iter())
    current = [(element, name, computed(element, "color", "black", []))
               for element in elements if element is root or "color" in element.attributes or COLOR_PROPERTIES & element.attributes.keys()
               for name in COLOR_PROPERTIES
               if _text(computed(element, name, None, [])) == CURRENT_COLOR]
    for element, name, color in current:
        element.attributes[name] = color
    for element in elements:
        for name, value in list(element.attributes.items()):
            text = _text(value)
            if text == INHERIT:
                inherited = computed(element.parent, name, None, []) if element.parent is not None else None
                if inherited is None or _text(inherited) == INHERIT:
                    del element.attributes[name]
                else:
                    element.attributes[name] = inherited
            elif text == CURRENT_COLOR and name in COLOR_PROPERTIES:
                element.attributes[name] = computed(element, "color", "black", [])


def resolve_colors(root: Element) -> None:
    """Write every color property in a syntax SVG 1.1 renderers read, in place on a render copy.

    Colors beyond hex, comma ``rgb()`` and keywords (``oklch()``, ``lab()``, ``hsl()``,
    ``color(display-p3 ...)``, alpha forms) become sRGB hex, clipped to the sRGB gamut, and their
    alpha multiplies the matching opacity property. Ink and profile colors stay colors (made opaque the
    same way), so a PDF or EPS can write their own values; they are written as their sRGB view otherwise.

    Parameters
    ----------
    root : Element
        A render copy with resolved styles and keywords; it is changed in place.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._keywords import resolve_colors
    >>> rect = svg.Rect(0, 0, 1, 1, fill="oklch(0.7 0.3 145 / 0.5)", fill_opacity=0.5)
    >>> resolve_colors(rect)
    >>> rect.get("fill"), rect.get("fill-opacity")
    ('#00c800', 0.25)
    """
    from ...model.color.color import Color
    for element in root.iter():
        for name in COLOR_PROPERTIES & element.attributes.keys():
            value = element.attributes[name]
            if isinstance(value, Color) and value.space.device:
                color = value
                element.attributes[name] = color.opaque
                opacity = COLOR_OPACITIES.get(name)
                if color.a < 1.0 and opacity is not None:
                    element.attributes[opacity] = float(_text(element.attributes.get(opacity, 1.0))) * color.a
                continue
            text = _text(value)
            if text == NONE or LEGACY_COLOR_RE.match(text):
                continue
            try:
                color = Color.from_string(text)
            except ValueError:
                continue
            element.attributes[name] = color.opaque.hex
            opacity = COLOR_OPACITIES.get(name)
            if color.a < 1.0 and opacity is not None:
                element.attributes[opacity] = float(_text(element.attributes.get(opacity, 1.0))) * color.a
