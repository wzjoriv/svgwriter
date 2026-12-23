"""
Platform backends: the interchangeable ways one capability (drawing, video) runs on this machine.

Each capability keeps its backends in a :class:`Backends` registry. A backend has a name, a title for messages,
a check of whether it can run here (``usable()``) and of what it can do (``supports(need)``). The one used is
chosen per call, else by the session setting (:meth:`Backends.use`), else automatically: the first usable
backend in the capability's order that supports what the call needs.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterator, Sequence
from contextvars import ContextVar, Token
from types import TracebackType
from typing import Any, Generic, Protocol, TypeVar

from .._registry import Catalog, Registry
from ._constants import BACKEND_MODULES, PUBLIC_REGISTRY

__all__ = ["BACKEND_KINDS", "BackendCatalog", "BackendUse", "Backends", "PlatformBackend", "backend_kinds"]


class PlatformBackend(Protocol):
    """What every platform backend has: a name, a title, and checks of where it runs and what it does."""

    @property
    def name(self) -> str:
        """The registered name (``"ffmpeg"``)."""
        ...

    @property
    def title(self) -> str:
        """The name messages use (``"skia-python"``)."""
        ...

    def usable(self) -> bool:
        """Whether automatic selection may pick it on this machine."""
        ...

    def supports(self, need: str) -> bool:
        """Whether it can do *need* (a capability's own words: ``"write .mp4"``, ``"pdf"``)."""
        ...


B = TypeVar("B", bound=PlatformBackend)
Choice = Any
"""A backend's name, a backend itself, or None for automatic selection."""

_UNSET: Any = object()
BACKEND_KINDS: list[Backends[Any]] = []
"""Every listed capability's registry of backends, in the order they were made."""


class BackendUse:
    """The session setting :meth:`Backends.use` made: in force at once, or only inside a ``with`` block.

    Called on its own the choice holds process-wide; used as a context manager it holds inside the block, in the
    current thread or async task, and the previous choice comes back on exit.
    """

    __slots__ = ("_backends", "_choice", "_previous", "_token")

    def __init__(self, backends: Backends[Any], choice: Choice) -> None:
        self._backends = backends
        self._choice = choice
        self._previous = backends._session[0]
        self._token: Token[Any] | None = None
        backends._session[0] = choice
        backends._switched()

    def __enter__(self) -> BackendUse:
        self._backends._session[0] = self._previous
        self._token = self._backends._scoped.set(self._choice)
        self._backends._switched()
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 traceback: TracebackType | None) -> None:
        if self._token is not None:
            self._backends._scoped.reset(self._token)
            self._token = None
            self._backends._switched()

    def __repr__(self) -> str:
        choice = self._choice if self._choice is None or isinstance(self._choice, str) else self._choice.name
        return f"<{self._backends.capability} backend: {choice or 'automatic'}>"


