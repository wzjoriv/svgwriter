"""
Writing themes as TOML: the entries that differ from the theme they extend, edited into the theme's own
file when it came from one, so comments, layout, references and expressions survive.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from ...errors import ThemeError
from ..attributes.style import Style
from ..color.color import Color, as_color
from ._constants import (
    DEFAULT_THEME,
    EFFECT_KEY,
    FILE_KEYS,
    FONT_TABLES,
    PACKAGE_KEYS,
    PALETTE_BASE,
    PATH_EFFECT_KEY,
)
from ._resolve import resolve_value
from ._specs import RolePaint, is_paint_spec, role_effect, role_paint, role_path_effect
from ._toml_read import parse_document, read_property
from .fonts import Fonts, family_data

if TYPE_CHECKING:

    from .theme import Theme

__all__ = ["theme_to_toml"]

_MISSING: Final = object()
TomlValue = str | int | float | list[float] | list[str] | dict[str, Any]


def _color(color: Color) -> str | list[float]:
    exact = Color.from_string(color.hex) == color
    return color.hex if exact else list(color.rgba)


def _plain(value: object) -> TomlValue:
    import tomlkit

    if isinstance(value, Mapping):
        table = tomlkit.inline_table()
        table.update({key: item if isinstance(item, bool) else _plain(item) for key, item in value.items()})
        return table  # type: ignore[return-value]
    if isinstance(value, Color):
        return _color(value)
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (str, int, float)):
        return value
    if isinstance(value, Sequence):
        return _color(as_color(value))  # type: ignore[arg-type]
    return str(value)


def _entry_value(entry: str | tuple[str, str]) -> str | dict[str, str]:
    """An ``extends`` entry as the file writes it: a name, or ``{theme = ..., color_scheme = ...}``."""
    return entry if isinstance(entry, str) else {"theme": entry[0], "color_scheme": entry[1]}


def _same(first: object, second: object) -> bool:
    if first is second:
        return True
    if callable(first) or callable(second):
        return False
    return bool(first == second)


class _Table:
    """A table of the document that is created on its first write."""

    __slots__ = ("_key", "_make", "_parent", "_table")

    def __init__(self, table: Any | None, make: Callable[[], Any], parent: _Table | None = None, key: str = "") -> None:
        self._table = table
        self._make = make
        self._parent = parent
        self._key = key

    def _prune(self) -> None:
        """Drop the table from its parent once it is empty, and the parent too once that is empty."""
        if self._table is not None and not len(self._table) and self._parent is not None \
                and self._parent._table is not None and self._key in self._parent._table:
            del self._parent._table[self._key]
            self._table = None
            self._parent._prune()

    def get(self, key: str) -> object:
        """The plain value the file holds for *key*, or None."""
        if self._table is None or key not in self._table:
            return None
        return self._table[key].unwrap()

    @property
    def exists(self) -> bool:
        """Whether the table is already in the document."""
        return self._table is not None

    def put(self, key: str, source: object, value: TomlValue, implicit: object = _MISSING, *, raw: bool = False) -> None:
        """Write *value* unless the file already holds *source* or leaving the key out gives *implicit*.

        A key the file holds whose new value is *implicit* (what the theme it extends gives) is removed, so it follows
        that theme again; a table left empty goes too. *raw* compares the file's value as written, not read as a
        theme property.
        """
        if self._table is not None and key not in self._table and key.replace("-", "_") in self._table:
            key = key.replace("-", "_")  # the file spells it path_effect
        if self._table is not None and key in self._table:
            try:
                written = self._table[key]
                written = written.unwrap() if hasattr(written, "unwrap") else written
                current = written if raw else read_property(key, key, written)
            except ThemeError:
                current = _MISSING
            if _same(current, source) or _same(current, value):
                return
            if implicit is not _MISSING and _same(implicit, source):
                del self._table[key]
                self._prune()
                return
        elif implicit is not _MISSING and _same(implicit, source):
            return
        if self._table is None:
            self._table = self._make()
        self._table[key] = value

    def child(self, key: str, *, super_table: bool = False) -> _Table:
        """The sub-table *key*, created (with its parent) on first write."""
        import tomlkit

        found = self._table.get(key) if self._table is not None else None

        def make() -> Any:
            if self._table is None:
                self._table = self._make()
            self._table[key] = tomlkit.table(is_super_table=super_table)
            return self._table[key]

        return _Table(found if isinstance(found, Mapping) else None, make, self, key)

    def role(self, name: str) -> _Table:
        """The table of role *name*, whether written ``[roles.a.b]`` or ``[roles."a.b"]``."""
        found = _find(self._table, name.split(".")) if self._table is not None else None
        direct = self._table is not None and found is not None and self._table.get(name) is found
        return _Table(found, lambda: self.child(name)._create(), self if direct else None, name)

    def _create(self) -> Any:
        if self._table is None:
            self._table = self._make()
        return self._table


def _find(table: Mapping[str, Any], parts: list[str]) -> Any | None:
    if not parts:
        return table
    for count in range(len(parts), 0, -1):
        found = table.get(".".join(parts[:count]))
        if isinstance(found, Mapping):
            result = _find(found, parts[count:])
            if result is not None:
                return result
    return None


def _write_palette(theme: Theme, base: Theme | None, palette: _Table) -> None:
    from ._standard import standard

    base_sources = base.palette.sources if base is not None else standard().palette
    sources = theme.palette.sources
    for key in sorted(sources, key=lambda name: "." in name):
        source = sources[key]
        value = _plain(theme.palette[key] if callable(source) else source)
        implicit = base_sources.get(key, base_sources.get(key.removesuffix(f".{PALETTE_BASE}"), _MISSING))
        _nested(palette, key).put(key.rpartition(".")[2], source, value, implicit)


def _nested(table: _Table, key: str) -> _Table:
    """The table holding the dotted *key*: ``tiger.shade`` lives in ``[palette.tiger]``."""
    for part in key.split(".")[:-1]:
        table = table.child(part, super_table=True)
    return table


def _write_fonts(theme: Theme, base: Theme | None, fonts: _Table) -> None:
    base_fonts = base.fonts if base is not None else Fonts()
    for key in ("family", "monospace"):
        value = family_data(getattr(theme.fonts, key))
        if not _same_files(fonts, key, value):
            fonts.put(key, value, value, family_data(getattr(base_fonts, key)))
    for key in FONT_TABLES:
        table, base_table = getattr(theme.fonts, key), getattr(base_fonts, key)
        entries = fonts.child(key)
        for name, value in table.items():
            entries.put(name, value, value, base_table.get(name, _MISSING))


def _same_files(fonts: _Table, key: str, value: object) -> bool:
    """Whether the file already lists the same font files (as written, often relative) for *key*."""
    current = fonts.get(key)
    if not isinstance(value, list) or not isinstance(current, list):
        return False
    return [Path(str(item)).name for item in current] == [Path(item).name for item in value]


def _role_properties(theme: Theme, source: object) -> Style:
    return Style(source(theme) if callable(source) else source)  # type: ignore[arg-type]


def _special(where: str, prop: str, raw: object) -> object:
    """An effect or paint written as a file holds it: a name or an inline table (a paint element is an error)."""
    if prop in (EFFECT_KEY, PATH_EFFECT_KEY):
        effect = (role_effect if prop == EFFECT_KEY else role_path_effect)(where, raw)
        return "none" if effect is None else effect.data()
    paint: RolePaint = role_paint(where, raw)
    return paint.data()


def _write_roles(theme: Theme, base: Theme | None, roles: _Table) -> None:
    from ._standard import standard

    base_roles = base.roles.sources if base is not None else standard().roles
    for name, source in theme.roles.sources.items():
        base_source = base_roles.get(name)
        table = roles.role(name)
        if source is base_source and not table.exists:
            continue
        base_properties = Style(base_source) if isinstance(base_source, Mapping) and not callable(source) else {}
        for prop, raw in _role_properties(theme, source).items():
            where = f"roles.{name}.{prop}"
            if prop in (EFFECT_KEY, PATH_EFFECT_KEY) or is_paint_spec(raw):
                value = _special(where, prop, raw)
                table.put(prop, value, _plain(value), base_properties.get(prop, _MISSING))
                continue
            value = resolve_value(theme, where, raw) if callable(raw) else raw
            table.put(prop, raw, _plain(value), base_properties.get(prop, _MISSING))


def _write_typed(theme: Theme, base: Theme | None, section: str, table: _Table) -> None:
    """Write the ``[motion]`` or ``[dimensions]`` sources that differ from *base*'s (or the standard set's)."""
    from ._standard import standard

    def sources(of: Theme) -> Mapping[str, object]:
        return of._motion_sources if section == "motion" else of._dimension_sources  # type: ignore[return-value]

    base_sources = sources(base) if base is not None else getattr(standard(), section)
    for key, value in sources(theme).items():
        table.put(key, value, _plain(value) if not isinstance(value, list) else value, base_sources.get(key, _MISSING))


def _write_motion(theme: Theme, base: Theme | None, motion: _Table) -> None:
    _write_typed(theme, base, "motion", motion)


def _write_data(theme: Theme, base: Theme | None, root: _Table, *, tables: bool) -> None:
    """Write the keys of your own that differ from *base*'s: the top-level ones, or with *tables* those in tables."""
    base_sources = base._data_sources if base is not None else {}
    for key, value in theme._data_sources.items():
        if ("." in key) == tables:
            _nested(root, key).put(key.rpartition(".")[2], value, value, base_sources.get(key, _MISSING),  # type: ignore[arg-type]
                                   raw=True)


