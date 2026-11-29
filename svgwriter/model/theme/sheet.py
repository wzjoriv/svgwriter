"""
The theme ``<style>`` sheet of a tree: the roles it uses and the sheet written while it is output.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from ...errors import ThemeError
from ..color.color import Color
from ._constants import ROLE_CLASS_PREFIX, SHEET_THEME_NAME, STYLE_ID
from ._expression import is_expression
from ._resolve import resolve_role
from ._validate import suggest
from .theme import Theme, role_state, themes

if TYPE_CHECKING:
    from ..attributes.rules import Rule
    from ..elements.core import Element

__all__ = ["STYLE_ID", "applied", "role_rules", "sheet_theme", "themed_properties", "unknown_role_message",
           "used_roles"]


def used_roles(theme: Theme, root: Element) -> list[str]:
    """The roles of *theme* that elements under *root* carry, in theme order.

    Parameters
    ----------
    theme : Theme
        The theme whose roles are looked for.
    root : Element
        The tree to search, including itself.

    Returns
    -------
    list of str
        Role names.

    Raises
    ------
    ThemeError
        If an element carries a ``role-`` class that the theme does not define.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import used_roles
    >>> g = svg.group(svg.circle(0, 0, 1).as_role("dot"), svg.rect(0, 0, 1, 1).as_role("box"))
    >>> used_roles(svg.themes.get("light"), g)
    ['box', 'dot']
    """
    by_class = {Theme.class_name(role): role for role in theme.roles if role_state(role) is None}
    found: set[str] = set()
    for element in root.iter():
        for name in str(element.attributes.get("class", "")).split():
            if not name.startswith(ROLE_CLASS_PREFIX):
                continue
            if name not in by_class:
                raise ThemeError(unknown_role_message(theme, element, name))
            found.add(by_class[name])
    return [role for role in theme.roles if role in found or (role_state(role) or ("",))[0] in found]


def themed_properties(theme: Theme, where: str, properties: dict[str, str]) -> dict[str, str]:
    """CSS *properties* with ``{palette.name}`` references and ``=`` expressions resolved against *theme*.

    Values are checked like a role's; errors start with *where*. Properties without references come
    back unchanged.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import themed_properties
    >>> themed_properties(svg.themes.get("light"), "hover", {"fill": "{palette.accent}"})
    {'fill': '#fbbf24'}
    """
    if not any("{" in value or is_expression(value) for value in properties.values()):
        return properties
    resolved = resolve_role(theme, where, properties, where)
    return {name: value.svg_value() if isinstance(value, Color) else str(value) for name, value in resolved.items()}


def unknown_role_message(theme: Theme, element: Element, name: str) -> str:
    """Why *element*'s class *name* has no role in *theme*, naming the ``as_role`` call and close roles."""
    role = name.removeprefix(ROLE_CLASS_PREFIX).replace("-", ".")
    label = f"<{element.tag} id={element.id!r}>" if element.id else f"<{element.tag}>"
    return (f"{label}.as_role({role!r}): theme {theme.name!r} has no role {role!r}"
            f"{suggest(role, theme.roles)}")


@contextmanager
def applied(theme: Theme, root: Element) -> Generator[None, None, None]:
    """Hold the theme sheet in *root* for the duration of the block.

    The sheet is a ``<style id="svgwriter-theme">`` with rules for the roles in use. An existing one
    (from a parsed file) has its text replaced; otherwise one is inserted at the top. Presets built from
    another theme's colors are rebuilt with *theme*'s, role gradients and patterns join ``<defs>`` and
    role effects style their elements. The tree is restored on exit. Nothing is written when no role is
    used, no sheet exists and nothing follows the theme.

    Parameters
    ----------
    theme : Theme
        The theme to apply.
    root : Element
        The root ``<svg>``.

    Yields
    ------
    None

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import applied
    >>> root = svg.Svg(svg.circle(0, 0, 1).as_role("dot"))
    >>> with applied(svg.themes.get("mono"), root):
    ...     root[0].css
    '.role-dot { fill:#000000;stroke:#000000;stroke-width:1px }'
    >>> len(root)
    1
    """
    from ._output import theme_output

    roles = used_roles(theme, root)
    existing = root.get_element_by_id(STYLE_ID)
    with theme_output(theme, roles, root) as changed:
        if changed:
            roles = used_roles(theme, root)  # effects and paints bring roles of their own (filter.shadow)
        if not roles and existing is None:
            yield
            return
        with _role_attributes(theme, roles, root), _sheet(theme, roles, root, existing):
            yield


