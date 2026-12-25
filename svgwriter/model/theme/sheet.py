"""
The theme ``<style>`` sheet of a tree: the roles it uses and the sheet written while it is output.
"""

from __future__ import annotations

import re
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, cast

from ..._internal._constants import FILE_THEME_KEY, NOTEBOOK_SCOPE_RE, ROLE_CLASS_PREFIX, SHEET_THEME_KEY
from ..._internal._messages import suggest
from ...errors import ThemeError
from ..color.color import Color, parse_color
from ._constants import (
    DARK_HOSTS,
    DARK_MEDIA,
    DEFAULT_THEME,
    LIGHT_HOSTS,
    PAGE_UNIT_RE,
    PAINT_PROPERTIES,
    PLAIN_ROLES,
    ROLE_ATTRIBUTES,
    SHEET_THEME_NAME,
    STYLE_ID,
    UNIT_DIGITS,
)
from ._expression import is_expression
from ._resolve import palette_paint, resolve_role
from ._validate import role_hint
from .theme import THEMES, Theme, document_theme, role_state, themes

_URL_RE = re.compile(r"\s*url\(\s*#([^)\s]+)\s*\)\s*")

if TYPE_CHECKING:
    from ..attributes.rules import Rule
    from ..elements.core import Element
    from .scopes import Scope

__all__ = ["STYLE_ID", "applied", "check_color_scheme", "file_theme_name", "page_lengths", "release_role_filters", "reshaped_classes", "role_css", "role_rules", "sheet_css", "sheet_families", "sheet_theme", "themed_properties",
           "unknown_role_message", "used_roles"]


def used_roles(theme: Theme, root: Element, scopes: Sequence[Scope] = (), *, strict: bool = True,
               prefix: str = "") -> list[str]:
    """The roles of *theme* that elements under *root* carry, in theme order.

    Parameters
    ----------
    theme : Theme
        The theme whose roles are looked for.
    root : Element
        The tree to search, including itself.
    scopes : sequence of Scope, optional
        The tree's theme scopes: a role the theme lacks is fine on an element whose scope's theme has it.
        Defaults to none.
    strict : bool, optional
        Raise for a role no theme defines; False leaves it out. Defaults to True.
    prefix : str, optional
        A prefix the classes carry before ``role-``, as in a notebook output (``s1a2b3c_role-box``). Defaults to
        none.

    Returns
    -------
    list of str
        Role names.

    Raises
    ------
    ThemeError
        If an element carries a ``role-`` class that neither the theme nor the theme of its scope defines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import used_roles
    >>> g = svg.group(svg.circle(0, 0, 1).as_role("dot"), svg.rect(0, 0, 1, 1).as_role("box"))
    >>> used_roles(svg.themes.get("default"), g)
    ['box', 'dot']
    """
    by_class = {Theme.class_name(role): role for role in theme.roles if role_state(role) is None}
    allowed: dict[int, Scope] = {id(member): scope for scope in scopes for member in scope.members}
    found: set[str] = set()
    for element in root.iter():
        for name in str(element.attributes.get("class", "")).split():
            name = name.removeprefix(prefix)
            if not name.startswith(ROLE_CLASS_PREFIX):
                continue
            if name not in by_class:
                scope = allowed.get(id(element))
                if not strict or scope is not None and scope.owns(name.removeprefix(ROLE_CLASS_PREFIX)
                                                                  .replace("-", ".")):
                    continue
                raise ThemeError(unknown_role_message(theme, element, name))
            found.add(by_class[name])
    return [role for role in theme.roles if role in found or (role_state(role) or ("",))[0] in found]


def _named_paint(theme: Theme, name: str, value: str) -> str:
    """*value* as a ``{palette.x}`` reference when it names a palette color, or the paint of the role it names."""
    text = value.strip()
    if name not in PAINT_PROPERTIES or not text or text.startswith("url(") or "{" in text or is_expression(text):
        return value
    if palette_paint(theme, text) is not None:
        return "{palette." + text + "}"
    try:
        parse_color(text)
    except ValueError:
        pass
    else:
        return value
    paint = theme._style_texts().get(text, {}).get(name)
    return value if paint is None else paint


