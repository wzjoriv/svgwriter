"""
Theme scopes: elements that show their subtree in another theme, or in one side of the theme in effect
(``el.theme``, ``el.color_scheme``), resolved while a document is written.

Each distinct look a tree's scopes show gets a class (``theme-default-dark``). While the tree is written, every
element of a scope that carries a role takes that class, and the theme sheet adds rules that combine it with each
role (``.theme-default-dark.theme-default-dark.role-box``), repeated so they outrank the document's own role rules;
the nearest scope wins because an element takes only its nearest scope's class. A scope's element also takes the ``scope`` role,
the scope's ink for the unstyled content inside it.
"""

from __future__ import annotations

import re
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..._internal._constants import ROLE_CLASS_PREFIX, SCOPE_SCHEME_KEY, SCOPE_THEME_KEY
from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import (
    COLOR_SCHEMES,
    DOCUMENT_SCHEME_KEY,
    SCOPE_CLASS_PREFIX,
    SCOPE_ROLE,
    SCOPE_SPECIFICITY,
)
from .theme import Theme, role_state, theme_for, themes

if TYPE_CHECKING:
    from ..elements.core import Element

__all__ = ["SCOPE_MARKER", "Scope", "element_theme", "find_scopes", "note_scope", "release_scopes", "scope_marks", "scope_roles", "scopes_marked",
           "set_scheme",
           "set_theme", "shown_theme"]

SCOPE_MARKER = "/* theme scopes */"
"""The comment that starts the scope rules of a theme sheet, after the document's own."""
_UNSAFE_RE = re.compile(r"[^\w-]+")
_MARKED: ContextVar[bool] = ContextVar("vecscript_scopes_marked", default=False)
"""Whether a tree's scopes are marked for writing here: a document made from a copy of it then keeps the marks."""
_SEEN = [False]
"""Whether any element has had a theme or color scheme of its own: until then, writing skips the search."""


def note_scope() -> None:
    """Record that an element now has a theme or color scheme of its own (set, or read from a file)."""
    from ..attributes.rules import note_scopes

    _SEEN[0] = True
    note_scopes()


def scopes_marked() -> bool:
    """Whether a tree's scopes are marked for writing here (:func:`scope_marks`): its theme sheet styles them.

    Examples
    --------
    >>> from vecscript.model.theme.scopes import scopes_marked
    >>> scopes_marked()
    False
    """
    return _MARKED.get()


@dataclass(eq=False)
class Scope:
    """One look a tree's scopes show: a theme (one side of it, or both following the viewer) and its elements.

    Attributes
    ----------
    theme : Theme
        The theme the scope shows.
    paired : bool
        Whether it follows the viewer: the theme's dark side under ``prefers-color-scheme`` (``"auto"``).
    name : str
        The class its elements take while the tree is written.
    roots : list of Element
        The elements that open the scope.
    members : list of Element
        Every element whose nearest scope it is, the roots included.
    """

    theme: Theme
    paired: bool
    name: str
    roots: list[Element] = field(default_factory=list)
    members: list[Element] = field(default_factory=list)

    @property
    def prefix(self) -> str:
        """The scope's class as the start of its rules' selectors, repeated to outrank document rules."""
        return ("." + self.name) * SCOPE_SPECIFICITY

    def owns(self, role: str) -> bool:
        """Whether the scope's theme styles *role* (otherwise the document's theme does)."""
        return role in self.theme.roles


def element_theme(element: Element) -> Theme | None:
    """The theme *element* opens a scope with, or None; a name read from a file resolves to the registered theme.

    Raises
    ------
    ThemeError
        If the name is not a registered theme.
    """
    value = element.attributes.get(SCOPE_THEME_KEY)
    if value is None or isinstance(value, Theme):
        return value
    try:
        return themes.get(str(value))
    except KeyError:
        raise ThemeError(f"<{element.tag}>.theme: unknown theme {value!r}{suggest(str(value), themes.list())}") from None


def set_theme(element: Element, value: Theme | str | None) -> None:
    """Give *element* its own theme, or None to follow the theme in effect around it; its components follow."""
    from .theme import follow_theme

    if value is None:
        element.attributes.pop(SCOPE_THEME_KEY, None)
        follow_theme(element)
        return
    if isinstance(value, str):
        try:
            value = themes.get(value)
        except KeyError:
            raise ThemeError(f"theme: unknown theme {value!r}{suggest(value, themes.list())}") from None
    if not isinstance(value, Theme):
        raise TypeError(f"theme takes a Theme, a registered theme name or None, got {type(value).__name__}")
    element.attributes[SCOPE_THEME_KEY] = value
    note_scope()
    follow_theme(element)


