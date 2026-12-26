"""
Attribute access for ``Element``: ids, references and ``set``/``get``/``has``/``discard``.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast, overload

from ...._internal._constants import INKSCAPE_LABEL
from ...._internal._generation import _CURRENT, _SHAPES
from ...._internal._ids import next_id
from ...._internal._messages import UnknownValueError, one_of, suggest
from ...._internal._numbers import is_real
from ...._internal._page import page_length, page_unit
from ...._internal._registry import chainable
from ...._internal._typing import ElementId, Self
from ...attributes.choices import choices, normalize_choice
from ...attributes.dimensions import check_dimension
from ...attributes.names import (
    CSS_PROPERTIES,
    LENGTH_ATTRIBUTES,
    PRESENTATION_ATTRIBUTES,
    UNSUPPORTED_ATTRIBUTES,
    svg_name,
)
from ...attributes.reference import IRI, FuncIRI
from ...attributes.style import Style
from ...color import standard_name
from ...color.color import Color, as_color
from ...units.lengths import Length, Unit
from ._categories import Category
from ._constants import (
    COLOR_ATTRIBUTES,
    COLOR_OPACITY,
    HREF_ATTRIBUTES,
    NON_NEGATIVE_ATTRIBUTES,
    SWITCH_ATTRIBUTES,
    XML_NAME_RE,
)

_set_item = dict.__setitem__

if TYPE_CHECKING:
    from ._element import AttrValue, Element, T

__all__ = ["AttributeAccess"]


_NO_VALUE: Any = object()
"""``set(name)`` without a value, told apart from ``set(name, None)``."""

_MARKER_KEYS = frozenset({"marker", "marker-start", "marker-mid", "marker-end"})
_PRESET_KEYS = _MARKER_KEYS | {"filter"}


FOLLOWS_STROKE = "_follows_stroke"
"""Set on a marker built from a preset name: written in the stroke color of each shape using it."""
STROKE_VARIANTS = "_stroke_markers"
"""On a document root: the colored copies of stroke-following markers, by (marker, color)."""


def follow_strokes(root: Element) -> None:
    """Point every shape using a marker given by preset name (``marker_end="arrow"``) at one in its stroke color.

    Runs when the document is written or drawn, so a stroke changed after the marker was set (by hand or by
    an effect) is followed. Shapes of the same color share one marker; a stroke that is no plain color
    keeps the marker's theme color. A marker no shape uses any more leaves ``<defs>``, and the first
    color of a marker takes over its place and id.
    """
    owner, variants = root.__dict__.get(STROKE_VARIANTS, (None, {}))
    if owner is not root:  # a copy of another document starts its own
        variants = {}
        root.__dict__[STROKE_VARIANTS] = (root, variants)
    uses: list[tuple[Element, str, Any, Element, Color | None]] = []
    for element in root.iter():
        if isinstance(element, str):
            continue
        for key in _MARKER_KEYS:
            value = element.attributes.get(key)
            marker = getattr(value, "element", None)
            if marker is not None and getattr(marker, FOLLOWS_STROKE, False):
                uses.append((element, key, value, marker.__dict__.get("_stroke_base", marker),
                             _stroke_color(element)))
    if not uses:
        return
    defs = root.defs  # type: ignore[attr-defined]
    plain = {id(base) for *_, base, color in uses if color is None}
    used: set[int] = set()
    for element, key, value, base, color in uses:
        wanted = variants.get((id(base), "" if color is None else color.hex))
        if wanted is None:
            wanted = base if color is None else _colored(base, color)
            if color is None and base.root is not root and base.parent is not None:
                wanted = base.clone()  # the marker of the document this one was copied from
            object.__setattr__(wanted, FOLLOWS_STROKE, True)
            wanted.__dict__["_stroke_base"] = base
            variants[(id(base), "" if color is None else color.hex)] = wanted
        if wanted.root is not root:
            if id(base) not in plain and base.parent is defs and id(base) not in used:
                at = defs.children.index(base)
                ident = base.attributes.get("id")
                defs.remove(base)
                defs.insert(at, wanted)
                if ident is not None:
                    wanted.attributes["id"] = ident
            else:
                defs.add(wanted)
        if wanted is not value.element:
            element.attributes[key] = dataclasses.replace(value, element=wanted)
        used.add(id(wanted))
    for marker in list(defs.children):
        if getattr(marker, FOLLOWS_STROKE, False) and id(marker) not in used:
            defs.remove(marker)


def _definition_preset(key: str, text: str) -> Any:
    """The marker or filter a preset name stands for (``marker_end="arrow"``, ``filter="glow"``); other values
    (``url(#id)``, ``none``, CSS filter functions such as ``blur(2px)``) as given.

    Raises
    ------
    UnknownNameError
        If *text* is a bare name but no registered marker or filter; the message suggests names.
    UnknownValueError
        If a filter value calls a function that is not a CSS filter function.
    """
    word = text.strip()
    if key == "filter" and "(" in word:
        _check_filter_functions(word)
    if not word or "(" in word or word.lower() in {"none", "inherit", "initial", "unset"}:
        return text
    from ...._internal._presets import FILTERS, MARKERS

    registry = FILTERS if key == "filter" else MARKERS
    found = registry.find(word)
    if found is None:
        raise registry._missing(word)
    preset = found()
    if registry is MARKERS:
        object.__setattr__(preset, FOLLOWS_STROKE, True)
    return preset


def _check_filter_functions(text: str) -> None:
    """Raise ``UnknownValueError`` when *text*, a CSS filter value, calls a function CSS filters do not have."""
    from ...theme._constants import CSS_FILTER_FUNCTIONS

    known = sorted(CSS_FILTER_FUNCTIONS)
    depth, start = 0, 0
    for index, character in enumerate(text):
        if character == "(":
            words = text[start:index].split()
            name = words[-1].lower() if words else ""
            if depth == 0 and name not in {*known, "url", "var"}:
                raise UnknownValueError(f"filter={text!r}: {name!r} is not a CSS filter function", name, known,
                                        f"; use {one_of(known)} or url(#id)")
            depth += 1
        elif character == ")":
            depth, start = depth - 1, index + 1


def _stroke_color(element: Element) -> Color | None:
    """*element*'s own plain stroke color, or None (no stroke, ``none``, a gradient, a theme role)."""
    stroke = element.style.get("stroke", element.attributes.get("stroke"))
    if stroke is None:
        return None
    try:
        return stroke if isinstance(stroke, Color) else as_color(standard_name(str(stroke)))
    except (TypeError, ValueError):
        return None


def _colored(marker: Element, color: Color) -> Element:
    """A copy of *marker* whose theme-inked shapes are painted *color*, as ``vs.markers.arrow(color=...)``; one made
    from an element takes *color* as its ``color``, so what it paints in ``currentColor`` follows the line."""
    from ...._internal._constants import ARROW_HEAD_ROLE as ROLE
    from ...theme.theme import Theme
    from ._element_markers import FOLLOWS_COLOR

    copy = marker.clone()
    copy.attributes.pop("id", None)
    if getattr(marker, FOLLOWS_COLOR, False):
        object.__setattr__(copy, FOLLOWS_COLOR, True)
        copy.set("color", color)
        return copy
    themed = Theme.class_name(ROLE)
    for shape in copy.iter():
        if not isinstance(shape, str) and themed in shape.classes:
            others = [name for name in shape.classes if name != themed]
            if others:
                shape.attributes["class"] = " ".join(others)
            else:
                shape.attributes.pop("class")
            shape.fill = color
    return copy


def _negative(value: object) -> bool:
    """Whether *value* is a number or length below zero."""
    number = value if is_real(value) else getattr(value, "value", None)
    return is_real(number) and number < 0  # type: ignore[operator]


def _check_paint(key: str, text: str) -> None:
    """Raise a helpful ``ValueError`` when *text* is not a color or paint SVG understands."""
    from ...color import NAMED_COLORS
    from ...color.paint import parse_paint

    try:
        parse_paint(text)
    except ValueError:
        hint = (suggest(text.strip().lower(), NAMED_COLORS, n=1)
                or "; use a name, #rrggbb, rgb(...), a 0-1 tuple or url(#id)")
        raise ValueError(f"{key}={text!r} is not a color{hint}") from None


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class AttributeAccess(_Host):
    """Ids, references and attribute reads and writes; mixed into :class:`~vecscript.model.elements.Element`."""

    __slots__ = ()

    @property
    def id(self) -> str | None:
        """The element id, or None.

        Assigning validates the name as an XML name; assigning None removes it.

        Raises
        ------
        ValueError
            On assignment, if the value is not a valid id.

        Examples
        --------
        >>> import vecscript as vs
        >>> el = vs.rect(0, 0, 1, 1, id="a")
        >>> el.id
        'a'
        """
        value = self.attributes.get("id")
        return None if value is None else str(value)

    @id.setter
    def id(self, value: str | None) -> None:
        self._auto_id = False
        if value is None:
            self.attributes.pop("id", None)
            return
        if not XML_NAME_RE.match(value):
            raise ValueError(f"invalid id: {value!r}")
        self.attributes = {"id": value, **{k: v for k, v in self.attributes.items() if k != "id"}}

    @property
    def label(self) -> str | None:
        """A readable name for the element, stored as ``inkscape:label``, or None.

        Inkscape shows it in its Layers and Objects panels, and
        ``doc["name"]`` finds an element by label when no id matches.
        Assigning None removes it.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.rect(0, 0, 1, 1)
        >>> r.label = "Logo"
        >>> r.label, r.attributes["inkscape:label"]
        ('Logo', 'Logo')
        """
        value = self.attributes.get(INKSCAPE_LABEL)
        return None if value is None else str(value)

    @label.setter
    def label(self, value: str | None) -> None:
        if value is None:
            self.attributes.pop(INKSCAPE_LABEL, None)
        else:
            self.attributes[INKSCAPE_LABEL] = value

    def ensure_id(self) -> ElementId:
        """Return the id, assigning a generated one if needed.

        Returns
        -------
        str
            The existing or newly generated id.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.rect(0, 0, 1, 1, id="a").ensure_id()
        'a'
        """
        if self.id is None:
            root = self.root
            if root.tag == "svg":
                self.id = root._auto_id_for(self.tag or "el")
                self._id_owner = root
            else:
                self.id = next_id(self.tag or "el")
                self._id_owner = None
            self._auto_id = True
        return ElementId(self.id or "")

    def _auto_id_for(self, prefix: str, owner: Element | None = None) -> str:
        """The next free ``prefixN`` id numbered within this (root) element's document (*owner* may keep its own)."""
        counts: dict[str, int] = self.__dict__.setdefault("_id_counts", {})
        while True:
            counts[prefix] = counts.get(prefix, 0) + 1
            candidate = f"{prefix}{counts[prefix]}"
            holder = self.get_element_by_id(candidate)
            if holder is None or holder is owner:
                return candidate

    @property
    def url(self) -> FuncIRI:
        """``url(#id)`` pointing at this element, assigning an id if needed.

        Use it where SVG expects a functional IRI (``fill``, ``clip-path``, ``filter``); passing the
        element itself does the same.

        See Also
        --------
        iri : The plain ``#id`` form.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.rect(0, 0, 1, 1, id="a").url.svg_value()
        'url(#a)'
        """
        return FuncIRI("#" + self.ensure_id(), cast("Element", self))

    @property
    def iri(self) -> IRI:
        """``#id`` pointing at this element, assigning an id if needed.

        Use it where SVG expects a plain IRI (``xlink:href`` of ``<use>``, ``<mpath>``, ...); passing
        the element itself does the same. An element's own ``xlink:href`` is ``el.href``.

        See Also
        --------
        url : The ``url(#id)`` form.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.rect(0, 0, 1, 1, id="a").iri.svg_value()
        '#a'
        """
        return IRI("#" + self.ensure_id(), cast("Element", self))

    @overload
    def set(self, name: str, value: AttrValue, /, **attributes: AttrValue) -> Self: ...
    @overload
    def set(self, /, **attributes: AttrValue) -> Self: ...
    @chainable
    def set(self, name: str | None = None, value: Any = _NO_VALUE, /, **attributes: AttrValue) -> Self:
        """Set attributes exactly as given: ``el.set("fill", "red")`` or ``el.set(fill="red", stroke=None)``; ``None`` removes.

        :meth:`update` is the forgiving form: it skips ``None`` values, so optional arguments can be passed
        straight through, while ``set`` removes what is ``None``.

        Attributes in other namespaces use Clark notation: ``"{uri}name"``.
        Colors with alpha are split into the color and its ``*-opacity``
        attribute, and elements are replaced by references to them. A
        presentation property the inline ``style`` already declares (as
        Inkscape writes them) is changed there, where it takes effect.

        Parameters
        ----------
        name : str, optional
            One attribute name, Python or SVG spelling (dashed, or Clark notation for other namespaces).
        value : object, optional
            Its new value; None removes the attribute. Required with `name`.
        **attributes
            More attributes in Python spelling; None removes each.

        Raises
        ------
        TypeError
            If a length, angle or `~vecscript.types.Quantity` has the wrong
            dimension for the attribute (``width`` given an area), or `name` is given without a value.
        ValueError
            If the attribute is unsupported, a color string is not a valid
            color or paint, or a color with alpha is given to an attribute
            without an opacity counterpart.

        See Also
        --------
        update : Set several attributes at once.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.rect(0, 0, 1, 1)
        >>> _ = r.set("stroke_width", 3)
        >>> r.attributes["stroke-width"]
        3
        >>> r.set(fill="red", stroke_width=None).get("fill"), r.has("stroke-width")
        ('red', False)
        >>> styled = vs.rect(0, 0, 1, 1, style="fill:#ff0000")
        >>> styled.fill = "blue"
        >>> styled.attributes["style"], styled.has("fill")
        (Style({'fill': 'blue'}), False)
        """
        if name is not None:
            if value is _NO_VALUE:
                raise TypeError(f"set({name!r}) needs a value: set({name!r}, value), or set({name}=value); "
                                "None removes the attribute")
            self._set(name, value)
        for key, given in attributes.items():
            self._set(key, given)
        return self

    def _set(self, name: str, value: AttrValue) -> None:
        key = name if name.startswith("{") else svg_name(name)
        if key in UNSUPPORTED_ATTRIBUTES:
            raise ValueError(
                f"{key!r} is a scripting/browser attribute; vecscript writes static graphics and does not support it"
            )
        if value is None:
            self.attributes.pop(key, None)
            self._store(key, None)
            return
        if key == "font" and _is_typeface(value):
            key = "font-family"
        if key == "font-family" and isinstance(value, (list, tuple)):
            from ...._internal._typography._font_names import family_css

            value = family_css(value)
        if key == "font-variation-settings":
            from ...._internal._typography._variations import variation_css

            value = variation_css(value)
        elif key == "font-variant-ligatures":
            from ...._internal._typography._shaping import ligature_css

            value = ligature_css(value)
        if isinstance(value, bool) and key in SWITCH_ATTRIBUTES:
            value = SWITCH_ATTRIBUTES[key][not value]
        check_dimension(key, value)
        if key in NON_NEGATIVE_ATTRIBUTES and _negative(value) and self.category is not Category.ANIMATION:
            raise ValueError(f"<{self.tag}> {key} must be >= 0, got {value}")
        if isinstance(value, str) and key in choices():
            value = normalize_choice(self.tag, key, value)
        if key in _PRESET_KEYS and isinstance(value, str):
            value = _definition_preset(key, value)
        elif key in _MARKER_KEYS and isinstance(value, AttributeAccess) and getattr(value, "tag", "marker") != "marker":
            from ._element_markers import as_marker

            value = as_marker(cast("Element", value))
            object.__setattr__(value, FOLLOWS_STROKE, True)
        value = self._page_value(key, value)
        if key in COLOR_ATTRIBUTES and isinstance(value, str):
            if not (key == "fill" and self.category is Category.ANIMATION):
                _check_paint(key, value)
                value = standard_name(value)
        elif key in COLOR_ATTRIBUTES and not isinstance(value, AttributeAccess) and not hasattr(value, "svg_value"):
            value = as_color(value)
        if isinstance(value, Color) and value.shape:
            raise ValueError(f"{key} takes one color, not a color array of shape {value.shape}; "
                             "index one color, or use vs.batch for one color per item")
        if isinstance(value, Color) and value.a < 1.0 and key in COLOR_ATTRIBUTES:
            if key not in COLOR_OPACITY:
                raise ValueError(f"{key} has no opacity in SVG 1.1; use an opaque color")
            self._store(COLOR_OPACITY[key], value.a)
            value = value.opaque
        if isinstance(value, AttributeAccess):  # only elements mix in AttributeAccess
            value = value.iri if key in HREF_ATTRIBUTES else value.url
        elif isinstance(value, FuncIRI) and key in HREF_ATTRIBUTES:
            value = IRI(value.target, value.element)
        self._store(key, value)
        if getattr(value, "element", None) is not None:
            self._define_references(cast("Element", self))

    def _page_value(self, key: str, value: AttrValue) -> AttrValue:
        """A length attribute given in Python, in user units of the page this element is on."""
        if key not in LENGTH_ATTRIBUTES:
            return value
        if isinstance(value, str):
            try:
                parsed = Length.from_string(value)
            except (TypeError, ValueError):
                return value
            value = parsed if parsed.absolute and parsed.unit is not Unit.NONE else value
        if isinstance(value, Length) and self.parent is not None:
            return page_length(value, page_unit(cast("Element", self)))
        return value

    def _inline_style(self) -> Style | None:
        """The inline ``style`` declarations, or None when there is no ``style`` attribute."""
        raw = self.attributes.get("style")
        return None if raw is None else Style(raw)

    def _store(self, key: str, value: AttrValue) -> None:
        """Write *value* where it takes effect: the inline style when it declares *key*, when *key* is a CSS-only
        property, or when the element has a theme role (whose rule would override the attribute), else the
        attribute."""
        style = self._inline_style() if key in PRESENTATION_ATTRIBUTES or key in CSS_PROPERTIES else None
        if key in ROLE_OVERRIDABLE and value is not None and (style is None or key not in style) and _has_role(
                self.attributes.get("class")):
            style = style if style is not None else Style()
            style[key] = value
            self.attributes.pop(key, None)
            self.attributes["style"] = style
            return
        if key in CSS_PROPERTIES and value is not None:
            style = style if style is not None else Style()
        elif style is None or key not in style:
            if value is not None:
                _set_item(self.attributes, key, value)  # the tracked dict's write, without its extra call
                _CURRENT[0] = _SHAPES[0] = self.attributes.stamp = None  # type: ignore[attr-defined]
            return
        style[key] = value
        if style:
            self.attributes["style"] = style
        else:
            del self.attributes["style"]

    @chainable
    def update(self, attributes: Mapping[str, AttrValue] | None = None, /, **kwargs: AttrValue) -> Self:
        """Set several attributes; ``None`` values are skipped.

        Parameters
        ----------
        attributes : mapping, optional
            Attributes by name. Defaults to None.
        **kwargs
            More attributes, Python spelling.

        See Also
        --------
        set : Set a single attribute.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.rect(0, 0, 1, 1)
        >>> _ = r.update(fill="red", stroke=None)
        >>> r.get("fill")
        'red'
        """
        for name, value in (attributes or {}).items():
            if value is not None:
                self._set(name, value)
        self._assign(**kwargs)
        return self

    def _assign(self, **values: AttrValue) -> None:
        """Set each value that is not None: ``update`` without the chaining, for constructors."""
        for name, value in values.items():
            if value is not None:
                self._set(name, value)

    @overload
    def get(self, name: str) -> AttrValue | None: ...
    @overload
    def get(self, name: str, default: T) -> AttrValue | T: ...
    def get(self, name: str, default: object = None) -> object:
        """Return an attribute value, or *default* if it is not set.

        A presentation property declared in the inline ``style`` is read from there, as it overrides
        the attribute.

        Parameters
        ----------
        name : str
            The attribute name, Python or SVG spelling.
        default : object, optional
            Returned when the attribute is absent. Defaults to None.

        Returns
        -------
        object
            The stored value or the default.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.rect(0, 0, 1, 1, stroke_width=2)
        >>> r.get("stroke_width"), r.get("fill", "none")
        (2, 'none')
        >>> vs.rect(0, 0, 1, 1, style="fill:blue").get("fill")
        'blue'
        """
        key = svg_name(name)
        style = self._inline_style() if key in PRESENTATION_ATTRIBUTES or key in CSS_PROPERTIES else None
        if style is not None and key in style:
            return style[key]
        return self.attributes.get(key, default)

    def has(self, name: str) -> bool:
        """Report whether an attribute is set.

        Parameters
        ----------
        name : str
            The attribute name, Python or SVG spelling.

        Returns
        -------
        bool
            True if the attribute is present.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.rect(0, 0, 1, 1).has("width")
        True
        """
        return svg_name(name) in self.attributes

    def discard(self, name: str) -> None:
        """Remove an attribute if it is set.

        Parameters
        ----------
        name : str
            The attribute name, Python or SVG spelling.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.rect(0, 0, 1, 1)
        >>> r.discard("width")
        >>> r.has("width")
        False
        """
        self.attributes.pop(svg_name(name), None)


ROLE_OVERRIDABLE = PRESENTATION_ATTRIBUTES - {"visibility", "display"}
"""Properties an element's own value keeps over its role; showing and hiding (often animated) stay attributes."""


def _is_typeface(value: object) -> bool:
    """Whether *value* is a :class:`~vecscript.Typeface`, which ``font=`` sets as the family."""
    from ....ops.typeface import Typeface

    return isinstance(value, Typeface)


def _has_role(classes: object) -> bool:
    """Whether a ``class`` value marks a theme role (a ``role-`` class)."""
    return isinstance(classes, str) and ("role-" in classes) and any(name.startswith("role-") for name in classes.split())
