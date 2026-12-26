"""
``Theme``: an immutable palette, fonts and role styles; the theme in effect; the registry of named themes.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType, TracebackType
from typing import TYPE_CHECKING, Any, Final

from ..._internal._constants import ROLE_CLASS_PREFIX, SCOPE_THEME_KEY
from ..._internal._generation import bump
from ..._internal._messages import suggest
from ..._internal._pictured import Pictured
from ..._internal._registry import Catalog, Registry
from ..._internal._theme_frames import (
    BOX_THEME,
    BUILDING,
    BUILT_IN,
    DRAWING,
    DRAWN_THEME,
    FRAMES,
    THEMED,
    DocumentTheme,
    Frame,
)
from ...errors import ThemeError
from ..attributes.style import Style, StyleSheet
from ._constants import (
    DEFAULT_THEME,
    DOCUMENT_SCHEME_KEY,
    DOCUMENT_THEME_KEY,
    EFFECT_KEY,
    PATH_EFFECT_KEY,
    REMOVED_THEMES,
    ROLE_ATTRIBUTES,
    ROLE_STATES,
    SCHEMES,
    SIDE_KEYS,
)
from ._cycles import Resolving
from ._data import check_data, data_value, flat_data
from ._files import ThemeFiles
from ._keys import ThemeKeys
from ._motion import motion_defaults, motion_of
from ._palette import dotted_tables, flat_palette, merged_sources
from ._recipes import (
    forget_redraw,
    note_theme_read,
    remember_definition,
    remember_effect,
    remember_redraw,
    theme_probe,
)
from ._resolve import PAINTS, check_role_name, flatten_roles, resolve_role, role_source
from ._standard import flat_table, standard
from ._tables import LazyRoles, LazySpecials, RoleTables
from ._typed import reference_lookup, resolve_typed
from ._validate import renamed_role, role_hint
from .data import ThemeData
from .fonts import Fonts
from .palette import Palette, _linked
from .roles import Roles, as_role_name

if TYPE_CHECKING:
    from ...types import FontStyle, FontWeight, PaletteSource, RoleLike, RoleSource, StyleLike
    from ..elements.core import Element
    from ._schema import KeySpec
    from ._specs import RoleEffect, RolePaint, RolePathEffect

__all__ = ["THEMES", "themes", "ResolvedRole", "Theme", "active_theme", "apply_effect", "block_scopes", "build_for", "check_roles",
           "document_theme", "drawing", "follow_theme", "forget_redraw", "motion_defaults", "motion_of", "note_theme_read", "remember_definition", "remember_effect",
           "remember_redraw", "role_font", "role_state", "scope_theme", "scoped_side", "set_document_scheme", "set_document_theme", "styled_side", "styling",
           "theme_for",
           "theme_probe"]


def _builtin_themes() -> None:
    from ._builtin import register_builtins

    register_builtins()


THEMES: Final[Registry[Theme]] = Registry("theme", _builtin_themes)
THEMES.renamed.update(REMOVED_THEMES)
"""The theme registry, ``vs.registry.theme``: ``register(theme)``, ``list()``, ``get(name)``, ``unregister(name)``."""
themes: Final[Catalog[Theme]] = Catalog(THEMES)
"""Every theme by name, built-in and registered: ``list()``, ``get(name)`` or ``vs.themes.default.dark``."""
_NONE: Final = "none"
_UNSET: Final = object()
_LINK: Final = "link"
"""The key of a side's source that holds the theme it links to (``dark = "paper"``)."""


def active_theme() -> Theme | None:
    """The theme a ``with theme:`` block made active here (or the component being drawn draws in), or None.

    Returns
    -------
    Theme or None
        The innermost active theme.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import active_theme
    >>> with vs.themes.default.dark as dark:
    ...     active_theme() is dark
    True
    """
    frames = FRAMES.get()
    return frames[-1].theme if frames else None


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
    >>> import vecscript as vs
    >>> theme = vs.themes.get("default").replace(roles={"badge": {"stroke": "red", "icon": {"fill": "blue"}}})
    >>> found = theme.resolve("badge.icon")
    >>> found.chain, dict(found.origins)
    (('badge', 'badge.icon'), {'stroke': 'badge', 'fill': 'badge.icon'})
    """

    role: str
    style: Style
    origins: Mapping[str, str]
    chain: tuple[str, ...]

    def __vecscript__(self) -> Any:
        """A sample in the merged style, the chain and a table of each property, its value and its role (notebook display)."""
        from ..._internal._previews import resolved_role_picture

        return resolved_role_picture(self)


def _side_source(scheme: str, value: Theme | str | Mapping[str, Any] | None) -> dict[str, Any] | None:
    """A side given to a theme, as a source: ``{"link": theme or name}`` or the changes over the theme."""
    if value is None or isinstance(value, str) and value == _NONE:
        return None
    if isinstance(value, str) and value not in themes.list():
        if value in THEMES.renamed:
            raise ThemeError(f"{scheme}: theme {value!r} is now {THEMES.renamed[value]}")
        raise ThemeError(f"{scheme}: unknown theme {value!r}{suggest(value, themes.list())}")
    if isinstance(value, (str, Theme)):
        return {_LINK: value}
    if isinstance(value, Mapping):
        unknown = sorted(set(value) - set(SIDE_KEYS) - {_LINK})
        if "dimensions" in unknown:
            raise ThemeError(f"{scheme}: a {scheme} side keeps the dimensions of the theme it belongs to; set "
                             "[dimensions] on the theme itself")
        if "data" in unknown:
            raise ThemeError(f"{scheme}.data: both sides of a theme share its data; set data on the theme itself")
        if unknown:
            raise ThemeError(f"{scheme}: unknown key {unknown[0]!r}{suggest(unknown[0], SIDE_KEYS)}; a {scheme} table "
                             f"changes the {', '.join(SIDE_KEYS)} of the theme")
        return dict(value)
    raise ThemeError(f"{scheme}: expected a theme, a theme name or a table of changes, got {value!r}")


def _merged_side(old: dict[str, Any] | None, new: Theme | str | Mapping[str, Any] | None, scheme: str,
                 renamed: bool) -> Theme | str | Mapping[str, Any] | None:
    """The side a variant gets: *new* given, else its parent's *old*; changes given over a parent's merge into them.

    A variant with a new name drops its parent's side label, so it names its own side.
    """
    kept = None if old is None else {key: value for key, value in old.items() if not (renamed and key == "label")}
    if new is None:
        return kept
    if isinstance(new, Mapping) and kept is not None:
        checked = _side_source(scheme, new) or {}
        for key, value in checked.items():
            current = kept.get(key)
            if key == "palette" and isinstance(current, Mapping):
                kept[key] = {**flat_palette(current), **flat_palette(value)}
            elif key == "motion" and isinstance(current, Mapping):
                kept[key] = {**current, **value}
            elif key == "fonts" and isinstance(current, Mapping) and isinstance(value, Mapping):
                kept[key] = {**current, **{k: {**current.get(k, {}), **v} if isinstance(v, Mapping) else v
                                           for k, v in value.items()}}
            elif key == "roles" and isinstance(current, Mapping):
                roles = dict(flatten_roles(current))
                for name, properties in flatten_roles(value).items():
                    before = roles.get(name)
                    roles[name] = ({**before, **properties} if isinstance(before, Mapping) and isinstance(properties, Mapping)
                                   else properties)
                kept[key] = roles
            else:
                kept[key] = value
        return kept
    return new


def _unset(current: Mapping[str, Any], changes: Mapping[str, Any] | None, inherited: Mapping[str, Any]) -> dict[str, Any]:
    """*current* with *changes* merged in; a change of None takes the *inherited* source back, or drops the key, and
    on a table's name (``code`` for ``code.padding``) does so for every key of the table."""
    merged = dict(current)
    for key, value in (changes or {}).items():
        if value is not None:
            merged[key] = value
            continue
        for name in dict.fromkeys(name for name in (*merged, *inherited) if name == key or name.startswith(f"{key}.")):
            if name in inherited:
                merged[name] = inherited[name]
            else:
                merged.pop(name, None)
    return merged


