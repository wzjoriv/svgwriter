"""
``Palette``: named color roles, each a literal, a reference, an expression or a function of the palette; colors
may be grouped (``tiger.base``, ``tiger.shade``).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ..._internal._pictured import Pictured
from ...errors import ThemeError
from ..color.color import Color, as_color
from ._constants import PALETTE_BASE, REFERENCE_RE
from ._cycles import Resolving
from ._expression import evaluate, is_expression
from ._palette import dotted_tables, flat_palette, merged_sources

if TYPE_CHECKING:
    from ...types import PaletteSource

__all__ = ["Palette", "PaletteGroup"]


class Palette(Mapping[str, Color], Pictured):
    """Immutable color roles, resolved once from literals, references, expressions and functions.

    Parameters
    ----------
    sources : mapping of str to color or str or callable or mapping
        Each role's source: a color (``"#0f766e"``, ``"navy"``, a :class:`~vecscript.Color`), a
        reference to another role written ``"{palette.name}"``, an expression marked
        with a leading ``=`` such as ``"=lighten({palette.primary}, 0.2)"`` (see the Themes guide), or a function that receives
        this palette and returns a color (``lambda p: p.foreground.mix(p.background, 0.3)``). A mapping is a
        group of colors: ``{"tiger": {"base": "#ff9a2e", "shade": "#f07f1a"}}`` gives ``tiger.base`` and
        ``tiger.shade`` (the same as those dotted names). Groups nest.

    Raises
    ------
    ThemeError
        If a reference names a missing role, references form a cycle or nest too deeply, an
        expression is malformed, a value is not a color, or a name is both a color and a group that has its own
        ``base``.

    See Also
    --------
    Theme : Combines a palette with fonts and role styles.

    Notes
    -----
    Sources are kept, so :meth:`replace` derives again: replacing ``foreground`` also changes
    every role computed from it. Roles read as attributes (``palette.primary``) or keys.

    A group's own color is its ``base``: ``palette["tiger"]``, ``{palette.tiger}`` and the paint name ``"tiger"``
    all give ``tiger.base``, so a color can grow into a group without changing what names it. Keys and iteration
    give the full dotted names (``"tiger.base"``). The attribute of a group gives a :class:`PaletteGroup`
    (``palette.tiger.shade``), whose keys are the names inside it.

    Examples
    --------
    >>> from vecscript.model.theme import Palette
    >>> p = Palette({"ink": "#000000", "paper": "white", "line": lambda p: p.ink.mix(p.paper, 0.5)})
    >>> p.line.hex
    '#808080'
    >>> p.replace(ink="#ff0000").line.hex
    '#ff8080'
    >>> Palette({"ink": "navy", "label": "=readable({palette.ink})"}).label.hex
    '#ffffff'
    >>> cat = Palette({"tiger": {"base": "#ff9a2e", "shade": "=darken({palette.tiger}, 0.1)"}})
    >>> cat["tiger"].hex, cat.tiger.shade.hex, list(cat)
    ('#ff9a2e', '#fa8100', ['tiger.base', 'tiger.shade'])
    """

    __slots__ = ("_groups", "_outside", "_resolving", "_sources", "_values")

    @classmethod
    def _linked(cls, sources: Mapping[str, PaletteSource | Mapping[str, Any]],
                outside: Callable[[str], object] | None) -> Palette:
        """A palette whose references outside ``palette`` go to *outside*, as a theme's palette reads its own tables."""
        palette = cls.__new__(cls)
        palette._setup(sources, outside)
        return palette

    def __vecscript__(self) -> Any:
        """A chip, name and hex value for every color (``doc.add(palette)``, notebook display)."""
        from ..._internal._previews import palette_picture

        return palette_picture(self)

    def __init__(self, sources: Mapping[str, PaletteSource | Mapping[str, Any]]) -> None:
        self._setup(sources, None)

    def _setup(self, sources: Mapping[str, PaletteSource | Mapping[str, Any]],
               outside: Callable[[str], object] | None) -> None:
        """Resolve *sources*; *outside* gives the references to other sections of a theme (its tables of your own)."""
        self._outside = outside
        flat = flat_palette(sources)
        groups = dotted_tables(flat)
        for name in [name for name in flat if name in groups]:
            if f"{name}.{PALETTE_BASE}" in flat:
                raise ThemeError(f"palette: {name!r} is both a color and a group whose own color is "
                                 f"{name}.{PALETTE_BASE}; give the color once")
        self._sources: dict[str, PaletteSource] = {
            f"{name}.{PALETTE_BASE}" if name in groups else name: source for name, source in flat.items()}
        self._groups = groups
        self._values: dict[str, Color] = {}
        self._resolving = Resolving()
        for name in self._sources:
            self._resolve(name)

    def _key(self, name: str) -> str:
        """The source key *name* stands for: itself, or a group's ``base``."""
        if name in self._sources:
            return name
        if name in self._groups:
            base = f"{name}.{PALETTE_BASE}"
            if base in self._sources:
                return base
            inside = ", ".join(key for key in self._sources if key.startswith(f"{name}."))
            raise ThemeError(f"palette group {name!r} has no {PALETTE_BASE} color; name one of {inside}")
        raise ThemeError(f"unknown palette role {name!r}{suggest(name, [*self._sources, *sorted(self._groups)])}")

    def _resolve(self, name: str) -> Color:
        if name in self._values:
            return self._values[name]
        key = self._key(name)
        if key not in self._values:
            with self._resolving.entering(f"palette.{key}"):
                self._values[key] = self._evaluate(key, self._sources[key])
        return self._values[key]

    def _reference(self, name: str, path: str) -> Any:
        section, _, key = path.partition(".")
        if section == "palette" and key in self:
            return self._resolve(key)
        if section != "palette" and self._outside is not None:
            return self._outside(path)
        raise ThemeError(f"palette.{name}: unknown reference {{{path}}}")

    def _evaluate(self, name: str, source: PaletteSource) -> Color:
        if callable(source):
            try:
                return as_color(source(self))
            except AttributeError as error:
                raise ThemeError(f"palette.{name}: {error}") from None
        if isinstance(source, str) and (whole := REFERENCE_RE.fullmatch(source.strip())) is not None:
            return self._reference(name, whole.group(1))
        if isinstance(source, str) and is_expression(source):
            source = evaluate(source, lambda path: self._reference(name, path), f"palette.{name}")  # type: ignore[assignment]
            if isinstance(source, bool) or not isinstance(source, (str, Color)):
                raise ThemeError(f"palette.{name}: expected a color, got {source!r}")
        try:
            return as_color(source)
        except (TypeError, ValueError) as error:
            raise ThemeError(f"palette.{name}: {error}") from None

    @property
    def sources(self) -> Mapping[str, PaletteSource]:
        """Each role's source as given: literals, references and functions.

        Examples
        --------
        >>> from vecscript.model.theme import Palette
        >>> Palette({"a": "red", "b": "{palette.a}"}).sources["b"]
        '{palette.a}'
        """
        return dict(self._sources)

    def replace(self, **sources: PaletteSource | Mapping[str, Any] | None) -> Palette:
        """A new palette with some sources replaced or added; derived roles follow.

        Parameters
        ----------
        **sources : color or str or callable or mapping or None
            The roles to replace or add, by name; None removes a role, or a whole group. A mapping merges into
            the group of that name key by key, and a color given for a group sets its ``base``.

        Returns
        -------
        Palette
            The merged palette.

        Examples
        --------
        >>> from vecscript.model.theme import Palette
        >>> Palette({"a": "red", "b": "{palette.a}"}).replace(a="blue").b.hex
        '#0000ff'
        >>> cat = Palette({"tiger": {"base": "orange", "shade": "chocolate"}})
        >>> list(cat.replace(tiger={"light": "moccasin"}).tiger), list(cat.replace(tiger=None))
        (['base', 'shade', 'light'], [])
        """
        return Palette._linked(merged_sources(self._sources, sources), self._outside)

    def __getitem__(self, name: str) -> Color:
        return self._resolve(name)

    def get(self, name: str, default: Any = None) -> Any:
        """The color *name*, or *default* when the palette has none of that name.

        Examples
        --------
        >>> from vecscript.model.theme import Palette
        >>> Palette({"ink": "black"}).get("paper", "white")
        'white'
        """
        return self[name] if name in self else default

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self._attribute(name)

    def _attribute(self, name: str) -> Any:
        """An attribute of a palette or group: the group *name* when there is one, else the color *name*."""
        if name in self._groups:
            return PaletteGroup(self, name)
        try:
            return self[name]
        except ThemeError as error:
            if name in self._sources:
                raise
            raise AttributeError(str(error)) from None

    def __contains__(self, name: object) -> bool:
        return name in self._sources or (name in self._groups and f"{name}.{PALETTE_BASE}" in self._sources)

    def __iter__(self) -> Iterator[str]:
        return iter(self._sources)

    def __len__(self) -> int:
        return len(self._sources)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Palette):
            return NotImplemented
        return {k: v.hex for k, v in self.items()} == {k: v.hex for k, v in other.items()}

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return "Palette({" + ", ".join(f"{k!r}: {v.hex!r}" for k, v in self.items()) + "})"