class Backends(Registry[B], Generic[B]):
    """The backends of one capability by name, and which one a call uses.

    A registry like the others (``register``, ``list``, ``get``, ``unregister``), plus the choice: per call
    (:meth:`resolve` with a name or a backend), for the session (:meth:`use`), else automatically in
    :attr:`order`, skipping backends that cannot run here or cannot do what the call needs.

    Parameters
    ----------
    kind : str
        The registry kind (``"video_backend"``), for messages and the entry-point group.
    builtins : callable, optional
        Imports the built-in backends on first use. Defaults to None.
    capability : str
        What the backends do, as messages and ``svgwriter doctor`` name it (``"video"``).
    order : sequence of str
        The automatic order, best first. Registered backends it does not name are tried after it, in the order
        they were registered.
    adds : str, optional
        What adds a backend, for the unknown-name message. Defaults to ``"svg.registry.<kind>"``.
    listed : bool, optional
        Whether ``svgwriter doctor`` lists the capability. Defaults to True.

    Examples
    --------
    >>> from dataclasses import dataclass
    >>> from svgwriter._internal._platform._backends import Backends
    >>> @dataclass(frozen=True)
    ... class Speaker:
    ...     name: str
    ...     title: str
    ...     here: bool
    ...     def usable(self) -> bool:
    ...         return self.here
    ...     def supports(self, need: str) -> bool:
    ...         return need == "speak"
    >>> voices = Backends("voice", capability="speech", order=("loud", "soft"), listed=False)
    >>> for voice in (Speaker("loud", "Loud", False), Speaker("soft", "Soft", True)):
    ...     _ = voices.register(voice)
    >>> voices.resolve(need="speak").name
    'soft'
    >>> with voices.use("loud"):
    ...     voices.resolve().name
    'loud'
    >>> voices.choice() is None
    True
    """

    def __init__(self, kind: str, builtins: Callable[[], object] | None = None, *, capability: str,
                 order: Sequence[str], adds: str | None = None, group: str | None = None,
                 listed: bool = True) -> None:
        super().__init__(kind, builtins, adds=adds, group=group)
        self.capability = capability
        self.order = tuple(order)
        self._session: list[Choice] = [None]
        self._scoped: ContextVar[Choice] = ContextVar(f"svgwriter.{kind}", default=_UNSET)
        self._on_switch: list[Callable[[], object]] = []
        if listed:
            BACKEND_KINDS.append(self)

    def automatic_order(self) -> list[str]:
        """The names automatic selection tries, best first: :attr:`order`, then the other registered ones.

        Returns
        -------
        list of str
            Registered names only.
        """
        names = self.list()
        return [*(name for name in self.order if name in names), *(name for name in names if name not in self.order)]

    def choice(self) -> Choice:
        """The session setting: a name or a backend from :meth:`use`, or None for automatic selection."""
        scoped = self._scoped.get()
        return self._session[0] if scoped is _UNSET else scoped

    def chosen_name(self) -> str | None:
        """The name of the session setting, or None for automatic selection."""
        chosen = self.choice()
        return chosen if chosen is None or isinstance(chosen, str) else str(chosen.name)

    def use(self, choice: Choice) -> BackendUse:
        """Use *choice* from now on, or inside a ``with`` block only; None chooses automatically again.

        Parameters
        ----------
        choice : str, backend or None
            A registered name, a backend (a configured one included), or None.

        Returns
        -------
        BackendUse
            A context manager; ignore it to keep the choice.

        Raises
        ------
        UnknownNameError
            If *choice* is a name nothing is registered under; the message suggests the closest names.
        """
        if isinstance(choice, str):
            self.get(choice)
        return BackendUse(self, choice)

    def on_switch(self, forget: Callable[[], object]) -> Callable[[], object]:
        """Call *forget* whenever the session setting changes, so caches holding a backend's objects drop them.

        Returns
        -------
        callable
            *forget*, so the method can be used as a decorator.
        """
        self._on_switch.append(forget)
        return forget

    def _switched(self) -> None:
        for forget in self._on_switch:
            forget()

    def entry(self, choice: B | str) -> B:
        """The backend *choice* names, or *choice* itself when it is a backend."""
        return self.get(choice) if isinstance(choice, str) else choice

    def candidates(self, need: str | None = None) -> Iterator[B]:
        """The backends automatic selection may pick, best first: usable here and supporting *need* when given."""
        for name in self.automatic_order():
            backend = self.get(name)
            if self.runs(backend, need):
                yield backend

    def runs(self, backend: B, need: str | None) -> bool:
        """Whether automatic selection may pick *backend* for *need*: usable here, and supporting it."""
        return backend.usable() and (need is None or backend.supports(need))

    def resolve(self, choice: Choice = None, *, need: str | None = None) -> B:
        """The backend a call uses: *choice*, else the session setting, else the first candidate for *need*.

        Parameters
        ----------
        choice : str, backend or None, optional
            The call's own choice. Defaults to None.
        need : str, optional
            What the call needs, in the capability's words; a chosen backend that cannot do it is an error.

        Returns
        -------
        backend
            The backend.

        Raises
        ------
        ValueError
            If the chosen backend cannot do *need*, or (from :meth:`none_for`) no backend can do it here.
        UnknownNameError
            If *choice* or the session setting names nothing registered.
        """
        chosen = choice if choice is not None else self.choice()
        if chosen is not None:
            backend = self.entry(chosen)
            if need is not None and not backend.supports(need):
                raise self.unsupported(backend, need)
            return backend
        for backend in self.candidates(need):
            return backend
        raise self.none_for(need)

    def unsupported(self, backend: B, need: str) -> Exception:
        """The error for a chosen *backend* that cannot do *need*."""
        others = [repr(name) for name in self.automatic_order()
                  if name != backend.name and self.get(name).supports(need)]
        listed = " or ".join([", ".join(others[:-1]), others[-1]] if len(others) > 1 else others)
        hint = f"; {listed} can" if others else ""
        return ValueError(f"the {backend.name!r} {self.capability} backend ({backend.title}) cannot {need}{hint}")

    def none_for(self, need: str | None) -> Exception:
        """The error when no backend here can do *need*; capabilities override it to say what to install."""
        doing = f" can {need}" if need else " runs"
        return ValueError(f"no {self.capability} backend{doing} here; the backends are "
                          f"{', '.join(map(repr, self.automatic_order()))}")

    def ready(self, backend: B) -> bool:
        """Whether *backend* can run here, as ``svgwriter doctor`` reports it."""
        return backend.usable()

    def in_use(self, need: str | None = None) -> B | None:
        """The backend a call needing *need* would use now, or None when there is none."""
        try:
            return self.resolve(need=need)
        except (ImportError, ValueError):
            return None

    def report(self) -> dict[str, Any]:
        """The capability's backends as plain data, for ``svgwriter doctor``.

        Returns
        -------
        dict of str to Any
            ``capability``, ``registry`` (``"svg.registry.<kind>"`` when the registry is public, else None),
            ``chosen`` (the session setting's name or None), ``active`` (the name
            of the backend a call would use now, or None) and ``backends``: each with ``name``, ``title`` and
            ``ready``, in automatic order.
        """
        active = self.in_use()
        return {
            "capability": self.capability,
            "registry": self.adds if self.adds.startswith(PUBLIC_REGISTRY) else None,
            "chosen": self.chosen_name(),
            "active": active.name if active is not None else None,
            "backends": [{"name": name, "title": self.get(name).title, "ready": self.ready(self.get(name))}
                         for name in self.automatic_order()],
        }