@contextmanager
def _role_attributes(theme: Theme, roles: list[str], root: Element) -> Generator[None, None, None]:
    """Set role geometry (``rx``, ``ry``, ``r``) on elements that carry the role and lack it, for the block."""
    by_class = {Theme.class_name(role): theme.attributes(role) for role in roles if role_state(role) is None}
    by_class = {name: values for name, values in by_class.items() if values}
    added: list[tuple[Element, str]] = []
    if by_class:
        for element in root.iter():
            for name in str(element.attributes.get("class", "")).split():
                for key, value in by_class.get(name, {}).items():
                    if key not in element.attributes:
                        element.attributes[key] = value
                        added.append((element, key))
    try:
        yield
    finally:
        for element, key in added:
            element.attributes.pop(key, None)


@contextmanager
def _sheet(theme: Theme, roles: list[str], root: Element, existing: Element | None) -> Generator[None, None, None]:
    """Hold the role style sheet in *root* for the block."""
    from ..elements.structure import StyleElement, Title

    css = theme.css(roles).css()
    if isinstance(existing, StyleElement):
        saved = existing.css
        existing.css = css
        try:
            yield
        finally:
            existing.css = saved
        return
    first = next(iter(root.children), None)
    sheet = root.insert(1 if isinstance(first, Title) else 0, StyleElement(css, id=STYLE_ID))
    try:
        yield
    finally:
        root.remove(sheet)


def sheet_theme(root: Element) -> Theme | None:
    """The theme that wrote the theme sheet of a parsed tree, so reopening a file keeps its look.

    A registered theme that writes exactly that sheet is returned; otherwise the current theme
    with the sheet's role styles, named ``"document"``.

    Parameters
    ----------
    root : Element
        The root ``<svg>``.

    Returns
    -------
    Theme or None
        The theme, or None when the tree has no theme sheet.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import sheet_theme
    >>> doc = svg.Document(10, 10, theme="dark")
    >>> _ = doc.circle(5, 5, 2).as_role("dot")
    >>> sheet_theme(svg.parse(doc.to_string())).name
    'dark'
    >>> sheet_theme(svg.Svg()) is None
    True
    """
    from ..attributes.rules import parse_css
    from ..elements.structure import StyleElement

    sheet = root.get_element_by_id(STYLE_ID)
    if not isinstance(sheet, StyleElement):
        return None
    css = sheet.css
    for name in themes.list():
        theme = themes.get(name)
        try:
            roles = used_roles(theme, root)
        except ThemeError:
            continue
        if theme.css(roles).css() == css:
            return theme
    prefix = "." + ROLE_CLASS_PREFIX
    roles = {rule.selector.removeprefix(prefix).replace("-", ".").replace(":", "."):
             {key: value for key, value, _ in rule.declarations}
             for rule in parse_css(css) if rule.selector.startswith(prefix)}
    return Theme.current().replace(name=SHEET_THEME_NAME, roles=roles)


def role_rules(theme: Theme) -> dict[str, list[Rule]]:
    """The theme's role styles as parsed style rules, by the class name each one matches.

    A document attaches them to its root, so styles looked up before output (layout measuring text,
    ``computed``) see the theme the output will write.

    Parameters
    ----------
    theme : Theme
        The theme.

    Returns
    -------
    dict of str to list of Rule
        The rules of each ``role-`` class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import role_rules
    >>> role_rules(svg.themes.get("mono"))["role-dot"][0].declarations[0]
    ('fill', '#000000', False)
    """
    from ..attributes.rules import parse_css

    cached: dict[str, list[Rule]] | None = theme._class_rules
    if cached is None:
        cached = {}
        for rule in parse_css(theme.css().css()):
            cached.setdefault(rule.selector.removeprefix("."), []).append(rule)
        object.__setattr__(theme, "_class_rules", cached)
    return cached