class PaletteGroup(Mapping[str, Color], Pictured):
    """The colors of one group of a :class:`Palette`, named inside the group: ``palette.tiger``.

    Parameters
    ----------
    palette : Palette
        The palette holding the group.
    name : str
        The group's dotted name (``"tiger"``, ``"chart.series"``).

    Raises
    ------
    ThemeError
        If *palette* has no group *name*.

    See Also
    --------
    Palette : Where groups come from.

    Notes
    -----
    The keys are the names below the group (``"base"``, ``"shade"``, ``"eye.iris"``), each a color; a subgroup's
    name gives its ``base``, its attribute the subgroup. Shown in a notebook, a group draws its chips.

    Examples
    --------
    >>> from vecscript.model.theme import Palette
    >>> cat = Palette({"tiger": {"base": "#ff9a2e", "shade": "#f07f1a", "eye": {"base": "navy", "shine": "white"}}})
    >>> tiger = cat.tiger
    >>> tiger.shade.hex, tiger["eye"].hex, tiger.eye.shine.hex
    ('#f07f1a', '#000080', '#ffffff')
    >>> list(tiger)
    ['base', 'shade', 'eye.base', 'eye.shine']
    """

    __slots__ = ("_name", "_palette")

    def __vecscript__(self) -> Any:
        """A chip, name and hex value for every color of the group (``doc.add(group)``, notebook display)."""
        from ..._internal._previews import palette_picture

        return palette_picture(self)

    def __init__(self, palette: Palette, name: str) -> None:
        if name not in palette._groups:
            raise ThemeError(f"palette has no group {name!r}{suggest(name, palette._groups)}")
        self._palette = palette
        self._name = name

    def __getitem__(self, name: str) -> Color:
        return self._palette[f"{self._name}.{name}"]

    def get(self, name: str, default: Any = None) -> Any:
        """The color *name* of the group, or *default* when it has none of that name.

        Examples
        --------
        >>> from vecscript.model.theme import Palette
        >>> cloud = Palette({"cloud": {"base": "white", "line": "lightblue"}}).cloud
        >>> cloud.get("line").hex, cloud.get("shade")
        ('#add8e6', None)
        """
        return self[name] if name in self else default

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self._palette._attribute(f"{self._name}.{name}")

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and f"{self._name}.{name}" in self._palette

    def __iter__(self) -> Iterator[str]:
        prefix = f"{self._name}."
        return (key.removeprefix(prefix) for key in self._palette._sources if key.startswith(prefix))

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __repr__(self) -> str:
        return f"PaletteGroup({self._name!r}, {{" + ", ".join(f"{k!r}: {v.hex!r}" for k, v in self.items()) + "})"
