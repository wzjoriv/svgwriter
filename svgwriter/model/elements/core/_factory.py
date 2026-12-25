"""
``ElementFactory``: ``doc.circle(...)``-style shortcuts, typed from the element constructors.
"""

from __future__ import annotations

import functools
import importlib
import inspect
from abc import abstractmethod
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Concatenate, Final, Generic, ParamSpec, Protocol, TypeVar, overload

from ...._internal._component_state import constructor_signature
from ._constants import CONTAINER_SHORTCUTS, JOINING

if TYPE_CHECKING:
    from typing_extensions import Unpack

    from ....motion.video import Video
    from .._behavior import StyleKeywords
    from ..filters import Filter
    from ..paint import ClipPath, LinearGradient, Marker, Mask, Pattern, RadialGradient
    from ..shapes import Circle, Connector, ConnectorKind, Ellipse, Line, Path, Polygon, Polyline, Rect
    from ..structure import A, Group, Image, Switch, Symbol, Use
    from ..text import Text
    from ._adding import AddedComponents, AddedPaths
    from ._element import Element

__all__ = ["ElementFactory"]

E = TypeVar("E", bound="Element")
P = ParamSpec("P")
R = TypeVar("R")
R_co = TypeVar("R_co", covariant=True)

PLACED: Final = {
    "rect": ("shapes", "Rect"), "circle": ("shapes", "Circle"), "ellipse": ("shapes", "Ellipse"),
    "line": ("shapes", "Line"), "polyline": ("shapes", "Polyline"), "polygon": ("shapes", "Polygon"),
    "path": ("shapes", "Path"), "text": ("text", "Text"), "group": ("structure", "Group"),
    "link": ("structure", "A"), "switch": ("structure", "Switch"), "use": ("structure", "Use"),
    "image": ("structure", "Image"), "video": ("svgwriter.motion.video", "Video"),
}
DEFINED: Final = {
    "linear_gradient": ("paint", "LinearGradient"), "radial_gradient": ("paint", "RadialGradient"),
    "pattern": ("paint", "Pattern"), "clip_path": ("paint", "ClipPath"), "mask": ("paint", "Mask"),
    "marker": ("paint", "Marker"), "filter": ("filters", "Filter"), "symbol": ("structure", "Symbol"),
}
ARGUMENTS: Final = {
    "rect": "10, 10, 30, 20", "circle": "50, 50, 10", "ellipse": "50, 50, 20, 10", "line": "0, 0, 100, 100",
    "polyline": "[(0, 0), (50, 20), (100, 0)]", "polygon": "[(0, 0), (50, 20), (100, 0)]", "path": '"M0 0 L100 100"',
    "text": '"Hello", x=10, y=20', "link": 'href="https://example.com"',
    "use": '"#logo"', "image": '"photo.png", width=40, height=30', "video": '"clip.mp4", width=40, height=30',
    "linear_gradient": "x2=0, y2=1", "pattern": "width=10, height=10",
}
"""Arguments for each shortcut's docstring example; the rest are called with none."""


def _example(attribute: str, define: bool) -> str:
    """The Examples section of the shortcut *attribute*: build one element and show where it went."""
    skip = "  # doctest: +SKIP" if attribute == "video" else ""
    home = "doc.defs" if define else "doc.root"
    return (f"\n\nExamples\n--------\n>>> import svgwriter as svg\n>>> doc = svg.Document(100, 100)\n"
            f">>> added = doc.{attribute}({ARGUMENTS.get(attribute, '')}){skip}\n"
            f">>> added.parent is {home}{skip}\nTrue\n")


def _joining_note(attribute: str) -> str:
    """The paragraph on joining two elements, for the shortcuts that do."""
    if attribute not in JOINING:
        return ""
    kinds = "a straight line" if JOINING[attribute] is None else f"``kind=`` (default ``{JOINING[attribute]!r}``)"
    return (f"\n\nGiven two elements instead, ``{attribute}(a, b, start=, end=, label=, ...)`` joins them with a "
            f":class:`~svgwriter.Connector` drawn as {kinds}, which follows them when they move.")