def themed_properties(theme: Theme, where: str, properties: dict[str, str]) -> dict[str, str]:
    """CSS *properties* with palette names, role names, ``{palette.name}`` references and ``=`` expressions resolved against *theme*.

    A paint property (``fill``, ``stroke``, ...) given a palette color's name takes that color; given a role's
    name it takes the role's paint for that property. Values are checked like a role's; errors start with
    *where*. Properties without references come back unchanged.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import themed_properties
    >>> themed_properties(svg.themes.get("default"), "hover", {"fill": "{palette.accent}"})
    {'fill': '#fbbf24'}
    >>> themed_properties(svg.themes.get("default"), "hover", {"fill": "foreground", "stroke": "outline"})
    {'fill': '#1f2933', 'stroke': '#bcbfc2'}
    """
    properties = {name: _named_paint(theme, name, value) for name, value in properties.items()}
    if not any("{" in value or is_expression(value) for value in properties.values()):
        return properties
    resolved = resolve_role(theme, where, properties, where)
    return {name: value.svg_value() if isinstance(value, Color) else str(value) for name, value in resolved.items()}


def unknown_role_message(theme: Theme, element: Element, name: str) -> str:
    """Why *element*'s class *name* has no role in *theme*, naming the ``as_role`` call and close roles."""
    role = name.removeprefix(ROLE_CLASS_PREFIX).replace("-", ".")
    label = f"<{element.tag} id={element.id!r}>" if element.id else f"<{element.tag}>"
    return (f"{label}.as_role({role!r}): theme {theme.name!r} has no role {role!r}"
            f"{role_hint(role, theme.roles)}")


def check_color_scheme(value: str | None) -> str | None:
    """Return *value* if it is a ``Document.color_scheme`` choice (None included), else raise ValueError suggesting one."""
    from ._constants import COLOR_SCHEMES

    if value is not None and value not in COLOR_SCHEMES:
        raise ValueError(f"color_scheme must be one of {', '.join(map(repr, COLOR_SCHEMES))}, got {value!r}"
                         f"{suggest(str(value), COLOR_SCHEMES)}")
    return value


def role_css(theme: Theme, roles: list[str], prefix: str = "") -> str:
    """The rules of *theme*'s *roles*, each selector after *prefix* (a theme scope's classes).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import role_css
    >>> role_css(svg.themes.get("mono"), ["dot"], ".theme-dark")
    '.theme-dark.role-dot { fill:#000000;stroke:#000000;stroke-width:1px }'
    """
    if not prefix:
        return theme.to_css(roles).to_css()
    from ..attributes.style import StyleSheet

    wanted = set(roles)
    return StyleSheet((prefix + Theme.selector(role), {name: value for name, value in theme._styles[role].items()
                                                       if name not in ROLE_ATTRIBUTES})
                      for role in theme._styles if role in wanted).to_css()


def sheet_css(theme: Theme, roles: list[str], prefix: str = "") -> str:
    """The theme sheet text for *roles*: their rules, then the rules of the dark side that differ.

    The dark rules come three ways: under ``@media (prefers-color-scheme: dark)``, for the viewer's
    setting; behind the classes notebook pages carry in a dark theme (VS Code's ``body.vscode-dark``,
    JupyterLab's ``data-jp-theme-light="false"``), which win whatever the system setting; and the light
    rules again behind the light-theme classes inside the media block, so a light notebook stays light.
    Only roles whose style differs between the two sides are repeated, with the properties that differ.
    Each selector starts with *prefix*, the classes of a theme scope, when one is given.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import sheet_css
    >>> css = sheet_css(svg.themes.get("mono"), ["dot"])
    >>> css.splitlines()[:3]
    ['.role-dot { fill:#000000;stroke:#000000;stroke-width:1px }', '@media (prefers-color-scheme: dark) {', '.role-dot { fill:#b45309;stroke:#99f6e4 }']
    """
    from ..attributes.style import StyleSheet

    css = role_css(theme, roles, prefix)
    dark = theme.side("dark")
    if dark is theme:
        return css
    changed = [role for role in roles if role in dark._styles
               and dark._style_texts()[role] != theme._style_texts()[role]]
    if not changed:
        return css

    def declarations(side: Theme, other: Theme, role: str) -> dict[str, object]:
        mine, theirs = side._style_texts()[role], other._style_texts()[role]
        keep = mine.keys() != theirs.keys()  # a property only one side sets cannot be undone: repeat them all
        return {name: value for name, value in side._styles[role].items()
                if name not in ROLE_ATTRIBUTES and (keep or mine[name] != theirs[name])}

    def rules(side: Theme, other: Theme, hosts: tuple[str, ...]) -> str:
        return StyleSheet(
            (", ".join(f"{host} {prefix}{Theme.selector(role)}" for host in hosts) if hosts
             else prefix + Theme.selector(role),
             declarations(side, other, role))
            for role in changed).to_css()

    return "\n".join([css, f"{DARK_MEDIA} {{", rules(dark, theme, ()), "}", rules(dark, theme, DARK_HOSTS),
                      f"{DARK_MEDIA} {{", rules(theme, dark, LIGHT_HOSTS), "}"])


