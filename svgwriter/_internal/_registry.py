"""
Name registries (built-in and user entries, plugins from entry points) and method decorators.
"""

from __future__ import annotations

import builtins
import difflib
import functools
import sys
import warnings
from collections.abc import Callable, Iterator
from typing import Any, Concatenate, Generic, TypeVar, overload

from ._constants import ENTRY_POINT_PREFIX, LIST_ALL_NAMES, SUGGESTIONS
from ._errors import UnknownMemberError, UnknownNameError
from ._generation import bump
from ._pictured import Pictured
from ._typing import P

__all__ = ["Catalog", "Registry", "chainable", "owner_of"]

T = TypeVar("T")
S = TypeVar("S")

REGISTRIES: list[Registry[Any]] = []


def owner_of(item: object) -> str:
    """Where *item* is defined, as ``module.qualname``, or what it is for an instance."""
    qualname = getattr(item, "__qualname__", None)
    if qualname is None:
        return f"a {type(item).__name__} ({item!r})"
    return f"{getattr(item, '__module__', None) or '?'}.{qualname}"


def _module_of(item: object) -> str:
    """The module *item* or its class is defined in."""
    module = getattr(item, "__module__", None)
    return module if isinstance(module, str) else type(item).__module__


def _origin() -> str:
    """The module of the nearest caller outside this file, any registry's own methods and ``__init_subclass__``.

    A class that registers itself when defined (a ``Format`` subclass) is owned by the module defining it, not
    by the base class whose hook made the call.
    """
    frame = sys._getframe(1)
    while frame is not None and (frame.f_code.co_filename == __file__ or isinstance(frame.f_locals.get("self"), Registry)
                                 or frame.f_code.co_name == "__init_subclass__"):
        frame = frame.f_back
    return frame.f_globals.get("__name__", "?") if frame is not None else "?"


def importing_library(item: object) -> bool:
    """Whether *item* comes from an svgwriter module that is being imported right now (a built-in entry)."""
    import sys

    module = getattr(item, "__module__", None) or type(item).__module__
    if not isinstance(module, str) or not (module == "svgwriter" or module.startswith("svgwriter.")):
        return False
    spec = getattr(sys.modules.get(module), "__spec__", None)
    return bool(getattr(spec, "_initializing", False))


