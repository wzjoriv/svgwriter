"""
``doc.paths`` and ``doc.components``: every shape and component, called and added in one step.
"""

from __future__ import annotations

import builtins
import functools
import inspect
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    import svgwriter
    import svgwriter.library.code
    import svgwriter.library.components
    import svgwriter.library.paths
    import svgwriter.model.layout

    from ..shapes import Polygon

__all__ = ["AddedComponents", "AddedPaths"]


class _Owner(Protocol):
    def _place(self, element: Any) -> Any: ...

class _Adding:
    """Names from a catalog, each one called and its result added to the owner."""

    __slots__ = ("owner",)

    def __init__(self, owner: _Owner) -> None:
        self.owner = owner

    def _find(self, name: str) -> Any:
        raise NotImplementedError  # pragma: no cover

    def _names(self) -> builtins.list[str]:
        raise NotImplementedError  # pragma: no cover

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        found = self._find(name)
        if isinstance(found, _Adding):
            return found
        owner = self.owner
        from ...theme.theme import build_for

        @functools.wraps(found)
        def add(*args: Any, **kwargs: Any) -> Any:
            return owner._place(build_for(owner, found, *args, **kwargs))

        if isinstance(found, type):
            add.__signature__ = inspect.signature(found).replace(  # type: ignore[attr-defined]
                return_annotation=found.__name__)
        return add

    def __dir__(self) -> builtins.list[str]:
        return self._names()


class AddedPaths(_Adding):
    """``doc.paths``: every shape of :mod:`svgwriter.paths`, drawn and added where the document is building.

    ``doc.paths.star(50, 50, 20)`` is ``doc.add(svg.paths.star(50, 50, 20))``: the same arguments, and the added
    element comes back. The shape classes (``doc.paths.Star``) and shapes registered with ``@svg.registry.shape``
    are here too, and every group has the same view (``group.paths.star(...)``).

    Parameters
    ----------
    owner : Document or GraphicsContainer
        Where the shapes go.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 100)
    >>> star = doc.paths.star(50, 50, 20, fill="gold")
    >>> star.parent is doc.root
    True
    >>> type(doc.paths.Star(20, 20, 10)).__name__
    'Star'
    >>> "rounded_rect" in dir(doc.paths)
    True
    """

    __slots__ = ()

    if TYPE_CHECKING:
        Arc: type[svgwriter.library.paths.Arc]
        Arrow: type[svgwriter.library.paths.Arrow]
        arrow = staticmethod(svgwriter.library.paths.arrow)
        callout = staticmethod(svgwriter.library.paths.callout)
        cloud = staticmethod(svgwriter.library.paths.cloud)
        Cross: type[svgwriter.library.paths.Cross]
        cross = staticmethod(svgwriter.library.paths.cross)
        cylinder = staticmethod(svgwriter.library.paths.cylinder)
        dashed_line = staticmethod(svgwriter.library.paths.dashed_line)
        decision = staticmethod(svgwriter.library.paths.decision)
        dot = staticmethod(svgwriter.library.paths.dot)
        Gear: type[svgwriter.library.paths.Gear]
        gear = staticmethod(svgwriter.library.paths.gear)
        grid = staticmethod(svgwriter.library.paths.grid)
        Heart: type[svgwriter.library.paths.Heart]
        heart = staticmethod(svgwriter.library.paths.heart)
        page = staticmethod(svgwriter.library.paths.page)
        parallelogram = staticmethod(svgwriter.library.paths.parallelogram)
        regular_polygon = staticmethod(svgwriter.library.paths.regular_polygon)
        ribbon = staticmethod(svgwriter.library.paths.ribbon)

        @staticmethod
        def polygon(cx: float, cy: float, radius: float, sides: int = ..., **kwargs: Any) -> Polygon: ...

        RegularPolygon: type[svgwriter.library.paths.RegularPolygon]
        rounded_rect = staticmethod(svgwriter.library.paths.rounded_rect)
        RoundedRect: type[svgwriter.library.paths.RoundedRect]
        seal = staticmethod(svgwriter.library.paths.seal)
        Spiral: type[svgwriter.library.paths.Spiral]
        spiral = staticmethod(svgwriter.library.paths.spiral)
        Star: type[svgwriter.library.paths.Star]
        star = staticmethod(svgwriter.library.paths.star)
        Wave: type[svgwriter.library.paths.Wave]
        wave = staticmethod(svgwriter.library.paths.wave)

    def _find(self, name: str) -> Any:
        from ...._internal._presets import SHAPES

        found = SHAPES.find(name)
        if found is None:
            found = _drawing_names().get(name)
        if found is None:
            raise SHAPES._missing(name, attribute=True)
        return found

    def _names(self) -> builtins.list[str]:
        from ...._internal._presets import SHAPES

        return sorted({*SHAPES.list(), *_drawing_names()})

    def __repr__(self) -> str:
        return f"<paths added to {type(self.owner).__name__}: {', '.join(self._names())}>"