def page_lengths(text: str, root: Element) -> str:
    """Role CSS *text* with lengths in absolute units (``1mm``, ``2pt``) as user units of the document *root*.

    A physically sized document counts user units in its page unit, so ``1mm`` on an A4 page is ``1px``
    there (one millimeter); elsewhere a length converts at 96 user units per inch. Quoted text, ``px`` and
    relative units (``em``, ``%``) stay as written.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import page_lengths
    >>> page_lengths("stroke-width:0.5mm", svg.Document(size="a4").root)
    'stroke-width:0.5px'
    >>> page_lengths("stroke-width:1in;font-family:'2mm Sans'", svg.Document(100, 100).root)
    "stroke-width:96px;font-family:'2mm Sans'"
    """
    if not any(unit in text for unit in ("pt", "pc", "mm", "cm", "in", "Q")):
        return text
    from ..._internal._page import page_length, page_unit
    from ..units.lengths import Length

    unit = page_unit(root)

    def convert(match: re.Match[str]) -> str:
        if match.group(1) is None:
            return match.group(0)
        length = Length(float(match.group(1)), cast(Any, match.group(2)))
        value = page_length(length, unit) if unit is not None else length.to_user_units()
        return f"{round(float(value), UNIT_DIGITS):g}px"  # type: ignore[arg-type]

    return PAGE_UNIT_RE.sub(convert, text)


@contextmanager
def applied(theme: Theme, root: Element, color_scheme: str | None = None) -> Generator[None, None, None]:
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
    color_scheme : {"auto", "light", "dark"}, optional
        ``"auto"`` writes both sides (see :func:`sheet_css`), ``"light"`` and ``"dark"`` one. Defaults to None,
        the theme as it is.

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
    from ._font_check import check_families
    from ._output import theme_output
    from .scopes import find_scopes, scope_marks, scope_roles, shown_theme

    scopes = find_scopes(theme, color_scheme, root)
    theme, paired = shown_theme(theme, color_scheme)
    roles = used_roles(theme, root, scopes)
    scoped = {id(scope): scope_roles(scope) for scope in scopes}
    existing = root.get_element_by_id(STYLE_ID)
    with theme_output(theme, roles, root, scopes, scoped) as changed:
        if changed:
            roles = used_roles(theme, root, scopes)  # effects and paints bring roles of their own (filter.shadow)
            scoped = {id(scope): scope_roles(scope) for scope in scopes}
        if not roles and existing is None and not scopes:
            yield
            return
        for side, side_roles, both in [(theme, roles, paired)] + [(scope.theme, scoped[id(scope)], scope.paired)
                                                                   for scope in scopes]:
            check_families(side, side_roles)
            if both:
                other = side.side("dark")
                check_families(other, [role for role in side_roles if role in other._styles])
        extra = "\n".join(_scope_css(scope, scoped[id(scope)]) for scope in scopes)
        with _role_attributes(theme, roles, root, scopes), _role_instances(theme, roles, root), \
                scope_marks(scopes), _sheet(theme, roles, root, existing, paired, extra):
            yield