class Registry(Generic[T], Pictured):
    """Entries of one kind by name: built-in ones, and user ones that add to or replace them.

    Every registry works the same way: :meth:`register` as a decorator (bare or with ``name=`` and
    ``replace=``) or a call, :meth:`list`, :meth:`get` and :meth:`unregister`. A taken name raises an error
    naming its owner, an unknown one an :class:`UnknownNameError` with the closest names. Packages add
    entries through the ``svgwriter.<kind>`` entry-point group (see :attr:`group`), loaded the first time a
    name is not found or the registry is listed.

    Parameters
    ----------
    kind : str
        What the entries are, for messages and the entry-point group (``"theme"``).
    builtins : callable, optional
        Imports the built-in entries; called once, before the first lookup or registration. Defaults to
        None, for registries filled at import time.
    group : str, optional
        The entry-point group plugins register into. Defaults to None, which is ``"svgwriter.<kind>"``.
    adds : str, optional
        What adds an entry, for the unknown-name message (``"svg.registry.theme"``). Defaults to None,
        which is ``"svg.registry.<kind>"``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "paper" in svg.registry.theme.list(), svg.registry.theme.group
    (True, 'svgwriter.theme')
    """

    def __svgwriter__(self) -> Any:
        """A catalog sheet: each entry's name under a sample of it (``doc.add(svg.registry.effect)``, notebook display)."""
        from ._previews import registry_picture

        return registry_picture(self)

    def __init__(self, kind: str, builtins: Callable[[], object] | None = None, *, group: str | None = None,
                 adds: str | None = None) -> None:
        self.kind = kind
        self.group = group or ENTRY_POINT_PREFIX + kind
        self.adds = adds or f"svg.registry.{kind}"
        self.builtins: dict[str, T] = {}
        self.user: dict[str, T] = {}
        self._load_builtins = builtins
        self._plugins_loaded = False
        self._loading = False
        self.renamed: dict[str, str] = {}
        """Former built-in names and their current ones, named by the unknown-name error; a value with ``=`` is
        the whole new spelling (``"theme='paper', color_scheme='dark'"``)."""
        self.origins: dict[str, str] = {}
        """The module that registered each built-in entry, by name."""
        self._user_origins: dict[str, str] = {}
        REGISTRIES.append(self)

    @overload
    def register(self, item: T, /, *, name: str | None = None, replace: bool = False) -> T: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False) -> Callable[[T], T]: ...

    def register(self, item: T | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> T | Callable[[T], T]:
        """Register *item*, or return a decorator that does.

        Parameters
        ----------
        item : object, optional
            The entry. Given when used as a bare decorator or a call.
        name : str, optional
            The name. Defaults to None, which takes the item's ``__name__`` (functions and classes) or
            ``name`` (themes, presets).
        replace : bool, optional
            Replace an entry already registered under the name, a built-in one included. Defaults to False.

        Returns
        -------
        object
            The registered entry, or a decorator that registers and returns it.

        Raises
        ------
        ValueError
            If the name is taken and `replace` is False (the message names the owner), or is a method of the
            catalogs (``show``, ``list``, ``get``, ``find``, ``swatches``, ...), which would hide the entry.
        """

        def decorate(entry: T) -> T:
            label = name or self._name_of(entry)
            return self._add(label, self._prepare(label, entry), replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def _name_of(self, item: object) -> str:
        """The name *item* registers under when none is given."""
        label = getattr(item, "__name__", None) or getattr(item, "name", None)
        if not isinstance(label, str):
            raise TypeError(f"{self.kind} {item!r} has no name; pass name=")
        return label

    def _owner(self, name: str, item: T) -> str:
        """Who defined the entry *item* under *name*, for the taken-name message: ``module.qualname``, the module
        that registered a built-in instance, or what it is."""
        if getattr(item, "__qualname__", None) is None and self.builtins.get(name) is item and name in self.origins:
            return self.origins[name]
        return owner_of(item)

    def _prepare(self, name: str, item: T) -> T:
        """Check *item* and return what is stored under *name* (the item itself unless a kind wraps it)."""
        return item

    def _add(self, name: str, item: T, *, replace: bool = False) -> T:
        """Store *item* under *name*; a taken name raises ValueError naming its owner unless *replace*.

        A library entry registered while its module is being imported (one imported for another registry
        included, before or after it sets off the loading of the built-ins), or by the registry's own loader of
        built-ins, is stored as built in with them.
        """
        if not name.startswith("_") and hasattr(Catalog, name):
            raise ValueError(f"{self.kind} name {name!r} is reserved: it is a method of the catalog "
                             f"(svg.<catalog>.{name}), so the entry could not be reached as an attribute; pick another name")
        if (self._loading or importing_library(item)) and name not in self.builtins:
            return self._add_builtin(name, item, origin=_origin())
        self._builtins()
        current = self.user.get(name, self.builtins.get(name))
        if current is not None and not replace:
            built_in = name in self.builtins and name not in self.user
            owner = self._owner(name, current)
            raise ValueError(f"{self.kind} {name!r} is already registered by {owner}{' (built in)' if built_in else ''}; "
                             "pass replace=True to replace it")
        self.user[name] = item
        self._user_origins[name] = _origin()
        bump()
        return item

    def _add_builtin(self, name: str, item: T, *, origin: str | None = None) -> T:
        """Store a built-in entry, noting the module that registered it."""
        self.builtins[name] = item
        self.origins[name] = origin or _origin()
        return item

    def seal(self) -> None:
        """Make every entry registered so far a built-in one (called once the built-ins are imported)."""
        self.builtins.update(self.user)
        self.origins.update({name: self._user_origins.get(name) or _module_of(item) for name, item in self.user.items()})
        self.user.clear()
        self._user_origins.clear()

    def unregister(self, name: str) -> T:
        """Remove the entry registered as *name* and return it; a replaced built-in comes back.

        Parameters
        ----------
        name : str
            The registered name.

        Returns
        -------
        object
            The removed entry.

        Raises
        ------
        UnknownNameError
            If nothing is registered under *name*, or it is built in (built-ins are replaced, not removed).
        """
        self._builtins()
        if name not in self.user:
            if name in self.builtins:
                raise UnknownNameError(f"{self.kind} {name!r} is built in; replace it with replace=True instead")
            raise self._missing(name)
        try:
            return self.user.pop(name)
        finally:
            bump()

    def get(self, name: str) -> T:
        """The entry registered as *name*: the user's if one replaced it, else the built-in.

        Parameters
        ----------
        name : str
            The registered name.

        Returns
        -------
        object
            The entry.

        Raises
        ------
        UnknownNameError
            If nothing has that name; the message suggests the closest names.
        """
        found = self.find(name)
        if found is None:
            raise self._missing(name)
        return found

    def find(self, name: str, *, plugins: bool = True) -> T | None:
        """The entry registered as *name*, or None; *plugins* loads the entry points on a miss."""
        self._builtins()
        for attempt in range(2):
            if name in self.user:
                return self.user[name]
            if name in self.builtins:
                return self.builtins[name]
            if attempt or not plugins or not self._plugins():
                return None
        return None

    def list(self) -> builtins.list[str]:
        """Every registered name: built-in ones first, then the ones registered since.

        Returns
        -------
        list of str
            The names.
        """
        return self._names(plugins=True)

    def _names(self, *, plugins: bool) -> builtins.list[str]:
        """Every name, loading the entry points first when *plugins* is True."""
        self._builtins()
        if plugins:
            self._plugins()
        return [*self.builtins, *(name for name in self.user if name not in self.builtins)]

    def _unknown(self, name: str) -> str:
        """The message for an unknown *name*: the closest names (or the first names and how many), and what adds one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.effect._unknown("neonn")
        "unknown effect 'neonn'; did you mean 'neon'? (svg.registry.effect adds one)"
        """
        if name in self.renamed and name not in self.user:
            now = self.renamed[name]
            if "=" in now:
                return f"{self.kind} {name!r} is now {now}"
            return f"unknown {self.kind} {name!r}; it is now {now!r}"
        names = self.list()
        close = difflib.get_close_matches(name, names, n=SUGGESTIONS)
        hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
        if not close and 0 < len(names) <= LIST_ALL_NAMES:
            hint = f"; it is one of {', '.join(map(repr, names))}"
        elif not close and names:
            hint = f"; there are {len(names)}, among them {', '.join(map(repr, names[:LIST_ALL_NAMES]))}"
        return f"unknown {self.kind} {name!r}{hint} ({self.adds} adds one)"

    def _missing(self, name: str, *, attribute: bool = False) -> UnknownNameError:
        """The error every lookup of an unknown *name* raises (``get``, ``unregister``, attribute access).

        It is a ``KeyError`` and a ``ValueError``; read as an *attribute* (``svg.icons.hart``) it is the
        :class:`~svgwriter.errors.UnknownMemberError` subclass, also an ``AttributeError``.
        """
        return (UnknownMemberError if attribute else UnknownNameError)(self._unknown(name))

    def state(self) -> dict[str, T]:
        """A copy of the user entries, for :meth:`restore`."""
        return dict(self.user)

    def restore(self, state: dict[str, T]) -> None:
        self.user = dict(state)
        bump()

    def _builtins(self) -> None:
        load, self._load_builtins = self._load_builtins, None
        if load is not None:
            self._loading = True
            try:
                load()
            finally:
                self._loading = False
            self.seal()

    def _plugins(self) -> bool:
        """Load the entry points of :attr:`group` once; whether this call loaded them."""
        if self._plugins_loaded:
            return False
        self._plugins_loaded = True
        from importlib.metadata import entry_points

        for point in entry_points(group=self.group):
            before = len(self.user)
            try:
                loaded = point.load()
                if len(self.user) == before and point.name not in self.user:
                    self.register(loaded, name=point.name)
            except Exception as error:
                warnings.warn(f"{self.kind} plugin {point.name!r} ({point.value}) failed to load: {error}",
                              RuntimeWarning, stacklevel=3)
        return True

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and self.find(name) is not None

    def __iter__(self) -> Iterator[str]:
        return iter(self.list())

    def __len__(self) -> int:
        return len(self.list())

    def __repr__(self) -> str:
        return f"<{self.kind} registry: {', '.join(self.list())}>"


class Catalog(Generic[T], Pictured):
    """A read-only view of a registry: the entries by name, built-in and registered ones alike.

    Catalogs (``svg.themes``, ``svg.renderers``) look entries up; adding one goes through the registry
    under ``svg.registry.<kind>``. An entry is also an attribute (``svg.themes.default.dark``).

    Parameters
    ----------
    registry : Registry
        The registry viewed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.themes.get("paper") is svg.themes.paper is svg.registry.theme.get("paper")
    True
    >>> "paper" in svg.themes, hasattr(svg.themes, "register")
    (True, False)
    """

    def __svgwriter__(self) -> Any:
        """The catalog sheet of the registry it views (``doc.add(svg.themes)``, notebook display)."""
        return self._registry.__svgwriter__()

    def __init__(self, registry: Registry[T]) -> None:
        self._registry = registry

    def get(self, name: str) -> T:
        """The entry named *name*.

        Parameters
        ----------
        name : str
            The entry's name.

        Returns
        -------
        object
            The entry.

        Raises
        ------
        UnknownNameError
            No entry has that name; the message lists the closest names.

        See Also
        --------
        find : The same lookup, returning None for an unknown name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.get("default").dark is svg.themes.default.dark
        True
        """
        return self._registry.get(name)

    def find(self, name: str) -> T | None:
        """The entry named *name*, or None.

        Parameters
        ----------
        name : str
            The entry's name.

        Returns
        -------
        object or None
            The entry, or None when no entry has that name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.find("no-such-theme") is None
        True
        """
        return self._registry.find(name)

    def list(self) -> builtins.list[str]:
        """Every name, built-in and registered.

        Returns
        -------
        list of str
            The entry names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> "paper" in svg.themes.list()
        True
        """
        return self._registry.list()

    def swatches(self) -> Any:
        """A sheet of every entry with its name, as a document (``doc.add(svg.themes.swatches())``).

        Returns
        -------
        Document
            The sheet; a notebook shows it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.themes.swatches().width > 0
        True
        """
        from ._presets import catalog_sheet

        return catalog_sheet(self._registry)

    def __getattr__(self, name: str) -> T:
        if name.startswith("_"):
            raise AttributeError(name)
        found = self._registry.find(name)
        if found is None:
            raise self._registry._missing(name, attribute=True)
        return found

    def __dir__(self) -> builtins.list[str]:
        return sorted({*object.__dir__(self), *(n for n in self._registry.list() if n.isidentifier())})

    def __contains__(self, name: object) -> bool:
        return name in self._registry

    def __iter__(self) -> Iterator[str]:
        return iter(self._registry)

    def __len__(self) -> int:
        return len(self._registry)

    def __repr__(self) -> str:
        return f"<{self._registry.kind} catalog: {', '.join(self.list())}>"


def chainable(method: Callable[Concatenate[S, P], object]) -> Callable[Concatenate[S, P], S]:
    """Make *method* return ``self`` so calls can be chained."""

    @functools.wraps(method)
    def wrapper(self: S, /, *args: P.args, **kwargs: P.kwargs) -> S:
        method(self, *args, **kwargs)
        return self

    return wrapper

