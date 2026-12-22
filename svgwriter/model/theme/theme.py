"""
``Theme``: an immutable palette, fonts and role styles; the theme in effect; the registry of named themes.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from contextvars import ContextVar, Token
from dataclasses import dataclass
from types import MappingProxyType, TracebackType
from typing import TYPE_CHECKING, Any, Final

from ..._internal._constants import ROLE_CLASS_PREFIX
from ..._internal._generation import bump
from ..._internal._pictured import Pictured
from ..._internal._registry import Catalog, Registry
from ...errors import ThemeError
from ..attributes.style import Style, StyleSheet
from ._constants import (
    DARK_KEYS,
    DEFAULT_THEME,
    DOCUMENT_THEME_KEY,
    EFFECT_KEY,
    MOTION_DEFAULTS,
    PATH_EFFECT_KEY,
    ROLE_ATTRIBUTES,
    ROLE_STATES,
)
from ._files import ThemeFiles
from ._motion import check_motion, motion_defaults, motion_of
from ._recipes import note_theme_read, remember_definition, remember_effect, remember_redraw, theme_probe
from ._resolve import PAINTS, check_role_name, flatten_roles, resolve_role, role_source
from ._roles import DERIVED_PALETTE, STANDARD_ROLES
from ._validate import suggest
from .fonts import Fonts
from .palette import Palette

if TYPE_CHECKING:
    from ...types import PaletteSource, RoleSource, StyleLike
    from ..elements.core import Element
    from ._specs import RoleEffect, RolePaint, RolePathEffect

__all__ = ["THEMES", "themes", "ResolvedRole", "Theme", "active_theme", "check_roles", "motion_defaults", "motion_of", "remember_definition",
           "note_theme_read", "remember_effect", "remember_redraw", "role_state", "set_document_theme", "theme_probe"]


def _builtin_themes() -> None:
    from ._builtin import register_builtins

    register_builtins()


THEMES: Final[Registry[Theme]] = Registry("theme", _builtin_themes)
"""The theme registry, ``svg.registry.theme``: ``register(theme)``, ``list()``, ``get(name)``, ``unregister(name)``."""
themes: Final[Catalog[Theme]] = Catalog(THEMES)
"""Every theme by name, built-in and registered: ``list()``, ``get(name)`` or ``svg.themes.dark``."""
_NONE: Final = "none"
_ACTIVE: ContextVar[Theme | None] = ContextVar("svgwriter_theme", default=None)
_TOKENS: ContextVar[tuple[Token[Theme | None], ...]] = ContextVar("svgwriter_theme_tokens", default=())


def active_theme() -> Theme | None:
    """The theme a ``with theme:`` block made active here, or None outside any.

    Returns
    -------
    Theme or None
        The innermost active theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme.theme import active_theme
    >>> with svg.themes.dark as dark:
    ...     active_theme() is dark
    True
    """
    return _ACTIVE.get()


def role_state(role: str) -> tuple[str, str] | None:
    """``(parent, state)`` for a state role such as ``"button.hover"``, else None."""
    parent, _, state = role.rpartition(".")
    return (parent, state) if parent and state in ROLE_STATES else None


def _check_state(name: str, roles: Mapping[str, object], specials: dict[str, Any]) -> None:
    state = role_state(name)
    if state is None:
        return
    parent, kind = state
    if parent not in roles:
        raise ThemeError(f"roles.{name}: {kind!r} is a state of role {parent!r}, which the theme lacks"
                         f"{suggest(parent, [r for r in roles if role_state(r) is None])}")
    for key in (EFFECT_KEY, PATH_EFFECT_KEY):
        if specials.get(key) is not None:
            raise ThemeError(f"roles.{name}.{key}: a {kind} state cannot add an effect; set it on {parent!r}")


def role_chain(role: str, roles: Mapping[str, object]) -> tuple[str, ...]:
    """The roles *role* inherits from, outermost first and *role* last: each dotted prefix the theme has.

    A state role (``button.hover``) is its own chain: CSS applies it over its parent's rule.
    """
    if role_state(role) is not None:
        return (role,)
    parts = role.split(".")
    found = (".".join(parts[:end]) for end in range(1, len(parts)))
    return (*(name for name in found if name in roles and role_state(name) is None), role)


@dataclass(frozen=True)
class ResolvedRole(Pictured):
    """A role's style after inheritance, with the role each value came from (:meth:`Theme.resolve`).

    Attributes
    ----------
    role : str
        The role name.
    style : Style
        The resolved style, as :meth:`Theme.style` gives it.
    origins : mapping of str to str
        Each property (``effect`` and ``path-effect`` included) to the role that set it.
    chain : tuple of str
        The roles merged, outermost first and *role* last.

    Examples
    --------
    >>> import svgwriter as svg
    >>> theme = svg.themes.get("light").replace(roles={"badge": {"stroke": "red", "icon": {"fill": "blue"}}})
    >>> found = theme.resolve("badge.icon")
    >>> found.chain, dict(found.origins)
    (('badge', 'badge.icon'), {'stroke': 'badge', 'fill': 'badge.icon'})
    """

    role: str
    style: Style
    origins: Mapping[str, str]
    chain: tuple[str, ...]

    def __svgwriter__(self) -> Any:
        """A sample in the merged style, the chain and a table of each property, its value and its role (notebook display)."""
        from ..._internal._previews import resolved_role_picture

        return resolved_role_picture(self)


def _merged_role(base: Callable[[Theme], StyleLike], properties: Mapping[str, Any]) -> Callable[[Theme], Style]:
    """A function role: what *base* returns for the theme, with *properties* merged over it."""
    extra = Style(properties)

    def merged(theme: Theme) -> Style:
        return Style({**Style(base(theme)), **extra})

    return merged


class Theme(ThemeFiles, Pictured):
    """Colors, fonts and the styles of named roles, applied to documents as CSS classes.

    Parameters
    ----------
    name : str
        A short name, used by :meth:`get` once registered and written to theme files.
    palette : Palette or mapping
        Color roles (see :class:`Palette`). ``border``, ``muted`` and ``shadow`` are derived from
        ``foreground`` and ``background``, and ``on_primary`` from ``primary``, unless given.
    fonts : Fonts, optional
        Families, sizes and weights. Defaults to ``Fonts()``.
    roles : mapping of str to style or callable, optional
        Extra or replaced role styles, merged over the standard roles. Each is a mapping of CSS
        properties (values may be literals, ``"{palette.name}"``/``"{fonts.sizes.name}"``
        references, expressions such as ``"={fonts.sizes.text} * 1.5"`` or functions of the theme) or a
        function of the theme returning one. A role may also name an ``effect`` (``"drop_shadow"`` or
        ``{"name": "drop_shadow", "blur": 4}``) applied to its elements when a document is written, a
        ``path_effect`` (``"roughen"`` or ``{"name": "roughen", "deviation": 2}``) that redraws its shapes, and
        paint ``fill`` or ``stroke`` with a gradient or pattern (``{"gradient": "theme", "angle": 90}`` or a
        paint element). A role named ``<role>.hover``, ``.active`` or ``.focus`` styles ``<role>`` in that
        state. Roles may nest: in ``{"arrow": {"stroke": "red", "head": {"fill": "red"}}}`` a key whose
        value is a mapping is a child role (``arrow.head``), other keys are style. A dotted role inherits
        the style of each parent the theme has, nearest last (``arrow.head`` gets ``arrow``'s style, then
        its own). Defaults to None.
    motion : mapping, optional
        Animation defaults: ``duration`` and ``stagger`` in seconds and an ``easing`` name, used by
        ``element.animate`` presets when the caller gives none. Defaults to None (1 s, linear, 0.2 s).
    dark : Theme or str or mapping, optional
        A dark theme to pair with (see :attr:`dark`): a theme, a registered name, or changes
        (``palette``, ``fonts``, ``roles``, ``motion``) over this theme. Defaults to None (no pairing).

    Raises
    ------
    ThemeError
        If a role name is invalid, anything cannot be resolved, or a role value is unsafe CSS, an
        invalid color, an unknown property or a non-CSS filter.

    See Also
    --------
    svgwriter.Document : Takes ``theme=``; elements opt in with ``as_role``.

    Notes
    -----
    A theme never changes. :meth:`replace` builds variants, and ``with theme:`` makes it the default
    for documents created in the block (a context variable, so threads and tasks stay separate).
    Outside any block the default is the registered ``"light"`` theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dark = svg.themes.get("dark")
    >>> dark.style("box")["fill"].hex
    '#1f2937'
    >>> brand = dark.replace(name="brand", palette={"primary": "#ff6600"})
    >>> brand.style("shape")["fill"].hex
    '#ff6600'
    >>> with brand:
    ...     svg.Document(10, 10).theme.name
    'brand'
    """

    __slots__ = ("_class_rules", "_dark", "_dark_source", "_document", "_effects", "_extends", "_extends_theme", "_fonts", "_motion", "_name", "_origins", "_paints",
                 "_palette", "_path_effects", "_roles", "_styles")

    def __svgwriter__(self) -> Any:
        """A swatch sheet: palette chips and a sample of each role, on the theme background (``doc.add(theme)``, notebook display)."""
        from ..._internal._previews import theme_picture

        return theme_picture(self)

    def __init__(self, name: str, palette: Palette | Mapping[str, PaletteSource], fonts: Fonts | None = None,
                 roles: Mapping[str, RoleSource] | None = None, motion: Mapping[str, Any] | None = None,
                 dark: Theme | str | Mapping[str, Any] | None = None) -> None:
        sources = palette.sources if isinstance(palette, Palette) else palette
        object.__setattr__(self, "_name", str(name))
        object.__setattr__(self, "_palette", Palette({**DERIVED_PALETTE, **sources}))
        object.__setattr__(self, "_fonts", fonts if fonts is not None else Fonts())
        object.__setattr__(self, "_motion", MappingProxyType({**MOTION_DEFAULTS, **check_motion(motion or {})}))
        # Roles resolve once here, inheritance included; a theme never changes, so lookups need no invalidation.
        merged = {check_role_name(k): v for k, v in {**STANDARD_ROLES, **flatten_roles(roles or {})}.items()}
        object.__setattr__(self, "_roles", MappingProxyType(merged))
        styles: dict[str, Style] = {}
        effects: dict[str, RoleEffect] = {}
        path_effects: dict[str, RolePathEffect] = {}
        paints: dict[str, dict[str, RolePaint]] = {}
        origins: dict[str, dict[str, str]] = {}
        for role, source in merged.items():
            specials: dict[str, Any] = {}
            chain = role_chain(role, merged)
            if len(chain) > 1:
                flat: dict[str, object] = {}
                found: dict[str, str] = {}
                for link in chain:
                    for prop, raw in role_source(self, f"roles.{link}", merged[link]).items():
                        flat[prop] = raw
                        found[prop] = link
                source = flat
                origins[role] = found
            styles[role] = resolve_role(self, role, source, specials=specials)
            _check_state(role, merged, specials)
            if specials.get(EFFECT_KEY) is not None:
                if "filter" in styles[role]:
                    raise ThemeError(f"roles.{role}: set either 'filter' or 'effect', not both")
                effects[role] = specials[EFFECT_KEY]
            if specials.get(PATH_EFFECT_KEY) is not None:
                path_effects[role] = specials[PATH_EFFECT_KEY]
            if PAINTS in specials:
                paints[role] = specials[PAINTS]
        object.__setattr__(self, "_styles", styles)
        object.__setattr__(self, "_effects", effects)
        object.__setattr__(self, "_path_effects", path_effects)
        object.__setattr__(self, "_paints", paints)
        object.__setattr__(self, "_origins", origins)
        object.__setattr__(self, "_extends", None)
        object.__setattr__(self, "_extends_theme", None)
        object.__setattr__(self, "_document", None)
        object.__setattr__(self, "_class_rules", None)
        object.__setattr__(self, "_dark_source", dark)
        object.__setattr__(self, "_dark", None)
        object.__setattr__(self, "_dark", self._dark_variant(dark))

    def _dark_variant(self, dark: Theme | str | Mapping[str, Any] | None) -> Theme | None:
        """The dark theme *dark* names: a theme, a registered name, or changes over this theme."""
        if dark is None:
            return None
        if isinstance(dark, str):
            try:
                found = themes.get(dark)
            except KeyError:
                raise ThemeError(f"dark: unknown theme {dark!r}{suggest(dark, themes.list())}") from None
        elif isinstance(dark, Theme):
            found = dark
        elif isinstance(dark, Mapping):
            unknown = sorted(set(dark) - set(DARK_KEYS))
            if unknown:
                raise ThemeError(f"dark: unknown key {unknown[0]!r}{suggest(unknown[0], DARK_KEYS)}; a dark table "
                                 f"changes the {', '.join(DARK_KEYS)} of the light theme")
            found = self.replace(dark=_NONE, **dark)
        else:
            raise ThemeError(f"dark: expected a theme, a theme name or a table of changes, got {dark!r}")
        if found._dark is not None:
            raise ThemeError(f"dark: theme {found.name!r} is paired with a dark theme of its own; pair a plain theme")
        return found

    def _from_file(self, extends: str | tuple[str, ...] | None, document: str | None, base: Theme | None = None) -> Theme:
        object.__setattr__(self, "_extends", extends)
        object.__setattr__(self, "_extends_theme", base)
        object.__setattr__(self, "_document", document)
        return self

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Theme is immutable; use replace()")

    @property
    def name(self) -> str:
        """The theme's name."""
        return self._name

    @property
    def palette(self) -> Palette:
        """The resolved color roles."""
        return self._palette

    @property
    def fonts(self) -> Fonts:
        """Font families, sizes and weights."""
        return self._fonts

    @property
    def extends(self) -> str | tuple[str, ...] | None:
        """The registered theme (or, for a theme read from a file, the theme file) this one is a variant of, or None;
        files write it as ``extends``. A file that lists several gives a tuple, in the order they apply.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("dark").replace(name="night").extends
        'dark'
        >>> svg.themes.get("dark").extends is None
        True
        """
        return self._extends

    @property
    def roles(self) -> Mapping[str, RoleSource]:
        """Every role's source, standard roles included, as given."""
        return self._roles

    @property
    def motion(self) -> Mapping[str, Any]:
        """Animation defaults: ``duration`` and ``stagger`` (seconds) and ``easing`` (a name).

        ``element.animate`` presets use them when the caller gives no ``duration`` or ``ease``, and
        :meth:`Motion.stagger <svgwriter.types.Motion.stagger>` when it gives no step; the theme is the element's
        document theme, else :meth:`current`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dict(svg.themes.get("light").motion)
        {'duration': 1.0, 'easing': 'linear', 'stagger': 0.2}
        >>> calm = svg.themes.get("light").replace(motion={"duration": 0.4, "easing": "ease-out"})
        >>> doc = svg.Document(10, 10, theme=calm)
        >>> doc.circle(5, 5, 2).animate.fade_in().element.children[0].get("dur")
        '0.4s'
        """
        return self._motion

    @property
    def dark(self) -> Theme | None:
        """The dark theme this one is paired with, or None.

        A paired theme writes the dark theme's role styles under ``@media (prefers-color-scheme: dark)`` in
        SVG and HTML, so the drawing follows the viewer's setting (and the notebook's own theme in VS Code
        and JupyterLab). Formats with one look (PNG, PDF, Office, ...) use the light side unless
        :attr:`Document.color_scheme <svgwriter.Document.color_scheme>` picks ``"dark"``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> paired = svg.themes.get("light").replace(dark="dark")
        >>> paired.dark.name, svg.themes.get("light").dark is None
        ('dark', True)
        >>> night = {"palette": {"background": "#2b2620", "foreground": "#f3ecdf"}}
        >>> svg.themes.get("paper").replace(dark=night).dark.palette.background.hex
        '#2b2620'
        """
        return self._dark

    def side(self, scheme: str) -> Theme:
        """The theme that shows this one in the light or dark *scheme*.

        The dark side is the paired :attr:`dark` theme, else this theme when its background is already dark;
        the light side is this theme when it is paired (a pair's own theme is its light side) or light. A theme
        that is not that side takes its counterpart: the built-in theme that belongs with it (``light`` and
        ``dark``, ``paper`` and ``noir``, ``alucard`` and ``dracula``, ``one-light`` and ``one-dark``), found
        through what it extends, else ``dark`` or ``light``. Pair a theme with ``dark=`` to choose its dark side.

        Parameters
        ----------
        scheme : {"light", "dark"}
            The side wanted.

        Returns
        -------
        Theme
            The theme for that side.

        Raises
        ------
        ValueError
            If *scheme* is neither ``"light"`` nor ``"dark"``.

        See Also
        --------
        svgwriter.Element.color_scheme : Shows a part of a drawing in one side.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("light").side("dark").name, svg.themes.get("dracula").side("light").name
        ('dark', 'alucard')
        >>> brand = svg.themes.get("paper").replace(name="brand")
        >>> brand.side("light") is brand, brand.side("dark").name
        (True, 'noir')
        >>> duo = svg.themes.get("light").replace(dark="dracula")
        >>> duo.side("dark").name
        'dracula'
        """
        from ._constants import SCHEME_COUNTERPARTS, SCHEME_DEFAULTS

        if scheme not in SCHEME_DEFAULTS:
            raise ValueError(f"a theme's side is 'light' or 'dark', got {scheme!r}{suggest(str(scheme), SCHEME_DEFAULTS)}")
        if scheme == "dark" and self._dark is not None:
            return self._dark
        if self._dark is not None or self.is_dark == (scheme == "dark"):
            return self
        extends = self._extends
        names = [self._name, *((extends,) if isinstance(extends, str) else extends or ())]
        for name in names:
            other = SCHEME_COUNTERPARTS.get(name)
            if other is not None:
                found = themes.get(other)
                if found.is_dark == (scheme == "dark"):
                    return found
        return themes.get(SCHEME_DEFAULTS[scheme])

    @property
    def is_dark(self) -> bool:
        """Whether the background is dark: light text on a dark ground.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("noir").is_dark, svg.themes.get("paper").is_dark
        (True, False)
        """
        return bool(self._palette.background.is_dark)

    def svg_value(self, precision: int | None = None) -> str:
        """The theme's name, as an element's ``theme`` writes it into the file; *precision* is not used.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("dark").svg_value()
        'dark'
        """
        return self._name

    def __copy__(self) -> Theme:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Theme:
        return self

    def effect(self, role: str) -> Mapping[str, object] | None:
        """The effect *role* applies to its elements when a document is written, or None.

        Parameters
        ----------
        role : str
            The role name.

        Returns
        -------
        mapping or None
            ``name`` (a registered effect or filter) and its options.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Examples
        --------
        >>> import svgwriter as svg
        >>> soft = svg.themes.get("light").replace(roles={"box": {"effect": {"name": "drop_shadow", "blur": 3}}})
        >>> dict(soft.effect("box")), soft.effect("line")
        ({'name': 'drop_shadow', 'blur': 3}, None)
        """
        self.style(role)
        found = self._effects.get(role)
        return None if found is None else MappingProxyType({"name": found.name, **found.options})

    def path_effect(self, role: str) -> Mapping[str, object] | None:
        """The path effect that reshapes *role*'s shapes when a document is written, or None.

        Parameters
        ----------
        role : str
            The role name.

        Returns
        -------
        mapping or None
            ``name`` (a registered path effect, see ``svg.registry.path_effect``) and its options.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dict(svg.themes.get("sketch").path_effect("box"))
        {'name': 'roughen', 'segment': 8, 'deviation': 1.0}
        >>> svg.themes.get("light").path_effect("box") is None
        True
        """
        self.style(role)
        found = self._path_effects.get(role)
        return None if found is None else MappingProxyType({"name": found.name, **found.options})

    def style(self, role: str) -> Style:
        """The resolved style of *role* (a copy).

        Parameters
        ----------
        role : str
            The role name, such as ``"box"`` or ``"arrow.head"``.

        Returns
        -------
        Style
            CSS declarations with colors resolved.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.themes.get("light").style("line"))
        'fill:none;stroke:#0f766e;stroke-width:2px'
        """
        if role not in self._styles:
            raise ThemeError(f"theme {self._name!r} has no role {role!r}{suggest(role, self._styles)}")
        return Style(self._styles[role])

    def resolve(self, role: str) -> ResolvedRole:
        """*role*'s style after inheritance and the role each value came from, for finding where a value is set.

        Parameters
        ----------
        role : str
            The role name, such as ``"arrow.head"``.

        Returns
        -------
        ResolvedRole
            The style, each property's source role and the chain of roles merged.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Notes
        -----
        A dotted role inherits from each dotted prefix the theme has as a role, outermost first, so
        the nearest value wins. State roles (``.hover``, ``.active``, ``.focus``) do not inherit: CSS
        applies them over their parent's rule.

        Examples
        --------
        >>> import svgwriter as svg
        >>> man = svg.themes.get("light").replace(roles={
        ...     "man": {"stroke": "black", "stroke-width": 2, "head": {"fill": "tan", "smile": {"stroke": "red"}}}})
        >>> found = man.resolve("man.head.smile")
        >>> str(found.style)
        'stroke:red;stroke-width:2px;fill:tan'
        >>> dict(found.origins)
        {'stroke': 'man.head.smile', 'stroke-width': 'man', 'fill': 'man.head'}
        """
        style = self.style(role)
        origins = self._origins.get(role)
        if origins is None:
            origins = dict.fromkeys(role_source(self, f"roles.{role}", self._roles[role]), role)
            self._origins[role] = origins
        return ResolvedRole(role, style, MappingProxyType(dict(origins)), role_chain(role, self._roles))

    @staticmethod
    def class_name(role: str) -> str:
        """The CSS class that marks elements of *role*: ``role-`` plus the name with dots as dashes.

        Parameters
        ----------
        role : str
            The role name.

        Returns
        -------
        str
            The class name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Theme.class_name("arrow.head")
        'role-arrow-head'
        """
        state = role_state(check_role_name(role))
        if state is not None:
            raise ThemeError(f"{role!r} is the {state[1]} state of role {state[0]!r}: mark elements with "
                             f"as_role({state[0]!r}) and the theme styles them in that state")
        return ROLE_CLASS_PREFIX + role.replace(".", "-")

    @staticmethod
    def selector(role: str) -> str:
        """The CSS selector of *role*'s rule: ``.role-box``, or ``.role-button:hover`` for a state role.

        Parameters
        ----------
        role : str
            The role name.

        Returns
        -------
        str
            The selector.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Theme.selector("box"), svg.Theme.selector("button.hover")
        ('.role-box', '.role-button:hover')
        """
        state = role_state(check_role_name(role))
        if state is None:
            return "." + Theme.class_name(role)
        return f".{Theme.class_name(state[0])}:{state[1]}"

    def to_css(self, roles: Iterable[str] | None = None) -> StyleSheet:
        """A style sheet with one ``.role-<name>`` rule per role.

        Parameters
        ----------
        roles : iterable of str, optional
            The roles to include, in theme order. Defaults to None, which includes every role.

        Returns
        -------
        StyleSheet
            The rules.

        Raises
        ------
        ThemeError
            If a requested role is not in the theme.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("mono").to_css(["dot"]).to_css()
        '.role-dot { fill:#000000;stroke:#000000;stroke-width:1px }'
        """
        wanted = set(self._styles) if roles is None else set(roles)
        missing = sorted(wanted - set(self._styles))
        if missing:
            hint = suggest(missing[0], self._styles) if len(missing) == 1 else ""
            raise ThemeError(f"theme {self._name!r} has no role {', '.join(map(repr, missing))}{hint}")
        return StyleSheet((self.selector(k), {p: x for p, x in v.items() if p not in ROLE_ATTRIBUTES})
                          for k, v in self._styles.items() if k in wanted)

    def attributes(self, role: str) -> dict[str, object]:
        """The geometry a role sets as attributes (``rx``, ``ry``, ``r``); SVG 1.1 CSS cannot style them.

        Parameters
        ----------
        role : str
            The role name.

        Returns
        -------
        dict of str to object
            Attribute names and values; empty when the role sets no geometry.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("light").replace(roles={"card": {"rx": "6"}}).attributes("card")
        {'rx': '6'}
        """
        return {name: value for name, value in self.style(role).items() if name in ROLE_ATTRIBUTES}

    def replace(self, *, name: str | None = None, palette: Mapping[str, PaletteSource] | None = None,
                fonts: Fonts | Mapping[str, Any] | None = None, roles: Mapping[str, RoleSource] | None = None,
                motion: Mapping[str, Any] | None = None, dark: Theme | str | Mapping[str, Any] | None = None) -> Theme:
        """A variant: palette entries, font values and role properties merge into this theme's.

        A variant of a registered theme extends it; a variant of anything else keeps what that
        theme extends and the file it was read from, so :meth:`save` writes only what changed.

        Parameters
        ----------
        name : str, optional
            The variant's name. Defaults to None, which keeps this name.
        palette : mapping, optional
            Palette sources to replace or add; derived roles follow. Defaults to None.
        fonts : Fonts or mapping, optional
            A whole :class:`Fonts`, or keywords of :meth:`Fonts.replace`. Defaults to None.
        roles : mapping, optional
            Role sources, flat or nested (see :class:`Theme`); a mapping merges property by property into the existing role (over what
            a function role returns), a function replaces it. ``"effect": "none"`` drops an effect.
            Defaults to None.
        motion : mapping, optional
            ``duration``, ``easing`` or ``stagger`` entries to replace. Defaults to None.
        dark : Theme or str or mapping, optional
            Pair the variant with a dark theme (see :attr:`dark`): a theme, a registered name, or changes
            (``palette``, ``fonts``, ``roles``, ``motion``) over the variant itself. ``"none"`` drops the
            pairing. Defaults to None, which keeps this theme's pairing; changes given as a mapping apply over the
            variant, so they follow its new palette.

        Returns
        -------
        Theme
            The new theme.

        Examples
        --------
        >>> import svgwriter as svg
        >>> light = svg.themes.get("light")
        >>> bold = light.replace(roles={"line": {"stroke-width": 4}}, fonts={"sizes": {"text": 16}})
        >>> str(bold.style("line")), bold.fonts.sizes["text"]
        ('fill:none;stroke:#0f766e;stroke-width:4px', 16)
        """
        merged = dict(self._roles)
        for role, source in flatten_roles(roles or {}).items():
            base = merged.get(role)
            if isinstance(source, Mapping) and isinstance(base, Mapping):
                merged[role] = {**Style(base), **Style(source)}
            elif isinstance(source, Mapping) and callable(base):
                merged[role] = _merged_role(base, source)
            else:
                merged[role] = source
        if isinstance(fonts, Mapping):
            fonts = self._fonts.replace(**fonts)
        if dark is None:
            dark = self._dark_source
        variant = Theme(name if name is not None else self._name, self._palette.replace(**(palette or {})),
                        fonts if fonts is not None else self._fonts, merged, {**self._motion, **(motion or {})},
                        None if isinstance(dark, str) and dark == _NONE else dark)
        if THEMES.find(self._name, plugins=False) is self:
            return variant._from_file(self._name, None)
        return variant._from_file(self._extends, self._document, self._extends_theme)

    @staticmethod
    def current() -> Theme:
        """The theme in effect: the innermost ``with theme:`` block, else ``"light"``.

        Returns
        -------
        Theme
            The theme new documents use.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Theme.current().name
        'light'
        >>> with svg.themes.get("dark"):
        ...     svg.Theme.current().name
        'dark'
        """
        note_theme_read()
        active = _ACTIVE.get()
        return active if active is not None else themes.get(DEFAULT_THEME)

    @staticmethod
    def of(theme: Theme | str | None) -> Theme:
        """A theme from a theme, a registered name, or None for :meth:`current`.

        Parameters
        ----------
        theme : Theme or str or None
            What to resolve.

        Returns
        -------
        Theme
            The theme.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Theme.of("dark") is svg.themes.get("dark"), svg.Theme.of(None).name
        (True, 'light')
        """
        if theme is None:
            return Theme.current()
        if isinstance(theme, str):
            return themes.get(theme)
        if not isinstance(theme, Theme):
            raise TypeError(f"expected a Theme or a theme name, got {type(theme).__name__}")
        return theme

    def __enter__(self) -> Theme:
        _TOKENS.set((*_TOKENS.get(), _ACTIVE.set(self)))
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        tokens = _TOKENS.get()
        if not tokens or _ACTIVE.get() is not self:
            inner = _ACTIVE.get()
            raise ThemeError(f"leaving theme {self._name!r} out of order: "
                             + (f"the innermost active theme is {inner._name!r}; leave it first" if tokens and inner
                                else "it is not active"))
        *rest, token = tokens
        _TOKENS.set(tuple(rest))
        _ACTIVE.reset(token)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Theme):
            return NotImplemented
        return (self._name, self._palette, self._fonts.to_dict(), self._style_texts(), dict(self._motion),
                self._effects, self._path_effects, self._paints) == (
            other._name, other._palette, other._fonts.to_dict(), other._style_texts(), dict(other._motion),
            other._effects, other._path_effects, other._paints) and self._dark == other._dark

    def _style_texts(self) -> dict[str, dict[str, str]]:
        return {role: {k: str(v) for k, v in style.items()} for role, style in self._styles.items()}

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Theme({self._name!r})"