def _drop_data(document: Any, theme: Theme) -> None:
    """Remove the keys of your own the file holds and the theme no longer has, and the tables they leave empty."""

    def drop(table: Any, prefix: str) -> None:
        for key in list(table):
            name = f"{prefix}{key}"
            if not prefix and key in FILE_KEYS | PACKAGE_KEYS:
                continue
            if isinstance(table[key], Mapping):
                drop(table[key], f"{name}.")
                if not len(table[key]):
                    del table[key]
            elif name not in theme._data_sources:
                del table[key]

    drop(document, "")


def theme_to_toml(theme: Theme) -> str:
    """Write *theme* as TOML; see :meth:`Theme.to_toml`."""

    import tomlkit

    loaded = theme._document is not None
    document = parse_document(theme._document) if loaded else tomlkit.document()
    base = theme._extends_theme
    scheme = theme._extends_scheme
    if base is None and isinstance(theme.extends, str):
        try:
            from .theme import themes

            base = themes.get(theme.extends)
        except KeyError:
            raise ThemeError(f"extends: unknown theme {theme.extends!r}") from None
        if scheme is not None:
            base = base.side(scheme)
    root = _Table(document, lambda: document)
    root.put("name", theme.name, theme.name, base.name if loaded and base is not None else _MISSING)
    if isinstance(theme.extends, tuple):
        entries = [_entry_value(entry) for entry in theme.extends]
        if not (loaded and "extends" in document and document["extends"].unwrap() == entries):
            document["extends"] = entries
    elif theme.extends is not None and scheme is not None:
        entry = _entry_value((theme.extends, scheme))
        if not (loaded and "extends" in document and document["extends"].unwrap() == entry):
            table = tomlkit.inline_table()
            table.update(entry)
            document["extends"] = table
    elif theme.extends is not None:
        root.put("extends", theme.extends, theme.extends, DEFAULT_THEME if loaded else _MISSING)
    if theme._label is not None:
        root.put("label", theme._label, theme._label, base.label if base is not None and base.name == theme.name
                 else _MISSING)
    _write_data(theme, base, root, tables=False)
    _write_palette(theme, base, root.child("palette", super_table=True))
    _write_fonts(theme, base, root.child("fonts", super_table=True))
    _write_motion(theme, base, root.child("motion"))
    _write_typed(theme, base, "dimensions", root.child("dimensions"))
    _write_roles(theme, base, root.child("roles", super_table=True))
    _write_data(theme, base, root, tables=True)
    _drop_data(document, theme)
    for scheme in ("dark", "light"):
        _write_side(theme, base, root, scheme)
    return tomlkit.dumps(document)