def _drawing_names() -> dict[str, Any]:
    """The names in ``svg.paths`` that are components or themed presets but not shape presets (``Star``, ``dot``)."""
    from ...._internal._component import COMPONENTS
    from ....library import paths

    classes = {id(COMPONENTS.get(name)) for name in COMPONENTS.list()}
    found: dict[str, Any] = {}
    for name in paths.__all__:
        item = getattr(paths, name)
        if isinstance(item, type):
            if id(item) in classes:
                found[name] = item
        elif (registered := COMPONENTS.find(name)) is not None:
            found[name] = registered
        elif getattr(item, "__module__", "").endswith(".paths._functions"):
            found[name] = item
    return found


class AddedComponents(_Adding):
    """``doc.components``: every component of :mod:`svgwriter.components`, made and added where the document is
    building.

    ``doc.components.VStack(gap=4)`` is ``doc.add(svg.VStack(gap=4))``: the same arguments, and the added element
    comes back. Names read as in ``svg.components`` (registered name or class name), dotted namespaces included
    (``doc.components.charts.Bar(...)``), and so do components registered later. Every group has the same view.

    Parameters
    ----------
    owner : Document or GraphicsContainer
        Where the components go.
    prefix : str, optional
        The dotted namespace read (``"charts"``). Defaults to ``""``, the top.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 100)
    >>> stack = doc.components.VStack(gap=4)
    >>> stack.parent is doc.root, type(stack).__name__
    (True, 'VStack')
    >>> bars = doc.components.charts.Bar({"Q1": 12, "Q2": 18})
    >>> bars.parent is doc.root
    True
    """

    __slots__ = ("prefix",)

    # -- built-in component names for type checkers (python scripts/dev.py svgwriter component-names write)
    if TYPE_CHECKING:
        arc: type[svgwriter.library.paths.Arc]
        Arc: type[svgwriter.library.paths.Arc]
        arrow: type[svgwriter.library.paths.Arrow]
        Arrow: type[svgwriter.library.paths.Arrow]
        callout: type[svgwriter.model.layout.Callout]
        Callout: type[svgwriter.model.layout.Callout]
        cascade: type[svgwriter.model.layout.Cascade]
        Cascade: type[svgwriter.model.layout.Cascade]
        code_block: type[svgwriter.library.code.CodeBlock]
        CodeBlock: type[svgwriter.library.code.CodeBlock]
        cross: type[svgwriter.library.paths.Cross]
        Cross: type[svgwriter.library.paths.Cross]
        emoji: svgwriter.library.components.FunctionComponent[..., Any]
        gear: type[svgwriter.library.paths.Gear]
        Gear: type[svgwriter.library.paths.Gear]
        grid: type[svgwriter.model.layout.Grid]
        Grid: type[svgwriter.model.layout.Grid]
        heart: type[svgwriter.library.paths.Heart]
        Heart: type[svgwriter.library.paths.Heart]
        hstack: type[svgwriter.model.layout.HStack]
        HStack: type[svgwriter.model.layout.HStack]
        icon: svgwriter.library.components.FunctionComponent[..., Any]
        overlay: type[svgwriter.model.layout.Overlay]
        Overlay: type[svgwriter.model.layout.Overlay]
        regular_polygon: type[svgwriter.library.paths.RegularPolygon]
        RegularPolygon: type[svgwriter.library.paths.RegularPolygon]
        rounded_rect: type[svgwriter.library.paths.RoundedRect]
        RoundedRect: type[svgwriter.library.paths.RoundedRect]
        spacer: type[svgwriter.model.layout.Spacer]
        Spacer: type[svgwriter.model.layout.Spacer]
        spiral: type[svgwriter.library.paths.Spiral]
        Spiral: type[svgwriter.library.paths.Spiral]
        star: type[svgwriter.library.paths.Star]
        Star: type[svgwriter.library.paths.Star]
        text_block: type[svgwriter.model.layout.TextBlock]
        TextBlock: type[svgwriter.model.layout.TextBlock]
        vstack: type[svgwriter.model.layout.VStack]
        VStack: type[svgwriter.model.layout.VStack]
        wave: type[svgwriter.library.paths.Wave]
        Wave: type[svgwriter.library.paths.Wave]
        charts: svgwriter.library.components._ChartsComponents
        formats: svgwriter.library.components._FormatsComponents
        geo: svgwriter.library.components._GeoComponents
        mockups: svgwriter.library.components._MockupsComponents
        scene3d: svgwriter.library.components._Scene3DComponents
        ui: svgwriter.library.components._UiComponents
    # -- end of built-in component names

    def __init__(self, owner: _Owner, prefix: str = "") -> None:
        super().__init__(owner)
        self.prefix = prefix

    def _find(self, name: str) -> Any:
        from ....library import components

        if not self.prefix and name in components.__all__:
            raise AttributeError(f"{name!r} is not a component; svg.components.{name} browses them")
        found = getattr(self._source(), name)
        return AddedComponents(self.owner, found.prefix) if isinstance(found, components._ComponentGroup) else found

    def _names(self) -> builtins.list[str]:
        from ....library import components

        return [name for name in dir(self._source()) if self.prefix or name not in components.__all__]

    def _source(self) -> Any:
        from ....library import components

        return components._ComponentGroup(self.prefix) if self.prefix else components

    def __repr__(self) -> str:
        where = f"{self.prefix}.*" if self.prefix else "*"
        return f"<components {where} added to {type(self.owner).__name__}: {', '.join(self._names())}>"