class _Shortcut(Generic[P, R]):
    """A method that builds one element class, adds it and returns it; resolved on first use."""

    def __init__(self, module: str, name: str, *, define: bool) -> None:
        self.module, self.name, self.define = module, name, define
        self._function: Callable[..., Any] | None = None

    def __set_name__(self, owner: type, attribute: str) -> None:
        self.attribute = attribute

    def _build(self) -> Callable[..., Any]:
        module = self.module if self.module.startswith("svgwriter.") else f"..{self.module}"
        cls = getattr(importlib.import_module(module, __package__), self.name)
        from ...theme.theme import build_for

        place = "_define" if self.define else "_place"
        where = "into ``<defs>`` (with an id)" if self.define else "at the insertion point"

        @functools.wraps(cls)
        def shortcut(owner: Any, *args: Any, **kwargs: Any) -> Any:
            if not self.define and self.attribute not in CONTAINER_SHORTCUTS and (kept := owner.__dict__.get("_defaults")):
                kwargs = {**kept, **kwargs}
            if self.attribute in JOINING and _joins(args):
                return _join(owner, self.attribute, *args, **kwargs)
            return getattr(owner, place)(build_for(owner, cls, *args, **kwargs))

        shortcut.__name__ = shortcut.__qualname__ = self.attribute
        shortcut.__doc__ = (f"Add a :class:`~svgwriter.{self.name}` built from the same arguments, {where}.\n\n"
                            f"Returns the new element; see :class:`~svgwriter.{self.name}` for the parameters."
                            + _joining_note(self.attribute) + _example(self.attribute, self.define))
        signature = constructor_signature(cls)
        shortcut.__signature__ = signature.replace(  # type: ignore[attr-defined]
            parameters=[inspect.Parameter("self", inspect.Parameter.POSITIONAL_ONLY), *signature.parameters.values()],
            return_annotation=self.name)
        return shortcut

    def __get__(self, owner: object, owner_type: type | None = None) -> Any:
        if self._function is None:
            self._function = self._build()
        return self._function if owner is None else self._function.__get__(owner, owner_type)



def _joins(args: tuple[Any, ...]) -> bool:
    """Whether a shortcut's arguments start with two elements, so they ask for a connector."""
    from ._element import Element

    return len(args) >= 2 and isinstance(args[0], Element) and isinstance(args[1], Element)


def _join(owner: Any, attribute: str, source: Any, target: Any, *rest: Any, **kwargs: Any) -> Any:
    """A :class:`~svgwriter.Connector` from *source* to *target*, added at *owner*'s insertion point with its label."""
    from ..shapes import Connector

    if rest:
        raise TypeError(f"{attribute}() joining two elements takes no more positional arguments; got {rest!r}")
    default = JOINING[attribute]
    if default is None and kwargs.get("kind", "straight") != "straight":
        raise TypeError(f"line() draws straight connectors; use path(a, b, kind={kwargs['kind']!r})")
    kwargs.setdefault("kind", default or "straight")
    label = kwargs.pop("label", None)
    wire = owner._place(Connector(source, target, **kwargs))
    if label is not None:
        wire.label = label
    return wire


if TYPE_CHECKING:
    def _typed(cls: Callable[P, R]) -> Callable[Concatenate[Any, P], R]: ...

    class _Joining(Protocol[P, R_co]):
        @overload
        def __call__(self, source: Element, target: Element, /, *, start: str | None = None, end: str | None = None,
                     kind: ConnectorKind = ..., label: str | Text | None = None, **kwargs: Any) -> Connector: ...
        @overload
        def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R_co: ...

    def _joining(cls: Callable[P, R]) -> _Joining[P, R]: ...

    class _Settable(Protocol[P, R_co]):
        """A shortcut named like an SVG attribute: called, it adds the element; assigned, it sets the attribute."""

        def __get__(self, owner: Any, owner_type: type | None = None) -> Callable[P, R_co]: ...
        def __set__(self, owner: Any, value: str | Element | None) -> None: ...

    def _settable(cls: Callable[P, R]) -> _Settable[P, R]: ...