def _scope_css(scope: Scope, roles: list[str]) -> str:
    """The rules of a theme scope: its theme's *roles* behind its classes, its paints under its own ids."""
    css = sheet_css(scope.theme, roles, scope.prefix) if scope.paired else role_css(scope.theme, roles, scope.prefix)
    return css.replace(f"url(#{ROLE_CLASS_PREFIX}", f"url(#{scope.name}-{ROLE_CLASS_PREFIX}")


@contextmanager
def _role_attributes(theme: Theme, roles: list[str], root: Element,
                     scopes: Sequence[Scope] = ()) -> Generator[None, None, None]:
    """Set role geometry (``rx``, ``ry``, ``r``) on elements that carry the role and lack it, for the block.

    An element in a theme scope takes the geometry of its scope's theme for the roles that theme has.
    """
    def geometry(side: Theme, names: Sequence[str]) -> dict[str, dict[str, object]]:
        return {Theme.class_name(role): side.attributes(role) for role in names if role_state(role) is None}

    document = geometry(theme, roles)
    tables: dict[int, dict[str, dict[str, object]]] = {}
    for scope in scopes:
        table = {**document, **geometry(scope.theme, [role for role in scope.theme.roles if role_state(role) is None])}
        tables.update((id(member), table) for member in scope.members)
    added: list[tuple[Element, str]] = []
    if any(document.values()) or any(values for table in tables.values() for values in table.values()):
        for element in root.iter():
            by_class = tables.get(id(element), document)
            for name in str(element.attributes.get("class", "")).split():
                for key, value in by_class.get(name, {}).items():
                    if key not in element.attributes:
                        converted = page_lengths(str(value), root)
                        element.attributes[key] = converted.removesuffix("px") if converted != str(value) else value
                        added.append((element, key))
    try:
        yield
    finally:
        for element, key in added:
            element.attributes.pop(key, None)


@contextmanager
def _role_instances(theme: Theme, roles: list[str], root: Element) -> Generator[None, None, None]:
    """Let a ``<use>`` of a defined element with a role paint it, for the block.

    A role's rule matches the instance too and beats the paint the ``<use>`` passes down. So a role that
    sets only inherited properties moves onto each ``<use>`` (its own presentation attributes into its
    inline style, where they keep priority), and the definition inherits the properties it leaves to the
    role: every copy is themed, and a copy given its own fill draws in it.
    """
    from ..attributes.cascade import INHERITED
    from ..attributes.style import Style
    from ..elements.structure import Use

    sides = [theme] if theme.side("dark") is theme else [theme, theme.side("dark")]
    by_class: dict[str, set[str]] = {}
    for role in roles:
        if role_state(role) is None:
            keys = {key for side in sides for key in side._styles.get(role, {}) if key not in ROLE_ATTRIBUTES}
            if keys <= INHERITED and not any(role in side._effects or role in side._path_effects for side in sides):
                by_class[Theme.class_name(role)] = keys
    saved: dict[int, tuple[Element, dict[str, Any]]] = {}

    def edit(element: Element, classes: list[str], keys: set[str], inherit: bool) -> None:
        saved.setdefault(id(element), (element, dict(element.attributes)))
        style = Style(element.attributes.get("style"))
        for key in sorted(keys):
            if key in style:
                continue
            if inherit:
                if key not in element.attributes:
                    style[key] = "inherit"
            elif key in element.attributes:
                style[key] = element.attributes.pop(key)
        if style:
            element.attributes["style"] = style
        if classes:
            own = str(element.attributes.get("class", "")).split()
            element.attributes["class"] = " ".join(own + [c for c in classes if c not in own])

    if by_class:
        for use in [e for e in root.iter() if isinstance(e, Use)]:
            target = use.referenced()
            if target is None or target.parent is None or target.parent.tag != "defs":
                continue
            classes = [c for c in str(target.attributes.get("class", "")).split() if c in by_class]
            if not classes:
                continue
            keys = set().union(*(by_class[c] for c in classes))
            if id(target) not in saved:
                edit(target, [], keys, inherit=True)
            edit(use, classes, keys, inherit=False)
    try:
        yield
    finally:
        for element, attributes in saved.values():
            element.attributes.clear()
            element.attributes.update(attributes)


