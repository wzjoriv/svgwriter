"""
Shape classes that keep their parameters: assigning one redraws the shape, and saved files open as the class.

Each wraps the plain builder of the same name (``Gear`` draws what ``gear`` draws) and is a component.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar, overload

from ..._internal._component import component
from ..._internal._frames import take_points
from ..._internal._points import center_call, end_call
from ...model.elements.core import Element
from ...model.elements.shapes import Path, Polygon
from ._constants import DEFAULT_HEAD_SIZE, DEFAULT_TEETH
from ._lines import spiral, wave
from ._shapes import arrow, gear, regular_polygon
from ._symbols import cross, heart, rounded_rect

if TYPE_CHECKING:
    from ...model.transform import Matrix
    from ...types import PointLike, RadiusLike

__all__ = ["Arrow", "Cross", "Gear", "Heart", "RegularPolygon", "RoundedRect", "Spiral", "Wave"]

_PARAMS = "_shape_params"


def _parameter(name: str, doc: str) -> Any:
    def read(self: _Parametric) -> Any:
        return self.__dict__[_PARAMS][name]

    def write(self: _Parametric, value: Any) -> None:
        params = dict(self.__dict__[_PARAMS])
        params[name] = value
        self._draw_from(params)

    return property(read, write, doc=doc)


class _Parametric:
    """A shape drawn by a builder from parameters it keeps."""

    __slots__ = ()
    _builder: ClassVar[Callable[..., Element]]

    def _draw_from(self, params: dict[str, Any]) -> None:
        drawn = type(self)._builder(**params)
        if isinstance(self, Polygon):
            self.points = drawn.points  # type: ignore[attr-defined]
        else:
            self.d = (drawn if isinstance(drawn, Path) else drawn.to_path()).d  # type: ignore[attr-defined]
        object.__setattr__(self, _PARAMS, params)

    def _map_points(self, matrix: Matrix) -> None:
        """Map the point parameters (center or ends) by *matrix* and redraw; sizes stay as given."""
        params = dict(self.__dict__[_PARAMS])
        for x_name, y_name in (("cx", "cy"), ("x", "y"), ("x1", "y1"), ("x2", "y2")):
            if x_name in params:
                params[x_name], params[y_name] = matrix.map(params[x_name], params[y_name])
        self._draw_from(params)

    def to_params(self) -> dict[str, Any]:
        """The current parameters, as the constructor takes them (saved in files).

        Returns
        -------
        dict
            Parameter names and values.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.paths.Gear(0, 0, 10, teeth=8).to_params()
        {'cx': 0, 'cy': 0, 'radius': 10, 'teeth': 8}
        """
        return dict(self.__dict__[_PARAMS])

    def redraw(self) -> None:
        """Draw the outline again from the parameters.

        Examples
        --------
        >>> import svgwriter as svg
        >>> heart = svg.paths.Heart(0, 0, 10)
        >>> heart.d = "M0 0"
        >>> heart.redraw()
        >>> len(heart.d) > 1
        True
        """
        self._draw_from(dict(self.__dict__[_PARAMS]))


@component("regular_polygon")
class RegularPolygon(_Parametric, Path):
    """A regular polygon that keeps its parameters; see :func:`regular_polygon`.

    Parameters
    ----------
    cx, cy : float
        Center.
    radius : float
        Distance from the center to each corner before rounding.
    sides : int
        Number of sides, at least 3.
    rotation : float, optional
        Clockwise rotation in degrees; the first corner is at the top when 0. Defaults to 0.
    corner_radius : float, optional
        Radius of the fillet at every corner. Defaults to 0.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> hexagon = svg.paths.RegularPolygon(0, 0, 10, 6)
    >>> hexagon.sides = 4
    >>> round(hexagon.bbox.width, 2)
    20.0
    """

    _builder = staticmethod(regular_polygon)
    cx = _parameter("cx", "Horizontal center.")
    cy = _parameter("cy", "Vertical center.")
    radius = _parameter("radius", "Distance from the center to each corner.")
    sides = _parameter("sides", "Number of sides.")
    rotation = _parameter("rotation", "Clockwise rotation in degrees.")
    corner_radius = _parameter("corner_radius", "Radius of the fillet at every corner.")

    @overload
    def __init__(
        self,
        cx: float,
        cy: float,
        radius: float,
        sides: int,
        *,
        rotation: float = ...,
        corner_radius: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        center: PointLike,
        radius: float,
        sides: int,
        /,
        *,
        rotation: float = ...,
        corner_radius: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        radius: float,
        sides: int,
        /,
        *,
        rotation: float = ...,
        corner_radius: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        radius: float,
        /,
        *,
        sides: int,
        rotation: float = ...,
        corner_radius: float = ...,
        **kwargs: Any,
    ) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("radius", "sides")), **kwargs)

    def _construct(self, cx: float, cy: float, radius: float, sides: int, *, rotation: float = 0,
                 corner_radius: float = 0, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"cx": cx, "cy": cy, "radius": radius, "sides": sides, "rotation": rotation,
                         "corner_radius": corner_radius})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]


@component("gear")
class Gear(_Parametric, Polygon):
    """A gear that keeps its parameters; see :func:`gear`.

    Parameters
    ----------
    cx, cy : float
        Center.
    radius : float
        Outer radius of the teeth.
    teeth : int, optional
        Number of teeth. Defaults to 12.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> wheel = svg.paths.Gear(0, 0, 10)
    >>> wheel.teeth = 6
    >>> len(wheel.points)
    24
    """

    _builder = staticmethod(gear)
    cx = _parameter("cx", "Horizontal center.")
    cy = _parameter("cy", "Vertical center.")
    radius = _parameter("radius", "Outer radius of the teeth.")
    teeth = _parameter("teeth", "Number of teeth.")

    @overload
    def __init__(self, cx: float, cy: float, radius: float, teeth: int = ..., **kwargs: Any) -> None: ...
    @overload
    def __init__(self, center: PointLike, radius: float, teeth: int = ..., /, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, radius: float, teeth: int = ..., /, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, radius: float, /, *, teeth: int = ..., **kwargs: Any) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("radius",)), **kwargs)

    def _construct(self, cx: float, cy: float, radius: float, teeth: int = DEFAULT_TEETH, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"cx": cx, "cy": cy, "radius": radius, "teeth": teeth})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]


@component("arrow")
class Arrow(_Parametric, Path):
    """An arrow that keeps its end points and head size; see :func:`arrow`.

    Parameters
    ----------
    x1, y1 : float
        Tail.
    x2, y2 : float
        Tip.
    head : float, optional
        Length of the head. Defaults to 10.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> pointer = svg.paths.Arrow(0, 0, 40, 0, stroke="black")
    >>> pointer.x2 = 60
    >>> round(pointer.bbox.width)
    60
    """

    _builder = staticmethod(arrow)
    x1 = _parameter("x1", "Tail x.")
    y1 = _parameter("y1", "Tail y.")
    x2 = _parameter("x2", "Tip x.")
    y2 = _parameter("y2", "Tip y.")
    head = _parameter("head", "Length of the head.")

    @overload
    def __init__(self, x1: float, y1: float, x2: float, y2: float, head: float = ..., **kwargs: Any) -> None: ...
    @overload
    def __init__(self, p1: PointLike, p2: PointLike, head: float = ..., /, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, p1: PointLike, x2: float, y2: float, head: float = ..., /, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, x1: float, y1: float, p2: PointLike, head: float = ..., /, **kwargs: Any) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*end_call(tuple(take_points(self, list(args)))), **kwargs)

    def _construct(self, x1: float, y1: float, x2: float, y2: float, head: float = DEFAULT_HEAD_SIZE,
                   **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "head": head})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]


@component("heart")
class Heart(_Parametric, Path):
    """A heart that keeps its center and size; see :func:`heart`.

    Parameters
    ----------
    cx, cy : float
        Center.
    size : float
        Width and height.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> love = svg.paths.Heart(0, 0, 10)
    >>> love.size = 20
    >>> round(love.bbox.width)
    20
    """

    _builder = staticmethod(heart)
    cx = _parameter("cx", "Horizontal center.")
    cy = _parameter("cy", "Vertical center.")
    size = _parameter("size", "Width and height.")

    @overload
    def __init__(self, cx: float, cy: float, size: float, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, center: PointLike, size: float, /, **kwargs: Any) -> None: ...
    @overload
    def __init__(self, size: float, /, **kwargs: Any) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("size",)), **kwargs)

    def _construct(self, cx: float, cy: float, size: float, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"cx": cx, "cy": cy, "size": size})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]


@component("rounded_rect")
class RoundedRect(_Parametric, Path):
    """A rectangle with round corners that keeps its parameters; see :func:`rounded_rect`.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Size.
    corner_radius : length or sequence of 4 lengths, optional
        One radius for every corner, or ``(top_left, top_right, bottom_right, bottom_left)``; radii that do not
        fit shrink together, as CSS ``border-radius`` does. Defaults to 0.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.paths.RoundedRect(0, 0, 80, 40, corner_radius=8)
    >>> card.corner_radius = (12, 12, 0, 0)
    >>> card.width = 100
    >>> card.bbox.width, card.corner_radius
    (100.0, (12, 12, 0, 0))
    """

    _builder = staticmethod(rounded_rect)
    x = _parameter("x", "Left edge.")
    y = _parameter("y", "Top edge.")
    width = _parameter("width", "Width.")
    height = _parameter("height", "Height.")
    corner_radius = _parameter("corner_radius", "Corner radius, or four: top left, top right, bottom right, bottom left.")

    def __init__(self, x: float, y: float, width: float, height: float, *,
                 corner_radius: RadiusLike = 0, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"x": x, "y": y, "width": width, "height": height, "corner_radius": corner_radius})


@component("spiral")
class Spiral(_Parametric, Path):
    """A spiral that keeps its turns and radii; see :func:`spiral`.

    Parameters
    ----------
    cx, cy : float
        Center.
    turns : float
        Number of turns.
    start_radius, end_radius : float
        Radius at the start and at the end.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> coil = svg.paths.Spiral(0, 0, turns=3, start_radius=0, end_radius=10, stroke="black")
    >>> coil.turns
    3
    """

    _builder = staticmethod(spiral)
    cx = _parameter("cx", "Horizontal center.")
    cy = _parameter("cy", "Vertical center.")
    turns = _parameter("turns", "Number of turns.")
    start_radius = _parameter("start_radius", "Radius at the start.")
    end_radius = _parameter("end_radius", "Radius at the end.")

    @overload
    def __init__(
        self,
        cx: float,
        cy: float,
        *,
        turns: float,
        start_radius: float,
        end_radius: float,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        center: PointLike,
        /,
        *,
        turns: float,
        start_radius: float,
        end_radius: float,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(self, *, turns: float, start_radius: float, end_radius: float, **kwargs: Any) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ()), **kwargs)

    def _construct(self, cx: float, cy: float, *, turns: float, start_radius: float, end_radius: float,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"cx": cx, "cy": cy, "turns": turns, "start_radius": start_radius,
                         "end_radius": end_radius})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]


@component("wave")
class Wave(_Parametric, Path):
    """A wave line that keeps its parameters; see :func:`wave`.

    Parameters
    ----------
    x, y : float
        Start of the center line.
    width : float
        Length along x.
    amplitude : float
        Height of the crests above the center line.
    wavelength : float
        Length of one cycle.
    kind : str, optional
        The cycle shape (``"sine"``, ``"square"``, ...). Defaults to ``"sine"``.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ripple = svg.paths.Wave(0, 0, 100, amplitude=5, wavelength=20, stroke="black")
    >>> ripple.amplitude = 8
    >>> round(ripple.bbox.height)
    16
    """

    _builder = staticmethod(wave)
    x = _parameter("x", "Start x.")
    y = _parameter("y", "Start y.")
    width = _parameter("width", "Length along x.")
    amplitude = _parameter("amplitude", "Height of the crests.")
    wavelength = _parameter("wavelength", "Length of one cycle.")
    kind = _parameter("kind", "The cycle shape.")

    def __init__(self, x: float, y: float, width: float, *, amplitude: float, wavelength: float,
                 kind: str = "sine", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"x": x, "y": y, "width": width, "amplitude": amplitude, "wavelength": wavelength,
                         "kind": kind})


@component("cross")
class Cross(_Parametric, Polygon):
    """A plus-shaped cross that keeps its size; see :func:`cross`.

    Parameters
    ----------
    cx, cy : float
        Center.
    size : float
        Width and height.
    thickness : float, optional
        Width of the bars. Defaults to None, a third of `size`.
    **kwargs
        Presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plus = svg.paths.Cross(0, 0, 9)
    >>> plus.size = 12
    >>> round(plus.bbox.width)
    12
    """

    _builder = staticmethod(cross)
    cx = _parameter("cx", "Horizontal center.")
    cy = _parameter("cy", "Vertical center.")
    size = _parameter("size", "Width and height.")
    thickness = _parameter("thickness", "Width of the bars, or None for a third of the size.")

    @overload
    def __init__(
        self,
        cx: float,
        cy: float,
        size: float,
        *,
        thickness: float | None = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        center: PointLike,
        size: float,
        /,
        *,
        thickness: float | None = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(self, size: float, /, *, thickness: float | None = ..., **kwargs: Any) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("size",)), **kwargs)

    def _construct(self, cx: float, cy: float, size: float, *, thickness: float | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_from({"cx": cx, "cy": cy, "size": size, "thickness": thickness})

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]