def _merged_role(base: Callable[[Theme], StyleLike], properties: Mapping[str, Any]) -> Callable[[Theme], Style]:
    """A function role: what *base* returns for the theme, with *properties* merged over it."""
    extra = Style(properties)

    def merged(theme: Theme) -> Style:
        return Style({**Style(base(theme)), **extra})

    return merged


class Theme(ThemeKeys, ThemeFiles, Pictured):
    """Colors, fonts, dimensions and the styles of named roles, applied to documents as CSS classes.

    A theme is a family with two sides: its own, and the other one :attr:`dark` or :attr:`light` gives
    (``default`` and its dark side, ``paper`` and Noir, ``dracula`` and Alucard). ``color_scheme`` picks the side
    a document or an element shows.

    Parameters
    ----------
    name : str
        A short name, used by :meth:`get` once registered and written to theme files.
    palette : Palette or mapping, optional
        Color roles (see :class:`Palette`), over the standard ones of the ``default`` theme: ``border``, ``muted``
        and ``shadow`` derive from ``foreground`` and ``background``, and ``on_primary`` from ``primary``, unless
        given. A nested mapping is a group of colors (``{"tiger": {"base": ..., "shade": ...}}``). Defaults to
        None (the standard colors).
    fonts : Fonts, optional
        Families, sizes and weights. Defaults to ``Fonts()``.
    roles : mapping of str to style or callable, optional
        Extra or replaced role styles, merged over the standard roles. Each is a mapping of CSS
        properties (values may be literals, ``"{palette.name}"``/``"{fonts.sizes.name}"``/``"{dimensions.name}"``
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
        The dark side (see :attr:`dark`): a theme, a registered name (its dark side), or changes (``label``,
        ``palette``, ``fonts``, ``roles``, ``motion``) over this theme. Defaults to None (none of its own).
    light : Theme or str or mapping, optional
        The light side of a dark theme, the same ways. Defaults to None.
    dimensions : mapping, optional
        Sizes components read (see :meth:`dimension`): ``radius``, ``padding``, ``gap``, ``line_height`` and the
        keys of each component (``code.padding``, ``chart.bar.radius``), as numbers, lengths with units
        (``"2mm"``, ``"0.5em"``), ``{dimensions.name}`` references or ``=`` expressions. Nested mappings give
        dotted keys. Defaults to None (the standard values).
    label : str, optional
        The name shown in docs and menus. Defaults to None, the name in title case.
    data : mapping, optional
        Tables and keys of your own (see :attr:`data`): text, numbers, true or false and lists of them, nested
        mappings giving dotted keys (``{"frame": {"size": "20in"}}`` is ``frame.size``). Defaults to None.

    Raises
    ------
    ThemeError
        If a role name is invalid, anything cannot be resolved, a dimension key is unknown or out of range, or a
        role value is unsafe CSS, an invalid color, an unknown property or a non-CSS filter.

    See Also
    --------
    vecscript.Document : Takes ``theme=`` and ``color_scheme=``; elements opt in with ``as_role``.

    Notes
    -----
    A theme never changes. :meth:`replace` builds variants, and ``with theme:`` makes it the default
    for documents created in the block (a context variable, so threads and tasks stay separate).
    Outside any block the default is the registered ``"default"`` theme. The built-in themes are TOML files in
    the package, in the format :meth:`open` reads.

    Examples
    --------
    >>> import vecscript as vs
    >>> dark = vs.themes.get("default").side("dark")
    >>> dark.style("box")["fill"].hex, dark.label
    ('#1f2937', 'Default Dark')
    >>> brand = vs.themes.get("default").replace(name="brand", palette={"primary": "#ff6600"})
    >>> brand.style("shape")["fill"].hex
    '#ff6600'
    >>> with brand:
    ...     vs.Document(10, 10).theme.name
    'brand'
    """

    __slots__ = ("_class_rules", "_dark", "_dark_source", "_data_sources", "_data_tables", "_data_values",
                 "_dimension_sources", "_dimensions", "_document", "_effects",
                 "_extends", "_extends_scheme", "_extends_theme", "_fonts", "_label", "_light", "_light_source", "_motion", "_motion_sources",
                 "_name", "_origins", "_paints", "_palette", "_path_effects", "_resolving", "_role_fonts", "_role_groups",
                 "_roles", "_styles")

    def __vecscript__(self) -> Any:
        """A swatch sheet: palette chips and a sample of each role, on the theme background (``doc.add(theme)``, notebook display)."""
        from ..._internal._previews import theme_picture

        return theme_picture(self)

    def __init__(self, name: str, palette: Palette | Mapping[str, PaletteSource | Mapping[str, Any]] | None = None,
                 fonts: Fonts | None = None,
                 roles: Mapping[str, RoleSource] | None = None, motion: Mapping[str, Any] | None = None,
                 dark: Theme | str | Mapping[str, Any] | None = None, *, light: Theme | str | Mapping[str, Any] | None = None,
                 dimensions: Mapping[str, Any] | None = None, label: str | None = None,
                 data: Mapping[str, Any] | None = None) -> None:
        base = standard()
        sources = palette.sources if isinstance(palette, Palette) else palette or {}
        object.__setattr__(self, "_name", str(name))
        object.__setattr__(self, "_label", None if label is None else str(label))
        object.__setattr__(self, "_fonts", fonts if fonts is not None else Fonts())
        object.__setattr__(self, "_resolving", Resolving())
        own = {key: check_data(key, value) for key, value in flat_data(data or {}).items() if value is not None}
        object.__setattr__(self, "_data_sources", MappingProxyType(own))
        object.__setattr__(self, "_data_tables", dotted_tables(own))
        object.__setattr__(self, "_data_values", {})
        object.__setattr__(self, "_dimension_sources",
                           MappingProxyType({**base.dimensions, **flat_table(dimensions or {}, "dimensions")}))
        object.__setattr__(self, "_dimensions", None)
        object.__setattr__(self, "_motion_sources", MappingProxyType({**base.motion, **(motion or {})}))
        object.__setattr__(self, "_motion", None)
        object.__setattr__(self, "_palette", None)
        object.__setattr__(self, "_palette", _linked(merged_sources(base.palette, sources), reference_lookup(self, "palette")))
        object.__setattr__(self, "_dimensions", MappingProxyType(resolve_typed(self, "dimensions")))
        object.__setattr__(self, "_motion", MappingProxyType(resolve_typed(self, "motion")))
        for key in own:
            data_value(self, key)
        merged = {check_role_name(k): v for k, v in {**base.roles, **flatten_roles(roles or {})}.items()}
        object.__setattr__(self, "_roles", MappingProxyType(merged))
        object.__setattr__(self, "_role_groups", None)
        for role in merged:
            _check_state(role, merged, {})
        tables = RoleTables(merged, self._resolve_role)
        object.__setattr__(self, "_styles", LazyRoles(tables))
        effects: LazySpecials[RoleEffect] = LazySpecials(tables, "effects")
        path_effects: LazySpecials[RolePathEffect] = LazySpecials(tables, "path_effects")
        paints: LazySpecials[dict[str, RolePaint]] = LazySpecials(tables, "paints")
        object.__setattr__(self, "_effects", effects)
        object.__setattr__(self, "_path_effects", path_effects)
        object.__setattr__(self, "_paints", paints)
        object.__setattr__(self, "_origins", tables.origins)
        for role, source in merged.items():
            if source is not base.roles.get(role) and source != base.roles.get(role):
                tables.ensure(role)
        object.__setattr__(self, "_role_fonts", {})
        object.__setattr__(self, "_extends", None)
        object.__setattr__(self, "_extends_scheme", None)
        object.__setattr__(self, "_extends_theme", None)
        object.__setattr__(self, "_document", None)
        object.__setattr__(self, "_class_rules", None)
        object.__setattr__(self, "_dark_source", _side_source("dark", dark))
        object.__setattr__(self, "_light_source", _side_source("light", light))
        object.__setattr__(self, "_dark", _UNSET if self._dark_source is not None else None)
        object.__setattr__(self, "_light", _UNSET if self._light_source is not None else None)

    def _resolve_role(self, role: str, tables: RoleTables) -> None:
        """Work out *role*'s style, its inherited values and origins, and its effect, path effect and paints."""
        merged = self._roles
        source: RoleSource = merged[role]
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
            tables.origins[role] = found
        style = resolve_role(self, role, source, specials=specials)
        _check_state(role, merged, specials)
        if specials.get(EFFECT_KEY) is not None:
            if "filter" in style:
                raise ThemeError(f"roles.{role}: set either 'filter' or 'effect', not both")
            tables.effects[role] = specials[EFFECT_KEY]
        if specials.get(PATH_EFFECT_KEY) is not None:
            tables.path_effects[role] = specials[PATH_EFFECT_KEY]
        if PAINTS in specials:
            tables.paints[role] = specials[PAINTS]
        tables.styles[role] = style

    def _built_side(self, scheme: str) -> Theme:
        """The *scheme* side its source describes: a linked theme's side, or changes over this theme."""
        source = self._dark_source if scheme == "dark" else self._light_source
        assert source is not None
        changes = {key: value for key, value in source.items() if key not in (_LINK, "label")}
        link = source.get(_LINK)
        if link is not None:
            if isinstance(link, str):
                try:
                    link = themes.get(link)
                except KeyError:
                    raise ThemeError(f"{scheme}: unknown theme {link!r}{suggest(link, themes.list())}") from None
            linked = link.side(scheme)
            side = linked.replace(**changes) if changes else linked
            kept: dict[str, Any] = {}
            if dict(side._dimension_sources) != dict(self._dimension_sources):
                kept["dimensions"] = self._dimension_sources
            if dict(side._data_sources) != dict(self._data_sources):
                kept["data"] = {**dict.fromkeys(side._data_sources), **self._data_sources}
            if kept:
                side = side.replace(**kept)
            if side is linked:
                return side
        else:
            side = self.replace(dark=_NONE, light=_NONE, label=self._label, **changes)
        default = f"{self.label} {scheme.title()}" if link is None else link.side(scheme).label
        object.__setattr__(side, "_label", source.get("label", default))
        object.__setattr__(side, "_light" if scheme == "dark" else "_dark", self)
        return side

    def _from_file(self, extends: str | tuple[str, ...] | None, document: str | None, base: Theme | None = None,
                   scheme: str | None = None) -> Theme:
        object.__setattr__(self, "_extends", extends)
        object.__setattr__(self, "_extends_scheme", scheme)
        object.__setattr__(self, "_extends_theme", base)
        object.__setattr__(self, "_document", document)
        return self

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Theme is immutable; use replace()")

    @property
    def name(self) -> str:
        """The theme's name: the family's, on both sides."""
        return self._name

    @property
    def label(self) -> str:
        """The name shown in docs and menus: ``"Default"``, ``"Noir"``, ``"One Dark"``.

        Files set it with ``label``, and ``[dark]`` tables with their own. Without one it is the name in title
        case, and a side's is the family's with ``Dark`` or ``Light`` after it.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.paper.label, vs.themes.paper.side("dark").label
        ('Paper', 'Noir')
        >>> vs.themes.default.replace(name="night-shift").label
        'Night Shift'
        """
        return self._label if self._label is not None else self._name.replace("-", " ").replace("_", " ").title()

    @property
    def palette(self) -> Palette:
        """The resolved color roles."""
        return self._palette

    @property
    def fonts(self) -> Fonts:
        """Font families, sizes and weights."""
        return self._fonts

    @property
    def data(self) -> ThemeData:
        """The tables and keys of your own the theme carries, for the code that uses it (see :class:`ThemeData`).

        A theme file's tables other than ``[palette]``, ``[fonts]``, ``[roles]``, ``[motion]``, ``[dimensions]``,
        ``[dark]`` and ``[light]`` land here, nested tables as dotted keys, and so do its top-level keys other than
        ``name``, ``label`` and ``extends``. Variants merge them key by key; both sides of a theme share them. A
        role, a dimension or an expression references them by key (``{frame.size}``).

        Examples
        --------
        >>> import vecscript as vs
        >>> theme = vs.Theme.from_toml('[frame]\\nsize = "20in"\\ncolumns = 3\\n')
        >>> theme.data.frame.size.to_user_units(), theme.data["frame.columns"]
        (1920.0, 3)
        >>> theme.replace(data={"frame": {"columns": 4}}).data.frame.columns
        4
        """
        return ThemeData(self)

    @property
    def extends(self) -> str | tuple[str, ...] | None:
        """The registered theme (or, for a theme read from a file, the theme file) this one is a variant of, or None;
        files write it as ``extends``. A file that lists several gives a tuple, in the order they apply.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.get("default").replace(name="night").extends
        'default'
        >>> vs.themes.get("paper").extends
        'default'
        """
        return self._extends

    @property
    def roles(self) -> Roles:
        """Every role, standard roles included, by name or with dots (see :class:`Roles`).

        ``theme.roles.sheet.note`` and ``theme.roles["sheet.note"]`` give the :class:`Role`, whose look reads in
        code (``fill``, ``stroke``, ``style``, ``effect``) and which ``as_role`` takes as it takes the name;
        ``theme.roles.sources`` holds each role's source as given.

        Examples
        --------
        >>> import vecscript as vs
        >>> theme = vs.themes.default
        >>> theme.roles.chart.axis.name, theme.roles.line.stroke.hex, "arrow.head" in theme.roles
        ('chart.axis', '#0f766e', True)
        >>> vs.rect(0, 0, 10, 10).as_role(theme.roles.card).classes
        ['role-card']
        """
        return Roles(self)

    @property
    def dimensions(self) -> Mapping[str, float]:
        """Every dimension, resolved: lengths in user units, line heights and ratios as plain numbers.

        Components read their sizes here when a parameter is left at None: a code block's ``code.padding``, a
        callout's ``callout.radius``. A dark side has the same dimensions as its light side.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.default.dimensions["code.radius"]
        6
        >>> vs.themes.default.replace(dimensions={"radius": "3mm"}).dimensions["callout.radius"]
        11.3386
        """
        return self._dimensions  # type: ignore[return-value]

    def dimension(self, key: str) -> float:
        """One dimension, resolved (see :attr:`dimensions`).

        Parameters
        ----------
        key : str
            The dotted key, such as ``"code.padding"`` or ``"radius"``.

        Returns
        -------
        float
            The value, in the key's unit (user units for lengths).

        Raises
        ------
        ThemeError
            If the theme has no such dimension; the message suggests close keys.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.default.dimension("code.padding")
        12
        """
        found = self._dimensions.get(key)  # type: ignore[union-attr]
        if found is None:
            raise ThemeError(f"theme {self._name!r} has no dimension {key!r}"
                             f"{suggest(key, self._dimensions)}")  # type: ignore[arg-type]
        return found  # type: ignore[no-any-return]

    @property
    def schema(self) -> Mapping[str, KeySpec]:
        """The typed keys of every theme: kind, unit, range and note, from the built-in files' ``[schema]``.

        Examples
        --------
        >>> import vecscript as vs
        >>> spec = vs.themes.default.schema["motion.easing"]
        >>> spec.kind, spec.choices[:2]
        ('choice', ('linear', 'ease'))
        """
        return standard().schema

    @property
    def motion(self) -> Mapping[str, Any]:
        """Animation defaults: ``duration`` and ``stagger`` (seconds) and ``easing`` (a name).

        ``element.animate`` presets use them when the caller gives no ``duration`` or ``ease``, and
        :meth:`Motion.stagger <vecscript.types.Motion.stagger>` when it gives no step; the theme is the element's
        document theme, else :meth:`current`. Durations may be written ``"400ms"`` or as expressions.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.get("default").motion)
        {'duration': 1.0, 'easing': 'linear', 'stagger': 0.2}
        >>> calm = vs.themes.get("default").replace(motion={"duration": "400ms", "easing": "ease-out"})
        >>> doc = vs.Document(10, 10, theme=calm)
        >>> doc.circle(5, 5, 2).animate.fade_in().element.children[0].get("dur")
        '0.4s'
        """
        return self._motion  # type: ignore[return-value]

    @property
    def dark(self) -> Theme:
        """The dark side of this theme: its own, the theme itself when it is dark, else Default Dark (see :meth:`side`).

        A theme file sets its own with a ``[dark]`` table of changes or ``dark = "<theme>"``, which takes that
        theme's dark side. A variant keeps its parent's ``[dark]`` changes, applied over itself. The dark side
        keeps this theme's dimensions. SVG and HTML follow the viewer's light or dark setting when the
        document's :attr:`~vecscript.Document.color_scheme` is ``"auto"``.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.get("default").dark.label, vs.themes.get("dracula").dark.label
        ('Default Dark', 'Dracula')
        >>> night = {"palette": {"background": "#2b2620", "foreground": "#f3ecdf"}}
        >>> vs.themes.get("paper").replace(dark=night).dark.palette.background.hex
        '#2b2620'
        """
        return self.side("dark")

    @property
    def light(self) -> Theme:
        """The light side of this theme: its own (``dracula``'s Alucard), the theme itself when it is light, else Default.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.get("dracula").light.label, vs.themes.get("default").dark.light.name
        ('Alucard', 'default')
        """
        return self.side("light")

    def _own_side(self, scheme: str) -> Theme | None:
        """The *scheme* side this theme describes itself, built on first use, or None when it has none."""
        slot = "_dark" if scheme == "dark" else "_light"
        found = getattr(self, slot)
        if found is _UNSET:
            found = None if self.is_dark == (scheme == "dark") else self._built_side(scheme)
            object.__setattr__(self, slot, found)
        return found

    def side(self, scheme: str) -> Theme:
        """The theme that shows this one in the light or dark *scheme*.

        A theme whose background is dark is its own dark side, one whose background is light its own light side.
        The other side is :attr:`dark` or :attr:`light`, else ``default``'s side.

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
        vecscript.Element.color_scheme : Shows a part of a drawing in one side.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.get("default").side("dark").label, vs.themes.get("dracula").side("light").label
        ('Default Dark', 'Alucard')
        >>> brand = vs.themes.get("paper").replace(name="brand")
        >>> brand.side("light") is brand, brand.side("dark").label
        (True, 'Brand Dark')
        >>> duo = vs.themes.get("default").replace(dark="dracula")
        >>> duo.side("dark").label
        'Dracula'
        """
        if scheme not in SCHEMES:
            raise ValueError(f"a theme's side is 'light' or 'dark', got {scheme!r}{suggest(str(scheme), SCHEMES)}")
        if self.is_dark == (scheme == "dark"):
            return self
        found = self._own_side(scheme)
        if found is not None:
            return found
        default = themes.get(DEFAULT_THEME)
        return default.side("dark") if scheme == "dark" else default

    @property
    def is_dark(self) -> bool:
        """Whether the background is dark: light text on a dark ground.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.paper.side("dark").is_dark, vs.themes.get("paper").is_dark
        (True, False)
        """
        return bool(self._palette.background.is_dark)

    def svg_value(self, precision: int | None = None) -> str:
        """The theme's name, as an element's ``theme`` writes it into the file; *precision* is not used.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.get("paper").svg_value()
        'paper'
        """
        return self._name

    def __copy__(self) -> Theme:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Theme:
        return self

    def effect(self, role: RoleLike) -> Mapping[str, object] | None:
        """The effect *role* applies to its elements when a document is written, or None.

        Parameters
        ----------
        role : str or Role
            The role, by name or as a :class:`Role`.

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
        >>> import vecscript as vs
        >>> soft = vs.themes.get("default").replace(roles={"box": {"effect": {"name": "drop_shadow", "blur": 3}}})
        >>> dict(soft.effect("box")), soft.effect("line")
        ({'name': 'drop_shadow', 'blur': 3}, None)
        """
        role = as_role_name(role)
        self.style(role)
        found = self._effects.get(role)
        return None if found is None else MappingProxyType({"name": found.name, **found.options})

    def path_effect(self, role: RoleLike) -> Mapping[str, object] | None:
        """The path effect that reshapes *role*'s shapes when a document is written, or None.

        Parameters
        ----------
        role : str or Role
            The role, by name or as a :class:`Role`.

        Returns
        -------
        mapping or None
            ``name`` (a registered path effect, see ``vs.registry.path_effect``) and its options.

        Raises
        ------
        ThemeError
            If the theme has no such role.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.get("sketch").path_effect("box"))
        {'name': 'roughen', 'segment': 8, 'deviation': 1.0}
        >>> vs.themes.get("default").path_effect("box") is None
        True
        """
        role = as_role_name(role)
        self.style(role)
        found = self._path_effects.get(role)
        return None if found is None else MappingProxyType({"name": found.name, **found.options})

    def style(self, role: RoleLike) -> Style:
        """The resolved style of *role* (a copy).

        Parameters
        ----------
        role : str or Role
            The role, by name (``"box"``, ``"arrow.head"``) or as a :class:`Role`.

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
        >>> import vecscript as vs
        >>> str(vs.themes.get("default").style("line"))
        'fill:none;stroke:#0f766e;stroke-width:2px'
        """
        role = as_role_name(role)
        if role not in self._styles:
            raise ThemeError(f"theme {self._name!r} has no role {role!r}{role_hint(role, self._styles)}")
        return Style(self._styles[role])

    def resolve(self, role: RoleLike) -> ResolvedRole:
        """*role*'s style after inheritance and the role each value came from, for finding where a value is set.

        Parameters
        ----------
        role : str or Role
            The role, by name (``"arrow.head"``) or as a :class:`Role`.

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
        >>> import vecscript as vs
        >>> man = vs.themes.get("default").replace(roles={
        ...     "man": {"stroke": "black", "stroke-width": 2, "head": {"fill": "tan", "smile": {"stroke": "red"}}}})
        >>> found = man.resolve("man.head.smile")
        >>> str(found.style)
        'stroke:red;stroke-width:2px;fill:tan'
        >>> dict(found.origins)
        {'stroke': 'man.head.smile', 'stroke-width': 'man', 'fill': 'man.head'}
        """
        role = as_role_name(role)
        style = self.style(role)
        origins = self._origins.get(role)
        if origins is None:
            origins = dict.fromkeys(role_source(self, f"roles.{role}", self._roles[role]), role)
            self._origins[role] = origins
        return ResolvedRole(role, style, MappingProxyType(dict(origins)), role_chain(role, self._roles))

    @staticmethod
    def class_name(role: RoleLike) -> str:
        """The CSS class that marks elements of *role*: ``role-`` plus the name with dots as dashes.

        Parameters
        ----------
        role : str or Role
            The role, by name or as a :class:`Role`.

        Returns
        -------
        str
            The class name.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Theme.class_name("arrow.head")
        'role-arrow-head'
        """
        role = as_role_name(role)
        state = role_state(check_role_name(role))
        if state is not None:
            raise ThemeError(f"{role!r} is the {state[1]} state of role {state[0]!r}: mark elements with "
                             f"as_role({state[0]!r}) and the theme styles them in that state")
        return ROLE_CLASS_PREFIX + role.replace(".", "-")

    @staticmethod
    def selector(role: RoleLike) -> str:
        """The CSS selector of *role*'s rule: ``.role-box``, or ``.role-button:hover`` for a state role.

        Parameters
        ----------
        role : str or Role
            The role, by name or as a :class:`Role`.

        Returns
        -------
        str
            The selector.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Theme.selector("box"), vs.Theme.selector("button.hover")
        ('.role-box', '.role-button:hover')
        """
        role = as_role_name(role)
        state = role_state(check_role_name(role))
        if state is None:
            return "." + Theme.class_name(role)
        return f".{Theme.class_name(state[0])}:{state[1]}"

    def to_css(self, roles: Iterable[RoleLike] | None = None) -> StyleSheet:
        """A style sheet with one ``.role-<name>`` rule per role.

        Parameters
        ----------
        roles : iterable of str or Role, optional
            The roles to include, by name or as :class:`Role`, in theme order. Defaults to None, which includes every role.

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
        >>> import vecscript as vs
        >>> vs.themes.get("mono").to_css(["dot"]).to_css()
        '.role-dot { fill:#000000;stroke:#000000;stroke-width:1px }'
        """
        wanted = set(self._styles) if roles is None else {as_role_name(role) for role in roles}
        missing = sorted(wanted - set(self._styles))
        if missing:
            hint = role_hint(missing[0], self._styles) if len(missing) == 1 else ""
            raise ThemeError(f"theme {self._name!r} has no role {', '.join(map(repr, missing))}{hint}")
        return StyleSheet((self.selector(k), {p: x for p, x in self._styles[k].items() if p not in ROLE_ATTRIBUTES})
                          for k in self._styles if k in wanted)

    def attributes(self, role: RoleLike) -> dict[str, object]:
        """The geometry a role sets as attributes (``rx``, ``ry``, ``r``); SVG 1.1 CSS cannot style them.

        Parameters
        ----------
        role : str or Role
            The role, by name or as a :class:`Role`.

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
        >>> import vecscript as vs
        >>> vs.themes.get("default").replace(roles={"card": {"rx": "6"}}).attributes("card")
        {'rx': '6'}
        """
        return {name: value for name, value in self.style(role).items() if name in ROLE_ATTRIBUTES}

    def replace(self, *, name: str | None = None,
                palette: Mapping[str, PaletteSource | Mapping[str, Any] | None] | None = None,
                fonts: Fonts | Mapping[str, Any] | None = None, roles: Mapping[str, RoleSource] | None = None,
                motion: Mapping[str, Any] | None = None, dark: Theme | str | Mapping[str, Any] | None = None,
                light: Theme | str | Mapping[str, Any] | None = None, dimensions: Mapping[str, Any] | None = None,
                label: str | None = None, data: Mapping[str, Any] | None = None) -> Theme:
        """A variant: palette entries, font values, dimensions and role properties merge into this theme's.

        A variant of a registered theme extends it; a variant of anything else keeps what that
        theme extends and the file it was read from, so :meth:`save` writes only what changed.

        Parameters
        ----------
        name : str, optional
            The variant's name. Defaults to None, which keeps this name.
        palette : mapping, optional
            Palette sources to replace or add; derived roles follow. A nested mapping merges into the group of that
            name key by key (see :class:`Palette`). None for an entry, or a whole group, takes the value of the
            theme this one extends back (unsets it). Defaults to None.
        fonts : Fonts or mapping, optional
            A whole :class:`Fonts`, or keywords of :meth:`Fonts.replace`. Defaults to None.
        roles : mapping, optional
            Role sources, flat or nested (see :class:`Theme`); a mapping merges property by property into the existing role (over what
            a function role returns), a function replaces it. ``"effect": "none"`` drops an effect, and None for a
            property takes the inherited one back. Defaults to None.
        motion : mapping, optional
            ``duration``, ``easing`` or ``stagger`` entries to replace; None unsets one. Defaults to None.
        dark : Theme or str or mapping, optional
            The variant's dark side (see :attr:`dark`): a theme, a registered name (its dark side), or changes
            (``label``, ``palette``, ``fonts``, ``roles``, ``motion``) merged into this theme's own dark changes.
            ``"none"`` drops it. Defaults to None, which keeps this theme's; changes apply over the variant, so they
            follow its new palette.
        light : Theme or str or mapping, optional
            The light side of a dark variant, the same ways. Defaults to None.
        dimensions : mapping, optional
            Dimension sources to replace (see :attr:`dimensions`), flat or nested; None unsets one. Defaults to None.
        label : str, optional
            The variant's label. Defaults to None: this label when the name stays, else the new name in title case.
        data : mapping, optional
            Keys of your own to replace or add (see :attr:`data`), flat or nested; None unsets a key, or a whole
            table. Defaults to None.

        Returns
        -------
        Theme
            The new theme.

        Examples
        --------
        >>> import vecscript as vs
        >>> default = vs.themes.get("default")
        >>> bold = default.replace(roles={"line": {"stroke-width": 4}}, fonts={"sizes": {"text": 16}})
        >>> str(bold.style("line")), bold.fonts.sizes["text"]
        ('fill:none;stroke:#0f766e;stroke-width:4px', 16)
        >>> brand = default.replace(palette={"primary": "#ff6600"})
        >>> brand.replace(palette={"primary": None}).palette.primary.hex
        '#0f766e'
        """
        parent = self._parent()
        merged = dict(self._roles)
        for role, source in flatten_roles(roles or {}).items():
            base = merged.get(role)
            if isinstance(source, Mapping) and any(value is None for value in source.values()):
                inherited = parent._roles.get(role) if parent is not None else standard().roles.get(role)
                inherited_style = Style(inherited) if isinstance(inherited, Mapping) else Style()
                kept = dict(Style(base).items()) if isinstance(base, Mapping) else {}
                for key, value in source.items():
                    if value is None:
                        kept.pop(key, None)
                        if key in inherited_style:
                            kept[key] = inherited_style[key]
                    else:
                        kept[key] = value
                merged[role] = kept
            elif isinstance(source, Mapping) and isinstance(base, Mapping):
                merged[role] = {**Style(base), **Style(source)}
            elif isinstance(source, Mapping) and callable(base):
                merged[role] = _merged_role(base, source)
            else:
                merged[role] = source
        if isinstance(fonts, Mapping):
            fonts = self._fonts.replace(**fonts)
        renamed = name is not None and name != self._name
        sources = merged_sources(self._palette.sources, palette or {},
                                 parent.palette.sources if parent is not None else standard().palette)
        variant = Theme(name if name is not None else self._name, sources, fonts if fonts is not None else self._fonts,
                        merged, _unset(self._motion_sources, motion, parent._motion_sources if parent is not None
                                       else standard().motion),
                        _merged_side(self._dark_source, dark, "dark", renamed),
                        light=_merged_side(self._light_source, light, "light", renamed),
                        dimensions=_unset(self._dimension_sources, flat_table(dimensions or {}, "dimensions"),
                                          parent._dimension_sources if parent is not None else standard().dimensions),
                        label=label if label is not None else None if renamed else self._label,
                        data=_unset(self._data_sources, flat_data(data or {}),
                                    parent._data_sources if parent is not None else {}))
        registered = THEMES.find(self._name, plugins=False)
        if registered is self:
            return variant._from_file(self._name, None)
        if registered is not None and registered.is_dark != self.is_dark and registered.side(self._scheme) is self:
            return variant._from_file(self._name, None, scheme=self._scheme)
        return variant._from_file(self._extends, self._document, self._extends_theme, self._extends_scheme)

    @property
    def _scheme(self) -> str:
        return "dark" if self.is_dark else "light"

    def _parent(self) -> Theme | None:
        """The theme this one extends, whose values an unset key takes back: None for a theme over the standard set."""
        if self._extends_theme is not None:
            return self._extends_theme
        found = themes.find(self._extends) if isinstance(self._extends, str) else None
        return found.side(self._extends_scheme) if found is not None and self._extends_scheme is not None else found

    @staticmethod
    def current() -> Theme:
        """The theme in effect: the innermost ``with theme:`` block, else ``"default"``.

        While a component draws or an effect styles an element, it is the theme in effect for that element (see
        :func:`theme_for`), so a component in a document draws in the document's theme.

        Returns
        -------
        Theme
            The theme new documents use.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Theme.current().name
        'default'
        >>> with vs.themes.get("paper"):
        ...     vs.Theme.current().name
        'paper'
        """
        note_theme_read()
        frames = FRAMES.get()
        return frames[-1].theme if frames else themes.get(DEFAULT_THEME)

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
        >>> import vecscript as vs
        >>> vs.Theme.of("paper") is vs.themes.get("paper"), vs.Theme.of(None).name
        (True, 'default')
        """
        if theme is None:
            return Theme.current()
        if isinstance(theme, str):
            return themes.get(theme)
        if not isinstance(theme, Theme):
            raise TypeError(f"expected a Theme or a theme name, got {type(theme).__name__}")
        return theme

    def __enter__(self) -> Theme:
        FRAMES.set((*FRAMES.get(), Frame(self)))
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        frames = FRAMES.get()
        if not frames or frames[-1].theme is not self or frames[-1].drawing:
            raise ThemeError(f"leaving theme {self._name!r} out of order: "
                             + (f"the innermost active theme is {frames[-1].theme._name!r}; leave it first"
                                if frames else "it is not active"))
        FRAMES.set(frames[:-1])

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Theme):
            return NotImplemented
        return (self._name, self.label, self._palette, self._fonts.to_dict(), self._style_texts(), dict(self.motion),
                dict(self.dimensions), self._effects, self._path_effects, self._paints, dict(self._data_sources)) == (
            other._name, other.label, other._palette, other._fonts.to_dict(), other._style_texts(), dict(other.motion),
            dict(other.dimensions), other._effects, other._path_effects, other._paints, dict(other._data_sources)) and (
            self._dark_source is None) == (other._dark_source is None) and (
            self._dark_source is None or self._own_side("dark") == other._own_side("dark"))

    def _style_texts(self) -> dict[str, dict[str, str]]:
        return {role: {k: str(v) for k, v in style.items()} for role, style in self._styles.items()}

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Theme({self._name!r})"


def role_font(theme: Theme, role: RoleLike) -> tuple[str, float, FontWeight, FontStyle]:
    """The font *role* sets text in under *theme*: family, size, weight and style, cached per theme and role.

    What the role leaves unset is the theme's body text: ``fonts.family``, ``fonts.sizes.text``, normal weight
    and style.

    Parameters
    ----------
    theme : Theme
        The theme to resolve *role* in.
    role : str or Role
        The role, by name (``"chart.title"``) or as a :class:`Role`.

    Returns
    -------
    (str, float, int or str, str)
        The font family list, the size in user units, the weight and the style.

    Raises
    ------
    ThemeError
        If the theme has no such role.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import role_font
    >>> family, size, weight, style = role_font(vs.themes.get("default"), "chart.title")
    >>> size, weight, style
    (18.0, 700, 'normal')
    """
    role = as_role_name(role)
    found = theme._role_fonts.get(role)
    if found is None:
        from ..._internal._typography._fonts import font_size

        style = theme.style(role)
        fonts = theme.fonts
        weight = str(style.get("font-weight", "normal"))
        found = (str(style.get("font-family", fonts.family)),
                 font_size(style["font-size"]) if "font-size" in style else float(fonts.sizes["text"]),
                 int(weight) if weight.isdigit() else weight,  # type: ignore[assignment]
                 str(style.get("font-style", "normal")))
        theme._role_fonts[role] = found
    return found  # type: ignore[return-value]


def set_document_theme(root: Element, theme: Theme, *, chosen: bool = True) -> None:
    """Record *theme* as the theme of the document whose root is *root*, from now on.

    *chosen* False records a fallback (no theme was given, so the document took the theme in effect): the theme
    still styles the document, but ``as_role`` checks wait for output, since the theme may yet be set. The theme
    the root already has keeps its place among the ``with`` blocks, so the blocks opened since still win.
    """
    record = root.__dict__.get(DOCUMENT_THEME_KEY)
    order = record.order if record is not None and record.theme is theme else None
    object.__setattr__(root, DOCUMENT_THEME_KEY, DocumentTheme(theme, chosen=chosen, order=order))
    bump()


def set_document_scheme(root: Element, scheme: str | None) -> None:
    """Record the color scheme of the document whose root is *root*, for :attr:`Element.shown_theme`.

    A new scheme counts as a change of the tree: plain text is measured in the family of the side it shows.
    """
    if root.__dict__.get(DOCUMENT_SCHEME_KEY) != scheme:
        root.__dict__[DOCUMENT_SCHEME_KEY] = scheme
        bump()


def scope_theme(element: Element) -> Theme | None:
    """The theme of the nearest element, *element* included, that has a theme of its own, or None."""
    node: Element | None = element
    while node is not None:
        found = _own_theme(node)
        if found is not None:
            return found
        node = node.parent
    return None


def scoped_side(element: Element, theme: Theme) -> Theme:
    """*theme* on the side the nearest :attr:`~vecscript.Element.color_scheme` around *element* shows, else as it is;
    ``"auto"`` gives the light side.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import scoped_side
    >>> panel = vs.group(vs.rect(0, 0, 1, 1), color_scheme="dark")
    >>> scoped_side(panel[0], vs.themes.get("paper")).label, scoped_side(panel, vs.themes.get("paper").side("dark")).label
    ('Noir', 'Noir')
    """
    from ..._internal._constants import SCOPE_SCHEME_KEY
    from .scopes import shown_theme

    node: Element | None = element
    while node is not None:
        side = node.attributes.get(SCOPE_SCHEME_KEY)
        if side:
            return shown_theme(theme, str(side))[0]
        node = node.parent
    return theme


def styled_side(element: Element) -> Theme:
    """The theme side *element* is styled, measured and drawn in: the theme in effect for it (:func:`theme_for`) on
    the side the nearest :attr:`~vecscript.Element.color_scheme` around it shows (:func:`scoped_side`).

    A document-wide :attr:`~vecscript.Document.color_scheme` is left out: it repaints the output when the document is
    written. Looking it up does not count as reading the theme.

    Parameters
    ----------
    element : Element
        The element.

    Returns
    -------
    Theme
        The side.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import styled_side
    >>> doc = vs.Document(theme="sketch")
    >>> panel = doc.group(vs.rect(0, 0, 1, 1), color_scheme="dark")
    >>> styled_side(panel[0]).label, styled_side(doc.root).label
    ('Default Dark', 'Sketch')
    """
    return scoped_side(element, _theme_for(element))


def document_theme(root: Element) -> Theme | None:
    """The theme of the document whose root is *root*, or None for a tree outside any document."""
    record = root.__dict__.get(DOCUMENT_THEME_KEY)
    return None if record is None else record.theme


def theme_for(element: Element) -> Theme:
    """The theme in effect for *element*: the one its sizes, fonts and colors left at None come from.

    The nearest of these wins, walking up from *element*: a theme of its own (:attr:`Element.theme
    <vecscript.Element.theme>`) or a ``with theme:`` block it was built in that opened after its document took its
    theme. Then the document's theme. Outside a document: the theme of the component drawing it, else that of the
    document a shortcut builds it for, else :meth:`Theme.current`.

    Parameters
    ----------
    element : Element
        The element.

    Returns
    -------
    Theme
        The theme.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import theme_for
    >>> doc = vs.Document(theme="paper")
    >>> note = doc.add(vs.TextBlock("hi"))
    >>> with vs.themes.mono:
    ...     loud = doc.add(vs.TextBlock("hey"))
    >>> theme_for(note).name, theme_for(loud).name, theme_for(vs.TextBlock("x")).name
    ('paper', 'mono', 'default')
    """
    note_theme_read()
    return _theme_for(element)


def _theme_for(element: Element) -> Theme:
    """:func:`theme_for` without counting as a read of the theme."""
    own = element.root.__dict__.get(DOCUMENT_THEME_KEY)
    record = own or BUILDING.get()
    after = 0 if record is None else record.order
    node: Element | None = element
    while node is not None:
        found = _own_theme(node)
        if found is not None:
            return found
        frame = node.__dict__.get(BUILT_IN)
        if frame is not None and frame.order > after:
            return frame.theme  # type: ignore[no-any-return]
        node = node.parent
    if own is not None:
        return own.theme  # type: ignore[no-any-return]
    frames = FRAMES.get()
    if frames and frames[-1].drawing:
        return frames[-1].theme
    if record is not None:
        return record.theme
    return Theme.current()


@contextmanager
def drawing(element: Element) -> Generator[Theme, None, None]:
    """Draw *element* in the theme in effect for it for the block: :meth:`Theme.current` gives that theme, on the side
    a :attr:`~vecscript.Element.color_scheme` around it shows, so what a component measures matches what it is shown
    in (a document's own scheme is applied when it is written).

    When the block read the theme, *element* remembers it, and :func:`follow_theme` draws it again once the theme
    in effect for it changes.
    """
    with styling(element, styled_side(element)) as theme, theme_probe() as read:
        yield theme
    if read[0]:
        element.__dict__[DRAWN_THEME] = theme
        THEMED[0] = True
    else:
        element.__dict__.pop(DRAWN_THEME, None)


@contextmanager
def styling(element: Element, theme: Theme | None = None) -> Generator[Theme, None, None]:
    """Style *element* in the theme in effect for it (:func:`theme_for`), or *theme*, for the block:
    :meth:`Theme.current` gives that theme, and what the block builds follows it.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import styling
    >>> doc = vs.Document(theme="paper")
    >>> dot = doc.circle(5, 5, 2)
    >>> with styling(dot):
    ...     vs.Theme.current().name
    'paper'
    """
    theme = _theme_for(element) if theme is None else theme
    outer = FRAMES.get()
    FRAMES.set((*outer, Frame(theme, drawing=True)))
    try:
        yield theme
    finally:
        FRAMES.set(outer)


def apply_effect(element: Element, apply: Callable[[Element], None]) -> None:
    """Run ``apply(element)``, an effect, in the theme in effect for *element* (see :func:`styling`).

    When the effect read the theme, *element* follows a document's theme: the output styles it again from that
    theme's palette.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.theme import apply_effect
    >>> doc = vs.Document(theme="dracula")
    >>> dot = doc.circle(5, 5, 2)
    >>> apply_effect(dot, lambda element: element.set("fill", vs.Theme.current().palette.primary))
    >>> dot.fill.hex
    '#bd93f9'
    """
    before = dict(element.attributes)
    with styling(element) as theme, theme_probe() as themed:
        apply(element)
    if themed[0]:
        remember_effect(element, apply, before, theme.palette)


def build_for(owner: Any, make: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Any:
    """``make(*args, **kwargs)`` for *owner* (a document or an element in one): built in the theme it will join."""
    token = BUILDING.set(owner.root.__dict__.get(DOCUMENT_THEME_KEY))
    try:
        return make(*args, **kwargs)
    finally:
        BUILDING.reset(token)


def follow_theme(subtree: Element) -> None:
    """Draw again each component under *subtree* (included) that drew in a theme other than the one now in effect.

    A component whose drawing was edited by hand keeps it. A layout whose box stroke names a palette color or role
    paints it again from the theme now in effect, unless the stroke was edited by hand.
    """
    if not THEMED[0]:
        return
    from ..._internal._parts import edited

    top = subtree.root
    for element in list(subtree.iter()):
        if element.root is not top:
            continue
        if BOX_THEME in element.__dict__:
            element._follow_box(theme_for(element))  # type: ignore[attr-defined]
        drawn = element.__dict__.get(DRAWN_THEME)
        if drawn is None:
            continue
        now = styled_side(element)
        if now is drawn or now == drawn or edited(element):
            continue
        redraw = getattr(element, "redraw", None)
        if callable(redraw):
            redraw()


@contextmanager
def block_scopes(root: Element) -> Generator[None, None, None]:
    """Make each ``with theme:`` block inside the document whose root is *root* a theme scope, for the block.

    An element built in a block that opened after the document took its theme, where another theme is in effect
    around it, takes the block's theme as its own (:attr:`Element.theme <vecscript.Element.theme>`) until the block
    ends, so the output styles its roles from it as well. A tree that is not a document's is left alone.
    """
    record = root.__dict__.get(DOCUMENT_THEME_KEY)
    marked: list[tuple[Element, object]] = []
    if record is not None:
        from ..elements.core import Element

        after = record.order
        pending: list[tuple[Element, Theme]] = [(root, record.theme)]
        while pending:
            node, around = pending.pop()
            own = _own_theme(node)
            if own is not None:
                around = own
            else:
                frame = node.__dict__.get(BUILT_IN)
                if frame is not None and frame.order > after and frame.theme is not around and frame.theme != around:
                    stamp = getattr(node.attributes, "stamp", None)
                    marked.append((node, stamp))
                    node.attributes[SCOPE_THEME_KEY] = frame.theme
                    node.attributes.stamp = stamp  # type: ignore[attr-defined]
                    around = frame.theme
            pending.extend((child, around) for child in node.children if isinstance(child, Element))
    if marked:
        from .scopes import note_scope

        note_scope()
    try:
        yield
    finally:
        for node, stamp in reversed(marked):
            node.attributes.pop(SCOPE_THEME_KEY, None)
            node.attributes.stamp = stamp  # type: ignore[attr-defined]


DRAWING[:] = [drawing]


def _own_theme(node: Element) -> Theme | None:
    """The theme *node* sets for its subtree (:attr:`Element.theme`), or None; a name no theme has counts as none."""
    value = node.attributes.get(SCOPE_THEME_KEY)
    if value is None or isinstance(value, Theme):
        return value
    return THEMES.find(str(value))


def _scoped_role(element: Element, role: str) -> bool:
    """Whether a theme scope around *element* (itself included) has *role*, any side of it."""
    from ..._internal._constants import SCOPE_SCHEME_KEY

    node: Element | None = element
    while node is not None:
        value = node.attributes.get(SCOPE_THEME_KEY)
        if value is not None or SCOPE_SCHEME_KEY in node.attributes:
            found = value if isinstance(value, Theme) else THEMES.find(str(value)) if value is not None else None
            sides = [found] if found is not None else [themes.get(name) for name in THEMES.list()]
            if any(role in side._roles or role in side.dark._roles for side in sides):
                return True
        node = node.parent
    return False


def check_roles(element: Element, roles: Iterable[str]) -> None:
    """Raise ThemeError for a role the known theme lacks: the one in effect for *element* in a document whose theme
    was chosen, else a ``with`` theme.

    With neither known the check waits for output, where the document theme is.
    """
    for role in roles:
        now = renamed_role(role)
        if now is not None:
            raise ThemeError(f"as_role({role!r}): role {role!r} is now {now!r}")
    record = element.root.__dict__.get(DOCUMENT_THEME_KEY)
    theme = theme_for(element) if record is not None and record.chosen else next(
        (frame.theme for frame in reversed(FRAMES.get()) if not frame.drawing), None)
    if theme is None:
        return
    for role in roles:
        if role not in theme._roles and not _scoped_role(element, role):
            raise ThemeError(f"as_role({role!r}): theme {theme.name!r} has no role {role!r}"
                             f"{role_hint(role, theme._roles)}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