@contextmanager
def _sheet(theme: Theme, roles: list[str], root: Element, existing: Element | None,
           paired: bool, scoped: str = "") -> Generator[None, None, None]:
    """Hold the role style sheet in *root* for the block; *paired* adds the dark side's rules, *scoped* the rules
    of theme scopes after a marker.

    The sheet holds *theme*'s name for the block, which a file with component data writes on it.
    """
    from ..elements.structure import StyleTag, Title
    from .scopes import SCOPE_MARKER

    css = sheet_css(theme, roles) if paired else theme.to_css(roles).to_css()
    if scoped:
        css = "\n".join(part for part in (css, SCOPE_MARKER, scoped) if part)
    css = page_lengths(css, root)
    if isinstance(existing, StyleTag):
        saved, named = existing.css, existing.attributes.pop(SHEET_THEME_KEY, None)
        existing.css = css
        existing.__dict__[SHEET_THEME_KEY] = theme.name
        try:
            yield
        finally:
            existing.css = saved
            existing.__dict__.pop(SHEET_THEME_KEY, None)
            if named is not None:
                existing.attributes[SHEET_THEME_KEY] = named
        return
    first = next(iter(root.children), None)
    sheet = root.insert(1 if isinstance(first, Title) else 0, StyleTag(css, id=STYLE_ID))
    sheet.__dict__[SHEET_THEME_KEY] = theme.name
    try:
        yield
    finally:
        root.remove(sheet)


def sheet_families(name: str | None) -> list[Theme]:
    """The themes reading a theme sheet written by a theme named *name* tries, in order.

    Those named *name* come first: the current theme (:meth:`Theme.current`), then the registered theme. Then the
    current theme and every registered theme.

    Parameters
    ----------
    name : str or None
        The name the sheet carries, or None for a sheet without one.

    Returns
    -------
    list of Theme
        The themes, either side of each counting.

    Examples
    --------
    >>> from svgwriter.model.theme.sheet import sheet_families
    >>> [theme.name for theme in sheet_families("paper")[:2]]
    ['paper', 'default']
    """
    current = Theme.current()
    named = [] if name is None else [theme for theme in (current, THEMES.find(name)) if theme is not None
                                     and theme.name == name]
    return [*named, current, *(themes.get(entry) for entry in themes.list())]


def sheet_theme(root: Element) -> Theme | None:
    """The theme that wrote the theme sheet of a parsed tree, so reopening a file keeps its look.

    A file with component data names the theme that wrote its sheet; a theme of that name, the current one
    (:meth:`Theme.current`) or else the registered one, either side, is found first when it writes exactly that
    sheet, so a theme that differs from another only in its sizes is found too. Else the current theme, then the
    first registered theme that does; otherwise the current theme with the sheet's role styles, named as the sheet
    names it (``"document"`` when it does not). A notebook output's sheet counts as well, its ids and classes read
    without the output's prefix. The roles writing gives plain content (``ink``, ``lettering``) count as used when
    the sheet has them, since a component rebuilt on opening draws its plain text without them. A file with
    component data and no sheet names its theme when that is not the default one, and the registered theme of
    that name is found then.

    Parameters
    ----------
    root : Element
        The root ``<svg>``.

    Returns
    -------
    Theme or None
        The theme, or None when the tree has no theme sheet and names no registered theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import sheet_theme
    >>> doc = svg.Document(10, 10, color_scheme="dark")
    >>> _ = doc.circle(5, 5, 2).as_role("dot")
    >>> sheet_theme(svg.io.parse(doc.to_string())).label
    'Default Dark'
    >>> sheet_theme(svg.Svg()) is None
    True
    """
    from ..attributes.rules import parse_css
    from ..elements.structure import StyleTag

    sheet, scope = None, ""
    for element in root.iter():
        name = str(element.attributes.get("id", "")) if isinstance(element, StyleTag) else ""
        scoped = NOTEBOOK_SCOPE_RE.match(name)
        if name == STYLE_ID or scoped is not None and name[scoped.end():] == STYLE_ID:
            sheet, scope = element, "" if scoped is None else scoped.group()
            break
    if sheet is None:
        named = root.__dict__.get(FILE_THEME_KEY)
        return None if named is None else THEMES.find(named)
    css = sheet.css.replace(scope, "") if scope else sheet.css
    named = sheet.attributes.get(SHEET_THEME_KEY)
    plain = {role for role in PLAIN_ROLES if f"{Theme.selector(role)} {{" in css}
    for family in sheet_families(None if named is None else str(named)):
        for theme in (family, family.side("light" if family.is_dark else "dark")):
            found = plain.union(used_roles(theme, root, strict=False, prefix=scope))
            roles = [role for role in theme.roles if role in found]
            if css in (theme.to_css(roles).to_css(), sheet_css(theme, roles)):
                return theme
    prefix = "." + ROLE_CLASS_PREFIX
    roles = {rule.selector.removeprefix(prefix).replace("-", ".").replace(":", "."):
             {key: value for key, value, _ in rule.declarations}
             for rule in parse_css(css) if rule.selector.startswith(prefix)}
    return Theme.current().replace(name=SHEET_THEME_NAME if named is None else str(named), roles=roles)


