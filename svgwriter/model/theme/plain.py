"""
Plain content: what nothing styles draws in the nearest theme around it.

Strokeless lines take the theme's ``ink`` role and text without a fill its ``lettering`` role while a document is
written; text without a font family is set in the theme's ``fonts.family``, measured that way before it is written
and given that family by the root, or by the theme scope it sits in, while it is written.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from ..._internal._constants import INK_ROLE, SCOPE_SCHEME_KEY, SCOPE_THEME_KEY
from ..attributes.cascade import computed
from ..attributes.rules import rule_set, rules_of
from ..attributes.values import format_value
from ..batch import Batch
from ._constants import PLAIN_LINE_TAGS, PLAIN_PASSED, PLAIN_ROLES, PLAIN_TEXT_TAGS, STYLE_ID
from .theme import Theme, role_state

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ..attributes.rules import Rule
    from ..elements.core import Element

__all__ = ["plain_family", "plain_fonts", "plain_ink", "release_plain", "text_family", "theme_family"]


def theme_family(theme: Theme) -> str:
    """The CSS ``font-family`` list of *theme*'s ``fonts.family``: the family text nothing sets one for is set in.

    Parameters
    ----------
    theme : Theme
        The theme.

    Returns
    -------
    str
        The family list.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import theme_family
    >>> theme_family(svg.themes.get("paper"))
    "Georgia, 'Times New Roman', serif"
    """
    return str(format_value(theme.fonts.family))


def plain_family(element: Element) -> str:
    """The family *element* draws text in when nothing sets one: :func:`theme_family` of the side it is drawn in.

    The side is the one :attr:`Element.shown_theme <svgwriter.Element.shown_theme>` gives: the nearest theme
    around the element, a scope's or a ``with theme:`` block's, else the document's.

    Parameters
    ----------
    element : Element
        A text element, or any element whose text would inherit its family.

    Returns
    -------
    str
        The family list.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import plain_family
    >>> doc = svg.Document(theme="paper")
    >>> note = doc.text("Note", x=0, y=20)
    >>> plain_family(note)
    "Georgia, 'Times New Roman', serif"
    >>> doc.color_scheme = "dark"
    >>> plain_family(note)
    "Helvetica, Arial, 'DejaVu Sans', sans-serif"
    """
    from .scopes import drawn_side

    return theme_family(drawn_side(element))


def text_family(element: Element, rules: Iterable[Rule] | None = None) -> str:
    """The font family *element* is set in: the one it has or inherits (style rules included), else
    :func:`plain_family`.

    Parameters
    ----------
    element : Element
        A text element.
    rules : iterable of Rule, optional
        The style rules of its tree. Defaults to None, which collects them from its root.

    Returns
    -------
    str
        The family list.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import text_family
    >>> doc = svg.Document(theme="paper")
    >>> text_family(doc.text("A", x=0, y=20)), text_family(doc.text("B", x=0, y=40, font_family="monospace"))
    ("Georgia, 'Times New Roman', serif", 'monospace')
    """
    found = computed(element, "font-family", None, rules)
    return plain_family(element) if found is None else str(found)


@contextmanager
def plain_ink(root: Element, theme: Theme) -> Generator[Callable[[], None], None, None]:
    """Give the plain lines and text under *root* the theme's ``ink`` and ``lettering`` roles for the block.

    A line, polyline or open path that nothing strokes takes ``ink`` (a ``stroke`` in the foreground color, at
    the width in force), and text that nothing fills takes ``lettering`` (a ``fill`` in the text color). Nothing
    means no value set on the element, inherited from a group, or given by a class (a theme role or the
    document's own rules) or ``style``, and no animation of it. A theme scope's sheet styles the roles of its
    elements, so they take the nearest theme's colors. Content of ``<defs>``, symbols, markers and patterns is left
    alone: it is painted where it is used. The classes are removed again on exit.

    Parameters
    ----------
    root : Element
        The document root.
    theme : Theme
        The side of the document's theme the output shows.

    Yields
    ------
    callable
        Moves each ``class`` the block gave an element without one after the attributes added since (a layout's
        ``transform``), so writing the document again gives the same text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import plain_ink
    >>> doc = svg.Document(60, 20)
    >>> line, label = doc.line(0, 0, 5, 5), doc.text("Hi", x=10, y=15)
    >>> with plain_ink(doc.root, doc.theme):
    ...     line.get("class"), label.get("class")
    ('role-ink', 'role-lettering')
    >>> line.get("class") is None, label.get("class") is None
    (True, True)
    """
    roles = [role for role in PLAIN_ROLES if role in theme._styles]
    candidates = [(element, role) for element in root.iter() for role in roles if _candidate(element, role)]
    added: list[tuple[Element, object, object]] = []
    if candidates:
        rules = rule_set(rules_of(root))
        gives = _Gives(theme)
        for element, role in candidates:
            if not _plain(element, role, rules, gives):
                continue
            old = element.attributes.get("class")
            stamp = getattr(element.attributes, "stamp", None)
            added.append((element, old, stamp))
            name = Theme.class_name(role)
            element.attributes["class"] = f"{old} {name}" if old else name
            element.attributes.stamp = stamp  # type: ignore[attr-defined]

    def last() -> None:
        for element, old, _ in added:
            if old is None:
                stamp = getattr(element.attributes, "stamp", None)
                element.attributes["class"] = element.attributes.pop("class")
                element.attributes.stamp = stamp  # type: ignore[attr-defined]

    try:
        yield last
    finally:
        for element, old, stamp in reversed(added):
            if old is None:
                element.attributes.pop("class", None)
            else:
                element.attributes["class"] = old
            element.attributes.stamp = stamp  # type: ignore[attr-defined]


@contextmanager
def plain_fonts(root: Element) -> Generator[None, None, None]:
    """Give text under *root* that nothing sets a family for its :func:`plain_family`, for the block.

    The root takes the document side's family, so every viewer draws such text in the font svgwriter lays it out in
    (SVG leaves the initial font to the viewer, and browsers pick a serif). A theme scope whose side has another
    family takes its own, so its text inherits it; text with a family of its own, inherited or from a rule, keeps
    it. Documents without such text are unchanged.

    Parameters
    ----------
    root : Element
        The document root.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import plain_fonts
    >>> doc = svg.Document(60, 40, theme="paper")
    >>> _ = doc.text("a", x=0, y=10)
    >>> card = doc.group(svg.text("b", x=0, y=30), color_scheme="dark")
    >>> with plain_fonts(doc.root):
    ...     doc.root.get("font-family"), card.get("font-family")
    ("Georgia, 'Times New Roman', serif", "Helvetica, Arial, 'DejaVu Sans', sans-serif")
    >>> doc.root.get("font-family") is None, card.get("font-family") is None
    (True, True)
    """
    texts = [element for element in root.iter() if _tag(element) in PLAIN_TEXT_TAGS]
    rules = rule_set(rules_of(root)) if texts else None
    given: dict[int, tuple[Element, str]] = {}
    for text in texts:
        if computed(text, "font-family", None, rules) is None and not _items_have(text, "font-family"):
            _give_family(text, root, given)
    added: list[tuple[Element, object]] = []
    for element, family in given.values():
        stamp = getattr(element.attributes, "stamp", None)
        added.append((element, stamp))
        element.attributes["font-family"] = family
        element.attributes.stamp = stamp  # type: ignore[attr-defined]
    try:
        yield
    finally:
        for element, stamp in reversed(added):
            element.attributes.pop("font-family", None)
            element.attributes.stamp = stamp  # type: ignore[attr-defined]


def release_plain(root: Element) -> None:
    """Take what writing gave a parsed file's plain content back off: the ``ink`` and ``lettering`` classes and
    the font families :func:`plain_fonts` wrote.

    The document's theme gives them again as it writes, to what is still plain then, so a value set after the file
    is opened wins and a theme set later restyles it. A class on an element that has its value without it stays,
    as does a family other than the one writing would give there: they are the element's own. Call it once the
    document has its theme. Trees without svgwriter's theme sheet are left alone.

    Parameters
    ----------
    root : Element
        The root ``<svg>`` of a parsed file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.plain import release_plain
    >>> doc = svg.Document(60, 20)
    >>> _ = doc.text("Hi", x=10, y=15)
    >>> root = svg.io.parse(doc.to_string())
    >>> root.find(svg.Text).classes, root.get("font-family")
    (['role-lettering'], "Helvetica, Arial, 'DejaVu Sans', sans-serif")
    >>> release_plain(root)
    >>> root.find(svg.Text).classes, root.get("font-family")
    ([], None)
    """
    if root.get_element_by_id(STYLE_ID) is None:
        return
    names = {Theme.class_name(role): role for role in PLAIN_ROLES}
    rules: list[Rule] | None = None
    for element in list(root.iter()):
        stamp = getattr(element.attributes, "stamp", None)
        if "font-family" in element.attributes and _gives_family(element, root):
            element.attributes.pop("font-family")
        for name in [name for name in str(element.attributes.get("class", "")).split() if name in names]:
            rules = rule_set(rules_of(root)) if rules is None else rules
            old = element.attributes["class"]
            element.attributes["class"] = " ".join(other for other in str(old).split() if other != name)
            role = names[name]
            if not _candidate(element, role) or computed(element, PLAIN_ROLES[role], None, rules) is not None:
                element.attributes["class"] = old
        if element.attributes.get("class") == "":
            element.attributes.pop("class")
        element.attributes.stamp = stamp  # type: ignore[attr-defined]


class _Gives:
    """Whether a class names a role of the theme that gives a property, cached."""

    def __init__(self, theme: Theme) -> None:
        self.theme = theme
        self.by_class = {Theme.class_name(role): role for role in theme._styles if role_state(role) is None}
        self.known: dict[tuple[str, str], bool] = {}

    def __call__(self, name: str, prop: str) -> bool:
        key = (name, prop)
        if key not in self.known:
            role = self.by_class.get(name)
            self.known[key] = role is not None and prop in self.theme._styles[role]
        return self.known[key]


def _candidate(element: Element, role: str) -> bool:
    """Whether *element* is the kind of element *role* paints, with no value of its own for the role's property.

    A compact batch stands for its items: its ``<g>`` takes the role, which they inherit.
    """
    prop = PLAIN_ROLES[role]
    if prop in element.attributes or _items_have(element, prop):
        return False
    if role == INK_ROLE:
        return _tag(element) in PLAIN_LINE_TAGS and _open(element)
    return _tag(element) in PLAIN_TEXT_TAGS


def _tag(element: Element) -> str:
    """The tag of *element*, or of the items of a compact batch, which are not elements yet."""
    return element.item_type.tag if isinstance(element, Batch) and element.compact else element.tag


def _items_have(element: Element, name: str) -> bool:
    """Whether *element* is a compact batch some of whose items set attribute *name*."""
    return isinstance(element, Batch) and element.compact and any(value is not None for value in element.column(name))


def _plain(element: Element, role: str, rules: list[Rule], gives: _Gives) -> bool:
    """Whether nothing gives *element* the property *role* gives: no animation, rule, group or theme role."""
    prop = PLAIN_ROLES[role]
    if any(getattr(child, "attributes", {}).get("attributeName") == prop for child in element.children):
        return False
    node: Element | None = element
    while node is not None:
        if node.tag in PLAIN_PASSED or any(gives(name, prop) for name in str(node.attributes.get("class", "")).split()):
            return False
        node = node.parent
    return computed(element, prop, None, rules) is None


def _open(element: Element) -> bool:
    """Whether *element* is a line, a polyline or a path whose last subpath is not closed.

    The path data is read as stored, so a follower (a connector read from a file) is not redrawn by asking.
    """
    if element.tag != "path":
        return True
    from ..pathdata.commands import ClosePath

    data = element.attributes.get("d")
    if data is None or isinstance(data, str):
        text = str(data or "").rstrip()
        return bool(text) and text[-1] not in "zZ"
    return len(data) > 0 and not isinstance(data[-1], ClosePath)  # type: ignore[arg-type]


def _gives_family(element: Element, root: Element) -> bool:
    """Whether *element*'s ``font-family`` is the one :func:`plain_fonts` gives it: the root's plain family, or a
    theme scope's that differs from what is around it."""
    family = str(element.attributes["font-family"])
    if element is root:
        return family == plain_family(root)
    if SCOPE_THEME_KEY not in element.attributes and SCOPE_SCHEME_KEY not in element.attributes:
        return False
    return family == plain_family(element) and (element.parent is None or family != plain_family(element.parent))


def _give_family(text: Element, root: Element, given: dict[int, tuple[Element, str]]) -> None:
    """Record in *given* the element whose ``font-family`` *text* inherits its plain family from.

    That is the nearest theme scope around *text* whose side sets text in another family than what is around it,
    else the root.
    """
    node: Element | None = text
    while node is not None and node is not root:
        if SCOPE_THEME_KEY in node.attributes or SCOPE_SCHEME_KEY in node.attributes:
            family = plain_family(node)
            parent = node.parent
            if parent is None or family != plain_family(parent):
                given.setdefault(id(node), (node, family))
                return
        node = node.parent
    given.setdefault(id(root), (root, plain_family(root)))


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