def set_scheme(element: Element, value: str | None) -> None:
    """Show *element*'s subtree in the ``"light"`` or ``"dark"`` side; ``"auto"`` or None follows what is around it.
    Its components follow."""
    from .theme import follow_theme

    if value is None or value == COLOR_SCHEMES[0]:
        element.attributes.pop(SCOPE_SCHEME_KEY, None)
        follow_theme(element)
        return
    if value not in COLOR_SCHEMES:
        raise ValueError(f"color_scheme must be one of {', '.join(map(repr, COLOR_SCHEMES))}, got {value!r}"
                         f"{suggest(str(value), COLOR_SCHEMES)}")
    element.attributes[SCOPE_SCHEME_KEY] = value
    note_scope()
    follow_theme(element)


def shown_theme(theme: Theme, scheme: str | None) -> tuple[Theme, bool]:
    """The theme *scheme* shows of *theme*, and whether it follows the viewer.

    None shows the theme as it is; ``"auto"`` its light side, with the dark side following the viewer; ``"light"``
    and ``"dark"`` that side.
    """
    if scheme is None:
        return theme, False
    if scheme == COLOR_SCHEMES[0]:
        light = theme.side("light")
        return light, light.side("dark") is not light
    return theme.side(scheme), False


def drawn_side(element: Element) -> Theme:
    """The theme side *element* is drawn in: the nearest scope's theme and side, else the theme in effect for it
    (:func:`~vecscript.model.theme.theme.theme_for`); ``"auto"`` gives the light side.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.scopes import drawn_side
    >>> drawn_side(vs.group(vs.rect(0, 0, 1, 1), color_scheme="dark")[0]).label
    'Default Dark'
    """
    theme: Theme | None = None
    side: str | None = None
    node: Element | None = element
    while node is not None and (theme is None or side is None):
        attributes = node.attributes
        if theme is None and SCOPE_THEME_KEY in attributes:
            theme = element_theme(node)
        if side is None and attributes.get(SCOPE_SCHEME_KEY):
            side = str(attributes[SCOPE_SCHEME_KEY])
        node = node.parent
    around = theme_for(element) if theme is None else theme
    return shown_theme(around, side or element.root.__dict__.get(DOCUMENT_SCHEME_KEY))[0]


def _class_of(theme: Theme, paired: bool, taken: set[str]) -> str:
    base = SCOPE_CLASS_PREFIX + (_UNSAFE_RE.sub("-", theme.label).strip("-").lower() or "theme")
    if paired:
        base += "-auto"
    name, count = base, 1
    while name in taken:
        count += 1
        name = f"{base}-{count}"
    taken.add(name)
    return name


def find_scopes(theme: Theme, scheme: str | None, root: Element) -> list[Scope]:
    """The scopes under *root* of a document showing *theme* in *scheme*, outermost first.

    An element opens a scope when it has its own theme or color scheme; what it leaves unset comes from around
    it. A scope that shows what is already in effect around it adds nothing.

    Parameters
    ----------
    theme : Theme
        The document's theme.
    scheme : {"auto", "light", "dark"} or None
        The document's color scheme; None shows the theme as it is.
    root : Element
        The tree.

    Returns
    -------
    list of Scope
        One per distinct look, empty when the tree has no scopes.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.scopes import find_scopes
    >>> root = vs.Svg(vs.group(vs.rect(0, 0, 1, 1).as_role("box"), color_scheme="dark"))
    >>> [(scope.name, scope.theme.label, len(scope.members)) for scope in find_scopes(vs.themes.default, None, root)]
    [('theme-default-dark', 'Default Dark', 2)]
    """
    from ..elements.core import Element

    if not _SEEN[0] or not any(SCOPE_THEME_KEY in node.attributes or SCOPE_SCHEME_KEY in node.attributes
                               for node in root.iter()):
        return []
    shown, paired = shown_theme(theme, scheme)
    document = (id(shown), paired)
    scopes: dict[tuple[int, bool], Scope] = {}
    taken: set[str] = set()
    stack: list[tuple[Element, Theme, str | None, Scope | None]] = [(root, theme, scheme, None)]
    while stack:
        element, current, side, scope = stack.pop()
        attributes = element.attributes
        if SCOPE_THEME_KEY in attributes or SCOPE_SCHEME_KEY in attributes:
            current = element_theme(element) or current
            side = attributes.get(SCOPE_SCHEME_KEY) or side
            look, follows = shown_theme(current, side)
            key = (id(look), follows)
            if key == document:
                scope = None
            else:
                scope = scopes.get(key)
                if scope is None:
                    scope = scopes[key] = Scope(look, follows, _class_of(look, follows, taken))
                scope.roots.append(element)
        if scope is not None:
            scope.members.append(element)
        stack.extend((child, current, side, scope) for child in reversed(element.children)
                     if isinstance(child, Element))
    return list(scopes.values())