def file_theme_name(root: Element) -> str | None:
    """The theme name a file with component data and no theme sheet records, so it reopens in that theme.

    Parameters
    ----------
    root : Element
        The root ``<svg>`` being written.

    Returns
    -------
    str or None
        The document theme's name, or None for the default theme or a tree in no document.

    See Also
    --------
    sheet_theme : Finds the recorded theme again when the file is read.

    Examples
    --------
    >>> import svgwriter as svg
    >>> file_theme_name(svg.Document(theme="sketch").root)
    'sketch'
    >>> file_theme_name(svg.Document().root) is None
    True
    """
    theme = document_theme(root)
    return None if theme is None or theme.name == DEFAULT_THEME else theme.name


def reshaped_classes(theme: Theme | None) -> frozenset[str]:
    """The role classes whose shapes *theme* redraws with a path effect as it writes, on either side.

    Parameters
    ----------
    theme : Theme or None
        The theme, or None for none.

    Returns
    -------
    frozenset of str
        The classes, such as ``"role-card"``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import reshaped_classes
    >>> "role-card" in reshaped_classes(svg.themes.get("sketch")), reshaped_classes(svg.themes.get("default"))
    (True, frozenset())
    """
    if theme is None:
        return frozenset()
    sides = {id(side): side for side in (theme, theme.side("light"), theme.side("dark"))}.values()
    return frozenset(Theme.class_name(role) for side in sides for role in side._path_effects)


def release_role_filters(root: Element) -> None:
    """Take off the role-effect filters a themed file was written with, so the document theme applies them afresh.

    Output gives role elements their role's filter as a ``filter`` attribute, while an element's own filter
    lives in its inline ``style``; so in a file with a theme sheet, a role element's ``filter`` attribute is the
    theme's. Removing it (and every ``<filter>`` nothing uses any more) lets a theme change swap or drop the
    effect, and keeps layouts measuring what they measured before the file was written.

    Parameters
    ----------
    root : Element
        The root ``<svg>`` of a parsed file; files without a theme sheet are left alone.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.sheet import release_role_filters
    >>> doc = svg.Document(60, 40, theme="paper", color_scheme="dark")
    >>> _ = doc.text("Hi", x=5, y=30).as_role("title")
    >>> root = svg.io.parse(doc.to_string())
    >>> release_role_filters(root)
    >>> root.find(svg.Text).get("filter") is None, root.find(svg.Filter) is None
    (True, True)
    """
    if root.get_element_by_id(STYLE_ID) is None:
        return
    for element in root.iter():
        classes = str(element.attributes.get("class", "")).split()
        match = _URL_RE.fullmatch(str(element.attributes.get("filter", "")))
        if match and any(name.startswith(ROLE_CLASS_PREFIX) for name in classes):
            del element.attributes["filter"]
    released = {str(element.id) for element in root.iter() if element.tag == "filter" and element.id}
    for name in released:
        reference = f"#{name}"
        if any(reference in str(value) for element in root.iter() for value in element.attributes.values()):
            continue
        definition = root.get_element_by_id(name)
        if definition is not None and definition.parent is not None:
            definition.parent.remove(definition)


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
        for rule in parse_css(theme.to_css().to_css()):
            cached.setdefault(rule.selector.removeprefix("."), []).append(rule)
        object.__setattr__(theme, "_class_rules", cached)
    return cached


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
