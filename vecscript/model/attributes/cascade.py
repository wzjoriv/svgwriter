"""
CSS style sheets and computed values: parsing, selector matching and inheritance.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from typing import TYPE_CHECKING, Final

from ..._internal._constants import COMPUTED_MEMO, MOVED_ATTRIBUTES
from ..._internal._generation import shape_generation
from ._constants import (
    CSS_DIMENSION_RE,
    INLINE_CACHE_SIZE,
    MARKER_LONGHANDS,
    MATCHED_CACHE_SIZE,
    ROOT_RULES,
    STYLE_MEMO,
)
from ._selectors import compile_selector, matches_selector
from .names import CSS_PROPERTIES, PRESENTATION_ATTRIBUTES
from .rules import Rule, RuleSet, forget_rules, rule_set, rules_for, rules_of
from .style import Style

if TYPE_CHECKING:
    from ..elements.core import Element

__all__ = ["INHERITED", "computed", "css_declarations", "matches", "resolve_styles", "specified"]


INHERITED: Final = frozenset({
    "clip-rule", "color", "color-interpolation", "color-interpolation-filters", "color-profile", "color-rendering",
    "cursor", "direction", "fill", "fill-opacity", "fill-rule", "font", "font-family", "font-size",
    "font-kerning", "font-optical-sizing", "font-size-adjust", "font-stretch", "font-style", "font-variant",
    "font-variant-ligatures", "font-variation-settings",
    "font-weight", "glyph-orientation-horizontal",
    "glyph-orientation-vertical", "image-rendering", "kerning", "letter-spacing", "marker", "marker-end",
    "marker-mid", "marker-start", "pointer-events", "shape-rendering", "stroke", "stroke-dasharray",
    "stroke-dashoffset", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-opacity",
    "stroke-width", "text-anchor", "text-rendering", "visibility", "word-spacing", "writing-mode",
})
"""Properties that inherit by default (SVG 1.1, appendix N, and CSS Fonts 4 for the variation properties)."""


def matches(element: Element, selector: str) -> bool:
    """Return whether an element matches a CSS selector.

    Supports type, ``*``, ``#id``, ``.class``, attribute selectors, ``:first-child``
    and the descendant, child (``>``), adjacent (``+``) and general (``~``) sibling combinators.

    Parameters
    ----------
    element : Element
        The element to test.
    selector : str
        A single selector, without commas.

    Returns
    -------
    bool
        True if the element matches.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import matches
    >>> g = vs.Group(class_="icon")
    >>> rect = g.add(vs.Rect(width=1, height=1))
    >>> matches(rect, "g.icon > rect")
    True
    >>> matches(rect, ".other rect")
    False
    """
    return matches_selector(element, compile_selector(selector))


def css_declarations(element: Element, rules: Iterable[Rule]) -> dict[str, str]:
    """Return the declarations from style rules that apply to an element.

    Conflicts are resolved by ``!important``, then specificity, then source order.

    Parameters
    ----------
    element : Element
        The element to style.
    rules : iterable of Rule
        Candidate rules, as from `rules_of`; an element in a theme scope adds its scope's role rules
        (:func:`~vecscript.model.attributes.rules.rules_for`).

    Returns
    -------
    dict of str to str
        The winning value for each property.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import css_declarations
    >>> from vecscript.model.attributes.rules import parse_css
    >>> rect = vs.Rect(0, 0, 1, 1, class_="a", id="r")
    >>> rules = parse_css(".a { fill: red } #r { fill: blue }")
    >>> css_declarations(rect, rules)
    {'fill': 'blue'}
    """
    return dict(_declarations(element, rules_for(element, rules)))


_NONE: Final[dict[str, str]] = {}
_UNSET: Final = object()
"""A property not looked up yet in a computed-value memo."""


def _declarations(element: Element, rules: RuleSet) -> dict[str, str]:
    """The matched declarations, shared and read-only; memoized on the element while nothing they depend on changes."""
    if not rules:
        return _NONE
    attributes = element.attributes
    ident = attributes.get("id")
    ident = None if ident is None else str(ident)
    classes = str(attributes.get("class", ""))
    key = (element.tag, ident, classes, *(_text(attributes.get(name)) for name in rules.attribute_names))
    memo = element.__dict__.get(STYLE_MEMO)
    if memo is not None and memo[0] is rules and memo[1] == key:
        return memo[2]  # type: ignore[no-any-return]
    shared = rules.matched.get(key)
    if shared is not None:
        object.__setattr__(element, STYLE_MEMO, (rules, key, shared))
        return shared
    candidates = rules.candidates(element.tag, ident, dict.fromkeys(classes.split()))
    winners: dict[str, tuple[tuple[bool, tuple[int, int, int], int], str]] = {}
    local = True
    for _, rule, selector in candidates:
        local = local and selector.local
        if not matches_selector(element, selector):
            continue
        for name, value, important in rule.declarations:
            rank = (important, rule.specificity, rule.order)
            if name not in winners or rank >= winners[name][0]:
                winners[name] = (rank, value)
    found = {name: value for name, (_, value) in winners.items()}
    if local:
        object.__setattr__(element, STYLE_MEMO, (rules, key, found))
        if len(rules.matched) >= MATCHED_CACHE_SIZE:
            rules.matched.clear()
        rules.matched[key] = found
    return found


def _specified(element: Element, name: str, rules: RuleSet) -> object | None:
    """:func:`specified` with the rules that style *element* already chosen."""
    raw = element.attributes.get("style")
    if isinstance(raw, Style) and "_" not in name:
        if name in raw:
            return str(raw[name])
    elif raw is not None:
        inline = _inline(element)
        if name in inline:
            return inline[name]
    sheet = _declarations(element, rules)
    if name in sheet:
        return sheet[name]
    return element.attributes.get(name)


def _text(value: object) -> str | None:
    return None if value is None else str(value)


def _inline(element: Element) -> dict[str, str]:
    raw = element.attributes.get("style")
    if raw is None:
        return _NONE
    if hasattr(raw, "items"):
        return {str(k): str(v) for k, v in raw.items()}
    return _parse_inline(str(raw))


@lru_cache(maxsize=INLINE_CACHE_SIZE)
def _parse_inline(raw: str) -> dict[str, str]:
    return {k.strip().lower(): v.strip() for k, sep, v in (item.partition(":") for item in raw.split(";")) if sep}


def specified(element: Element, name: str, rules: Iterable[Rule] | None = None) -> object | None:
    """Return the value set directly on an element.

    Looks at the inline ``style`` first, then matching style rules, then the
    presentation attribute. Nothing is inherited.

    Parameters
    ----------
    element : Element
        The element to inspect.
    name : str
        CSS property name, such as ``"fill"``.
    rules : iterable of Rule, optional
        Style rules of the element's tree; collected from its document when omitted. An element in a theme scope
        adds its scope's role rules (:func:`~vecscript.model.attributes.rules.rules_for`). Defaults to None.

    Returns
    -------
    object or None
        The specified value, or ``None`` when the element does not set it.

    See Also
    --------
    computed : The value after inheritance.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import specified
    >>> specified(vs.Rect(0, 0, 1, 1, fill="red", style="opacity:.5"), "opacity")
    '.5'
    >>> specified(vs.Rect(0, 0, 1, 1), "fill") is None
    True
    """
    return _specified(element, name, rules_for(element, rules))


def computed(element: Element, name: str, default: object = None, rules: Iterable[Rule] | None = None) -> object:
    """Return the computed value of a property.

    The value is the one specified on the element, else inherited from the
    nearest ancestor if the property inherits, else the default. The keyword
    ``inherit`` defers to the parent for any property.

    Parameters
    ----------
    element : Element
        The element to inspect.
    name : str
        CSS property name, such as ``"fill"``.
    default : object, optional
        Returned when no value applies. Defaults to None.
    rules : iterable of Rule, optional
        Style rules of the element's tree; collected from its document when omitted. Each element walked adds the
        role rules of the theme scope it is in (:func:`~vecscript.model.attributes.rules.rules_for`), so a value
        inherited from outside a scope keeps the document's styles. Defaults to None.

    Returns
    -------
    object
        The computed value.

    See Also
    --------
    specified : The value set on the element itself.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import computed
    >>> g = vs.Group(fill="green", opacity=0.5)
    >>> rect = g.add(vs.Rect(width=1, height=1))
    >>> computed(rect, "fill")
    'green'
    >>> computed(rect, "opacity", "1")
    '1'
    """
    tree = rules_of(element.root) if rules is None else rule_set(rules)
    marker = shape_generation()
    visited: list[dict[str, object]] = []
    found: object = _UNSET
    positional = tree.positional
    node: Element | None = element
    while node is not None:
        own = rules_for(node, tree)
        memo = node.__dict__.get(COMPUTED_MEMO)
        if memo is None or memo[0] is not marker or memo[1] is not own:
            memo = (marker, own, {})
            object.__setattr__(node, COMPUTED_MEMO, memo)
        values = memo[2]
        found = values.get(name, _UNSET)
        if found is not _UNSET:
            break
        visited.append(values)
        positional = positional or own.positional
        value = _specified(node, name, own)
        if value is not None and str(value).strip() != "inherit":
            found = value
            break
        if value is None and name not in INHERITED:
            found = None
            break
        node = node.parent
    if found is _UNSET:
        found = None
    if not positional and name not in MOVED_ATTRIBUTES:
        for values in visited:
            values[name] = found
    return default if found is None else found


def resolve_styles(root: Element, *, keep_css: bool = False) -> None:
    """Rewrite a tree so CSS and inline styles become presentation attributes.

    The tree is modified in place: matching rule declarations and inline
    ``style`` values are written as attributes and the ``style`` attribute is
    removed; ``<style>`` sheets, now folded in, are removed too, so later lookups do not apply
    their rules a second time over inline values. Renderers that ignore CSS then see the same result. The CSS-only ``marker``
    shorthand becomes ``marker-start``, ``marker-mid`` and ``marker-end``, and CSS units, which
    are case-insensitive (``20PX``), are written in the lower case attributes require.

    Parameters
    ----------
    root : Element
        The root of the tree to rewrite.
    keep_css : bool, optional
        Keep the ``style`` attributes and ``<style>`` sheets next to the new attributes. CSS outranks presentation
        attributes, so viewers that apply CSS show the same picture (and keep ``:hover`` rules), while viewers that
        strip CSS, such as sanitized notebook previews, still see every resolved value. Defaults to False.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import resolve_styles
    >>> doc = vs.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:red"/></svg>')
    >>> resolve_styles(doc)
    >>> next(doc.iter("rect")).attributes["fill"]
    'red'
    >>> doc = vs.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:red"/></svg>')
    >>> resolve_styles(doc, keep_css=True)
    >>> sorted(next(doc.iter("rect")).attributes)
    ['fill', 'style']
    """
    rules = rules_of(root)
    for element in root.iter():
        values = {**_declarations(element, rules_for(element, rules)), **_inline(element)}
        if "marker" in values:
            shorthand = values.pop("marker")
            values = {**dict.fromkeys(MARKER_LONGHANDS, shorthand), **values}
        if not values:
            continue
        if not keep_css:
            element.attributes.pop("style", None)
        for name, value in values.items():
            if name in PRESENTATION_ATTRIBUTES or name in CSS_PROPERTIES or name == "transform":
                dimension = CSS_DIMENSION_RE.match(str(value))
                element.attributes[name] = (dimension[1] + dimension[2].lower()) if dimension else value
    if keep_css:
        return
    for sheet in list(root.iter("style")):
        if sheet.parent is not None:
            sheet.parent.remove(sheet)
    root.__dict__.pop(ROOT_RULES, None)
    forget_rules(root)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