def _write_side(theme: Theme, base: Theme | None, root: _Table, scheme: str) -> None:
    """``dark = "name"`` for a side linked to a registered theme, else a ``[dark]`` table of what differs from
    this theme (``light`` the same way); ``dark = "none"`` when the theme drops the side the one it extends has."""
    from .theme import THEMES

    source = theme._dark_source if scheme == "dark" else theme._light_source
    base_source = None if base is None else base._dark_source if scheme == "dark" else base._light_source
    if source is None:
        over = base
        if over is None and theme.extends is None:
            from .theme import themes

            over = themes.get(DEFAULT_THEME)
        over_source = None if over is None else over._dark_source if scheme == "dark" else over._light_source
        if over_source is not None and root.get(scheme) is None:
            root.put(scheme, "none", "none")
        return
    if source == base_source and root.get(scheme) is None:
        return
    link = source.get("link")
    changes = {key: value for key, value in source.items() if key != "link"}
    if link is not None and not changes:
        name = link if isinstance(link, str) else link.name
        if isinstance(link, str) or THEMES.find(name, plugins=False) is link:
            root.put(scheme, name, name)
            return
    side = theme.side(scheme)
    own = theme.replace(dark="none", light="none")
    if isinstance(base_source, Mapping) and "link" not in base_source:
        inherited = {key: value for key, value in base_source.items() if key != "label"}
        own = own.replace(**{scheme: inherited}).side(scheme)
    table = root.child(scheme, super_table=True)
    if side.label != f"{theme.label} {scheme.title()}":
        table.put("label", side.label, side.label)
    _write_palette(side, own, table.child("palette", super_table=True))
    _write_fonts(side, own, table.child("fonts", super_table=True))
    _write_motion(side, own, table.child("motion"))
    _write_roles(side, own, table.child("roles", super_table=True))
