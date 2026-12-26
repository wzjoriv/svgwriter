"""
Listing a theme's keys: ``theme.keys()``, ``theme.explain(key)`` and ``Theme.check(path)``; mixed into ``Theme``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ..color.color import Color
from ._constants import FONT_TABLES, REFERENCE_RE
from ._standard import standard

if TYPE_CHECKING:
    from ...types import PathLike
    from ._check import Problem
    from .theme import Theme

__all__ = ["KeyRow", "ThemeKeys"]

_SECTIONS = ("palette", "fonts", "dimensions", "motion", "roles")
_DATA = "data"


@dataclass(frozen=True)
class KeyRow:
    """One key of a theme, as :meth:`Theme.keys <vecscript.Theme.keys>` lists it.

    Attributes
    ----------
    key : str
        The full key: ``"palette.primary"``, ``"dimensions.code.padding"``, ``"roles.box.fill"``.
    kind : str
        What it holds: ``"color"``, ``"length"``, ``"number"``, ``"choice"``, ``"css"`` (a role property), ...
    written : object
        The source as written: a literal, a ``{reference}`` or an ``=`` expression.
    value : object
        What it resolves to.
    origin : str
        Where the value comes from: the theme that sets it, or the built-in file that declares it
        (``"default"``, ``"library/code"``).
    note : str
        What the key does, from the built-in ``[schema]``; empty when none is declared.

    Examples
    --------
    >>> import vecscript as vs
    >>> row = vs.themes.paper.keys("dimensions.code.radius")[0]
    >>> row.written, row.value, row.origin
    ('={dimensions.radius} - 2', 6, 'library/code')
    """

    key: str
    kind: str
    written: object
    value: object
    origin: str
    note: str

    @property
    def is_formula(self) -> bool:
        """Whether the value is worked out from others: a reference or an expression."""
        return isinstance(self.written, str) and ("{" in self.written or self.written.lstrip().startswith("="))


def _plain(value: object) -> object:
    return value.hex if isinstance(value, Color) else value


def _sources(theme: Theme, section: str) -> dict[str, object]:
    """Every key of *section* of *theme* and its source, by the key below the section."""
    if section == "palette":
        return dict(theme.palette.sources)
    if section == "dimensions":
        return dict(theme._dimension_sources)
    if section == "motion":
        return dict(theme._motion_sources)
    if section == _DATA:
        return dict(theme._data_sources)
    if section == "fonts":
        fonts = theme.fonts.to_dict()
        found: dict[str, object] = {"family": fonts["family"], "monospace": fonts["monospace"]}
        for table in FONT_TABLES:
            found.update({f"{table}.{key}": value for key, value in fonts[table].items()})  # type: ignore[attr-defined]
        return found
    from ._resolve import role_source

    found = {}
    for role, source in theme.roles.sources.items():
        for prop, raw in role_source(theme, f"roles.{role}", source).items():
            found[f"{role}.{prop}"] = raw
    return found


def _value(theme: Theme, section: str, key: str) -> object:
    if section == "palette":
        return theme.palette[key]
    if section == "dimensions":
        return theme.dimensions[key]
    if section == "motion":
        return theme.motion[key]
    if section == _DATA:
        return theme.data[key]
    if section == "fonts":
        return theme.fonts.lookup(key)
    role, _, prop = key.rpartition(".")
    if prop in ("effect", "path-effect", "path_effect"):
        found = theme.effect(role) if prop == "effect" else theme.path_effect(role)
        return None if found is None else dict(found)
    return theme.style(role).get(prop, theme.attributes(role).get(prop))


def _data_kind(value: object) -> str:
    """The kind a key of your own holds: ``"length"``, ``"number"``, ``"text"``, ``"boolean"`` or ``"list"``."""
    from ..units.lengths import Length

    if isinstance(value, Length):
        return "length"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return "list" if isinstance(value, tuple) else "text"


def _same(first: object, second: object) -> bool:
    if callable(first) or callable(second):
        return first is second
    try:
        return bool(first == second)
    except (TypeError, ValueError):
        return False


class ThemeKeys:
    """``keys``, ``explain`` and ``check``; mixed into :class:`~vecscript.Theme`."""

    __slots__ = ()

    def _origin(self, section: str, key: str, source: object) -> str:
        theme: Theme = self  # type: ignore[assignment]
        parent = theme._parent()
        seen = 0
        while parent is not None and seen < 32:
            if not _same(_sources(parent, section).get(key, object()), source):
                return theme.name
            theme, parent, seen = parent, parent._parent(), seen + 1
        base = standard()
        defaults: Mapping[str, Any] = {"palette": base.palette, "dimensions": base.dimensions, "motion": base.motion}.get(
            section, {})
        if section in defaults or section in ("palette", "dimensions", "motion"):
            if key in defaults and _same(defaults[key], source):
                return base.owners.get(f"{section}.{key}", "default")
            return theme.name
        if section == "roles":
            role, _, prop = key.rpartition(".")
            standard_role = base.roles.get(role, {})
            if prop in standard_role and _same(standard_role[prop], source):
                return base.owners.get(f"roles.{role}", "default")
            return theme.name
        return "default" if theme.name == "default" else theme.name

    def keys(self, prefix: str | None = None) -> list[KeyRow]:
        """Every key of the theme: what is written, what it resolves to, where it comes from and what it does.

        Parameters
        ----------
        prefix : str, optional
            Only keys starting with it: ``"dimensions.code"``, ``"palette"``, ``"roles.box"``. Defaults to None,
            every key.

        Returns
        -------
        list of KeyRow
            The rows, section by section (palette, fonts, dimensions, motion, roles), then the keys of your own
            tables (see :attr:`data`), named as references write them (``frame.size``).

        Examples
        --------
        >>> import vecscript as vs
        >>> [(row.key, row.value) for row in vs.themes.default.keys("dimensions.code")]
        [('dimensions.code.padding', 12), ('dimensions.code.radius', 6), ('dimensions.code.line_height', 1.5), ('dimensions.code.gutter_gap', 1.5)]
        >>> row = vs.themes.paper.keys("palette.primary")[0]
        >>> row.value, row.origin, row.kind
        ('#8c4a2f', 'paper', 'color')
        """
        theme: Theme = self  # type: ignore[assignment]
        schema = standard().schema
        rows: list[KeyRow] = []
        for section in _SECTIONS:
            if prefix is not None and not (section.startswith(prefix) or prefix.startswith(section)):
                continue
            for key, source in _sources(theme, section).items():
                full = f"{section}.{key}"
                if prefix is not None and not full.startswith(prefix):
                    continue
                spec = schema.get(full)
                kind = spec.kind if spec is not None else {"palette": "color", "roles": "css", "fonts": "font"}.get(
                    section, "")
                rows.append(KeyRow(full, kind, _plain(source) if not callable(source) else source,
                                   _plain(_value(theme, section, key)), self._origin(section, key, source),
                                   spec.note if spec is not None else ""))
        for key, source in _sources(theme, _DATA).items():
            if prefix is None or key.startswith(prefix):
                value = _value(theme, _DATA, key)
                rows.append(KeyRow(key, _data_kind(value), source, value, self._origin(_DATA, key, source), ""))
        return rows

    def explain(self, key: str) -> str:
        """How *key* gets its value: what is written, each reference it uses, and the result.

        Parameters
        ----------
        key : str
            The full key, such as ``"dimensions.code.radius"`` or ``"roles.card.rx"``.

        Returns
        -------
        str
            One line per key in the chain, the asked key first.

        Raises
        ------
        ThemeError
            If the theme has no such key; the message suggests close ones.

        Examples
        --------
        >>> import vecscript as vs
        >>> print(vs.themes.default.explain("dimensions.code.radius"))
        dimensions.code.radius = ={dimensions.radius} - 2 = 6  (library/code)
          dimensions.radius = 8  (default)
        """
        rows = {row.key: row for row in self.keys()}
        if key not in rows:
            raise ThemeError(f"theme {self.name!r} has no key {key!r}{suggest(key, rows)}")  # type: ignore[attr-defined]
        lines: list[str] = []

        def add(name: str, depth: int, seen: tuple[str, ...]) -> None:
            row = rows[name]
            written = row.written
            result = "" if not row.is_formula else f" = {row.value}"
            shown = written if row.is_formula else row.value
            lines.append(f"{'  ' * depth}{name} = {shown}{result}  ({row.origin})")
            if isinstance(written, str) and name not in seen:
                for path in REFERENCE_RE.findall(written):
                    if path in rows:
                        add(path, depth + 1, (*seen, name))
                    elif path.startswith("fonts."):
                        lines.append(f"{'  ' * (depth + 1)}{path} = {self.fonts.lookup(path.removeprefix('fonts.'))}")  # type: ignore[attr-defined]

        add(key, 0, ())
        return "\n".join(lines)

    @classmethod
    def check(cls, path: PathLike) -> list[Problem]:
        """Every problem of a theme file at once, without stopping at the first.

        Parameters
        ----------
        path : str or os.PathLike
            The theme file.

        Returns
        -------
        list of Problem
            One per bad key: invalid TOML, unknown keys (with the closest names), values of the wrong kind or out of
            range, unknown references, cycles, and keys that use a key with an error ("uses palette.x, which has
            an error"). Empty when the file is fine.

        See Also
        --------
        open : Reads the file, stopping at its first problem.

        Examples
        --------
        >>> import vecscript as vs, tempfile, pathlib
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "brand.toml"
        ...     _ = path.write_text('[palette]\\nprimary = "#ff"\\naccent = "{palette.primary}"\\n'
        ...                         '[dimensions]\\nradiuss = 4\\n')
        ...     for problem in vs.Theme.check(path):
        ...         print(problem)
        palette.primary: invalid hex color: '#ff'
        palette.accent: uses palette.primary, which has an error
        dimensions.radiuss: unknown key; did you mean 'radius' or 'code.radius' or 'callout.radius'?
        """
        from ._check import check_file

        return check_file(path)