class ElementFactory:
    """Shortcut methods shared by :class:`~svgwriter.Document` and containers.

    ``doc.rect(...)`` takes exactly the arguments of :class:`~svgwriter.Rect`,
    adds the new element and returns it, and so on for every element class:
    shapes, text, groups, links, ``<switch>``, ``<use>``, images and videos go to the
    insertion point; gradients, patterns, clip paths, masks, markers, filters
    and symbols go into ``<defs>`` with an id. Editors and type checkers see
    each constructor's own signature.

    See Also
    --------
    svgwriter.model.elements.GraphicsContainer : Containers that use these shortcuts.

    Examples
    --------
    >>> from svgwriter import Document
    >>> doc = Document(100, 100)
    >>> sky = doc.linear_gradient(x2=0, y2=1)
    >>> doc.rect(0, 0, 100, 100, fill=sky).get("fill") == sky.url
    True
    >>> sky.parent is doc.defs
    True
    >>> [doc.circle(5, 5, 2).tag, doc.text("hi", x=1, y=9).tag, doc.group().tag]
    ['circle', 'text', 'g']
    """

    __slots__ = ()

    @abstractmethod
    def _place(self, element: E) -> E:
        """Add *element* at the insertion point and return it."""

    @abstractmethod
    def _define(self, element: E) -> E:
        """Add *element* to the applicable ``<defs>`` and return it."""

    @contextmanager
    def defaults(self, **attrs: Unpack[StyleKeywords]) -> Iterator[None]:
        """Give every element built here inside the block these attributes, unless a call passes its own.

        Parameters
        ----------
        **attrs
            Presentation keywords as in :class:`~svgwriter.types.StyleKeywords`: ``fill``, ``stroke``,
            ``stroke_width``, ``opacity``, ``font_family``, and so on.

        Notes
        -----
        Only this document's or container's own shortcuts (``doc.rect``, ``group.circle``, ``doc.text``,
        ``doc.line(a, b)``, ...) apply them; elements built with ``svg.rect(...)`` and added later, definitions
        (gradients, filters, symbols) and the containers ``group``, ``link`` and ``switch`` do not. Blocks nest and
        merge, the inner one winning, and leaving a block restores the outer defaults.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> with doc.defaults(fill="tomato", stroke="black"):
        ...     a = doc.rect(0, 0, 10, 10)
        ...     with doc.defaults(fill="navy"):
        ...         b = doc.circle(50, 50, 5)
        ...     c = doc.circle(70, 50, 5, stroke="none")
        >>> d = doc.rect(0, 20, 10, 10)
        >>> [e.get("fill") for e in (a, b, c, d)]
        ['tomato', 'navy', 'tomato', None]
        >>> [b.get("stroke"), c.get("stroke"), d.get("stroke")]
        ['black', 'none', None]
        """
        state = self.__dict__
        before = state.get("_defaults")
        state["_defaults"] = {**before, **attrs} if before else dict(attrs)
        try:
            yield
        finally:
            if before:
                state["_defaults"] = before
            else:
                state.pop("_defaults", None)

    @property
    def paths(self) -> AddedPaths:
        """Every shape of ``svg.paths``, drawn and added here: ``doc.paths.star(50, 50, 20)`` returns the star.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> doc.paths.rounded_rect(10, 10, 80, 40, corner_radius=8).parent is doc.root
        True
        """
        from ._adding import AddedPaths

        return AddedPaths(self)

    @property
    def components(self) -> AddedComponents:
        """Every component of ``svg.components``, made and added here: ``doc.components.charts.Bar(...)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> doc.components.Star(50, 50, 20).parent is doc.root
        True
        """
        from ._adding import AddedComponents

        return AddedComponents(self)

    if TYPE_CHECKING:
        rect = _typed(Rect)
        circle = _typed(Circle)
        ellipse = _typed(Ellipse)
        line = _joining(Line)
        polyline = _typed(Polyline)
        polygon = _typed(Polygon)
        path = _joining(Path)
        text = _typed(Text)
        group = _typed(Group)
        link = _typed(A)
        switch = _typed(Switch)
        use = _typed(Use)
        image = _typed(Image)
        video = _typed(Video)
        linear_gradient = _typed(LinearGradient)
        radial_gradient = _typed(RadialGradient)
        pattern = _typed(Pattern)
        clip_path = _settable(ClipPath)
        mask = _settable(Mask)
        marker = _typed(Marker)
        filter = _settable(Filter)
        symbol = _typed(Symbol)
    else:
        for _name, (_module, _cls) in PLACED.items():
            locals()[_name] = _Shortcut(_module, _cls, define=False)
        for _name, (_module, _cls) in DEFINED.items():
            locals()[_name] = _Shortcut(_module, _cls, define=True)
        del _name, _module, _cls