def set_document_theme(root: Element, theme: Theme | None) -> None:
    """Record *theme* as the chosen theme of the document whose root is *root*, so ``as_role`` can check early.

    None records that no theme was chosen (the document fell back to the default), so checks wait.
    """
    object.__setattr__(root, DOCUMENT_THEME_KEY, theme)
    bump()


def _scoped_role(element: Element, role: str) -> bool:
    """Whether a theme scope around *element* (itself included) has *role*, any side of it."""
    from ..._internal._constants import SCOPE_SCHEME_KEY, SCOPE_THEME_KEY

    node: Element | None = element
    while node is not None:
        value = node.attributes.get(SCOPE_THEME_KEY)
        if value is not None or SCOPE_SCHEME_KEY in node.attributes:
            found = value if isinstance(value, Theme) else THEMES.find(str(value)) if value is not None else None
            sides = [found] if found is not None else [themes.get(name) for name in THEMES.list()]
            if any(role in side.roles or side._dark is not None and role in side._dark.roles for side in sides):
                return True
        node = node.parent
    return False


def check_roles(element: Element, roles: Iterable[str]) -> None:
    """Raise ThemeError for a role the known theme lacks: *element*'s chosen document theme, else a ``with`` theme.

    With neither known the check waits for output, where the document theme is.
    """
    theme = element.root.__dict__.get(DOCUMENT_THEME_KEY) or _ACTIVE.get()
    if theme is None:
        return
    for role in roles:
        if role not in theme.roles and not _scoped_role(element, role):
            raise ThemeError(f"as_role({role!r}): theme {theme.name!r} has no role {role!r}"
                             f"{suggest(role, theme.roles)}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