def _role_classes(element: Element) -> list[str]:
    return [name for name in str(element.attributes.get("class", "")).split() if name.startswith(ROLE_CLASS_PREFIX)]


def scope_roles(scope: Scope) -> list[str]:
    """The roles of *scope*'s theme its elements carry (its ``scope`` role included), in theme order.

    Roles its theme lacks are left to the document's theme.
    """
    theme = scope.theme
    by_class = {Theme.class_name(role): role for role in theme.roles if role_state(role) is None}
    found = {SCOPE_ROLE}
    for element in scope.members:
        found.update(by_class[name] for name in _role_classes(element) if name in by_class)
    return [role for role in theme.roles if role in found or (role_state(role) or ("",))[0] in found]


@contextmanager
def scope_marks(scopes: list[Scope]) -> Generator[None, None, None]:
    """Give the elements of each scope its class for the block, and its roots the ``scope`` role.

    An element with a role takes the class of its nearest scope. A root that is not a shape takes the ``scope``
    role too, unless a fill reaches it already (set on it, inherited or from a rule), so the unstyled content
    inside it draws in the scope's foreground.
    """
    from ..attributes.cascade import computed
    from ..elements.shapes import Shape

    ink = Theme.class_name(SCOPE_ROLE)
    saved: list[tuple[Element, object, object]] = []

    def mark(element: Element, names: list[str]) -> None:
        old = element.attributes.get("class")
        own = str(old).split() if old else []
        stamp = getattr(element.attributes, "stamp", None)
        saved.append((element, old, stamp))
        element.attributes["class"] = " ".join(own + [name for name in names if name not in own])
        element.attributes.stamp = stamp  # type: ignore[attr-defined]

    inked = {id(root) for scope in scopes for root in scope.roots
             if not isinstance(root, Shape) and computed(root, "fill", None) is None}
    for scope in scopes:
        for element in scope.members:
            if id(element) in inked:
                mark(element, [ink, scope.name])
            elif _role_classes(element):
                mark(element, [scope.name])
    token = _MARKED.set(True)
    try:
        yield
    finally:
        _MARKED.reset(token)
        for element, old, stamp in reversed(saved):
            if old is None:
                element.attributes.pop("class", None)
            else:
                element.attributes["class"] = old
            element.attributes.stamp = stamp  # type: ignore[attr-defined]


def release_scopes(root: Element) -> None:
    """Take a written file's scope classes and rules back off, so the document's theme applies them afresh.

    The scope rules leave the theme sheet, and elements lose the scope classes and ``scope`` role writing gave
    them. A copy of a tree taken while it is written (a nested document) keeps them. A scope whose theme is not registered here gets back the look the file was written with: a theme
    holding the scope's rules, in place of its theme and color scheme.

    Parameters
    ----------
    root : Element
        The root ``<svg>`` of a parsed file; files without scope rules are left alone.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.scopes import release_scopes
    >>> doc = vs.Document(20, 20)
    >>> _ = doc.group(vs.text("Hi").as_role("caption"), color_scheme="dark")
    >>> root = vs.io.parse(doc.to_string())
    >>> release_scopes(root)
    >>> root.find(vs.Text).classes, "theme-" in root.find(vs.StyleTag).css
    (['role-caption'], False)
    """
    from ..attributes.rules import parse_css
    from ..elements.structure import StyleTag
    from ._constants import STYLE_ID

    sheet = root.get_element_by_id(STYLE_ID)
    if not isinstance(sheet, StyleTag) or _MARKED.get():
        return
    base, marker, scoped = sheet.css.partition(SCOPE_MARKER)
    if not marker:
        return
    rules = parse_css(scoped)
    ink = Theme.class_name(SCOPE_ROLE)
    for element in root.iter():
        names = str(element.attributes.get("class", "")).split()
        marks = [name for name in names if name.startswith(SCOPE_CLASS_PREFIX)]
        if not marks:
            continue
        opens = SCOPE_THEME_KEY in element.attributes or SCOPE_SCHEME_KEY in element.attributes
        value = element.attributes.get(SCOPE_THEME_KEY)
        if opens and isinstance(value, str) and themes.find(value) is None:
            prefix = ("." + marks[0]) * SCOPE_SPECIFICITY + "." + ROLE_CLASS_PREFIX
            roles = {rule.selector.removeprefix(prefix).replace("-", ".").replace(":", "."):
                     {key: text for key, text, _ in rule.declarations}
                     for rule in rules if rule.selector.startswith(prefix)}
            element.attributes[SCOPE_THEME_KEY] = Theme.current().replace(name=value, roles=roles)
            element.attributes.pop(SCOPE_SCHEME_KEY, None)
        kept = [name for name in names if name not in marks and not (opens and name == ink)]
        if kept:
            element.attributes["class"] = " ".join(kept)
        else:
            element.attributes.pop("class", None)
    sheet.css = base.rstrip()


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