class BackendCatalog(Catalog[B], Generic[B]):
    """A capability's backends to browse and choose from: a catalog, plus the session setting.

    Parameters
    ----------
    backends : Backends
        The capability's registry.
    """

    def __init__(self, backends: Backends[B]) -> None:
        super().__init__(backends)
        self._backends = backends

    def use(self, backend: B | str | None) -> BackendUse:
        """Use *backend* from now on, or inside a ``with`` block only; None chooses automatically again.

        Parameters
        ----------
        backend : str, backend or None
            A registered name, a backend (a configured one included), or None.

        Returns
        -------
        BackendUse
            A context manager; ignore it to keep the choice.

        Raises
        ------
        UnknownNameError
            If *backend* is a name nothing is registered under; the message suggests the closest names.
        """
        return self._backends.use(backend)

    @property
    def chosen(self) -> B | str | None:
        """The session setting: what :meth:`use` set, or None when backends are chosen automatically."""
        return self._backends.choice()

    @property
    def order(self) -> list[str]:
        """The names automatic selection tries, best first."""
        return self._backends.automatic_order()


def backend_kinds() -> list[Backends[Any]]:
    """Every capability's registry of backends, the built-in capabilities imported first.

    Examples
    --------
    >>> from svgwriter._internal._platform._backends import backend_kinds
    >>> [kind.capability for kind in backend_kinds()][:2]
    ['drawing', 'video']
    """
    for module in BACKEND_MODULES:
        importlib.import_module(module)
    return list(BACKEND_KINDS)
