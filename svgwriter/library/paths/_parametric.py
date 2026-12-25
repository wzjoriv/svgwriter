"""
Parametric stars, polygons and arcs: paths that keep their parameters and redraw from them.

The parameters are stored the way Inkscape stores them (``sodipodi:type`` and its companions), so the
same path stays an editable star or arc when the file opens in Inkscape. Both are components: a saved
file opens as a :class:`Star` or :class:`Arc` again.
"""

from __future__ import annotations

import inspect
import math
from typing import TYPE_CHECKING, Any, overload

from ..._internal._component import component
from ..._internal._frames import take_points
from ..._internal._numbers import format_number
from ..._internal._points import center_call
from ...model.elements.core import Element
from ...model.elements.shapes import Path
from ...model.transform import Point
from ._constants import (
    ARC_ATTRIBUTES,
    ARC_KINDS,
    DEGREE_PRECISION,
    PARAMETER_PRECISION,
    PARAMETRIC_TYPE,
    QUARTER_TURN,
    STAR_ATTRIBUTES,
    STAR_FLATSIDED,
    STAR_RANDOMIZED,
    STAR_ROUNDED,
    XML_FALSE,
    XML_TRUE,
)
from ._outlines import arc_outline, star_outline

if TYPE_CHECKING:
    from ...model.transform import Matrix
    from ...types import PointLike

__all__ = ["Arc", "Star", "parametric"]


def _angle(radians: float) -> str:
    return format_number(radians, PARAMETER_PRECISION)


class _Shape(Path):
    shape_type = ""

    def _parameter(self, name: str, default: float = 0.0) -> float:
        value = self.attributes.get(name)
        return default if value is None else float(value)

    def _set_parameters(self, values: dict[str, Any]) -> None:
        self.attributes.update(values)
        self.redraw()

    def redraw(self) -> None:
        """Recompute the path data from the parameters."""
        raise NotImplementedError

    def _map_points(self, matrix: Matrix) -> None:
        """Map the center by *matrix* and redraw; sizes stay as given."""
        x, y = matrix.map(self.cx, self.cy)
        self._set_parameters({"sodipodi:cx": x, "sodipodi:cy": y})

    @property
    def cx(self) -> float:
        """Horizontal center in the path's own coordinates (``sodipodi:cx``)."""
        return self._parameter("sodipodi:cx")

    @cx.setter
    def cx(self, value: float) -> None:
        self._set_parameters({"sodipodi:cx": float(value)})

    @property
    def cy(self) -> float:
        """Vertical center in the path's own coordinates (``sodipodi:cy``)."""
        return self._parameter("sodipodi:cy")

    @cy.setter
    def cy(self, value: float) -> None:
        self._set_parameters({"sodipodi:cy": float(value)})


@component("star")
class Star(_Shape):
    """A star or regular polygon that keeps its parameters: assign one and the outline redraws.

    The parameters are stored with Inkscape's names, so the path is also an editable star in
    Inkscape, and a saved file opens as a ``Star`` again.

    Parameters
    ----------
    cx, cy : float
        Center.
    outer : float
        Radius of the tips.
    inner : float, optional
        Radius of the notches. Defaults to None, half of `outer`.
    tips : int, optional
        Number of tips (corners for a polygon). Defaults to 5. The vertices are :attr:`points`.
    angle : float, optional
        Direction of the first tip in degrees. Defaults to -90 (up).
    twist : float, optional
        How far the notches turn away from halfway between tips, in degrees. Defaults to 0.
    flatsided : bool, optional
        A regular polygon instead of a star. Defaults to False.
    rounded : float, optional
        Rounding factor, as Inkscape defines it; 0 keeps sharp corners. Defaults to 0.
    **kwargs
        Presentation attributes for the path.

    See Also
    --------
    Arc : The same for ellipses and arcs.
    star : Plain stars, with rounded tips and arrays.
    parametric : The ``Star`` or ``Arc`` behind a path built with Inkscape's parameters.

    Notes
    -----
    Angles are in degrees, clockwise from the x axis (the stored parameters are radians).
    ``inkscape:randomized`` is kept but not applied to the redrawn outline;
    Inkscape applies it again when it opens the file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> star = svg.paths.Star(50, 50, 40, 20)
    >>> star.tips = 6
    >>> star.get("sodipodi:sides"), len(star.d)
    (6, 13)
    >>> svg.paths.Star(40).get("sodipodi:cx"), svg.paths.Star((5, 5), 40, 20).get("sodipodi:cx")
    (0.0, 5.0)
    """

    shape_type = "star"
    _opens_from_attributes = True

    @overload
    def __init__(
        self,
        cx: float,
        cy: float,
        outer: float,
        inner: float | None = ...,
        tips: int = ...,
        *,
        angle: float = ...,
        twist: float = ...,
        flatsided: bool = ...,
        rounded: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        center: PointLike,
        outer: float,
        inner: float | None = ...,
        tips: int = ...,
        /,
        *,
        angle: float = ...,
        twist: float = ...,
        flatsided: bool = ...,
        rounded: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        outer: float,
        inner: float | None = ...,
        /,
        *,
        tips: int = ...,
        angle: float = ...,
        twist: float = ...,
        flatsided: bool = ...,
        rounded: float = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        outer: float,
        /,
        *,
        inner: float | None = ...,
        tips: int = ...,
        angle: float = ...,
        twist: float = ...,
        flatsided: bool = ...,
        rounded: float = ...,
        **kwargs: Any,
    ) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("outer",)), **kwargs)

    def _construct(self, cx: float, cy: float, outer: float, inner: float | None = None, tips: int = 5, *,
                 angle: float = -QUARTER_TURN, twist: float = 0.0, flatsided: bool = False, rounded: float = 0.0,
                 **kwargs: Any) -> None:
        if "points" in kwargs:
            raise TypeError("Star() takes tips= for the number of tips; .points is the list of vertices")
        super().__init__(**kwargs)
        inner = outer / 2 if inner is None else inner
        first = math.radians(angle)
        self.attributes.update({
            PARAMETRIC_TYPE: self.shape_type, "sodipodi:sides": int(tips), "sodipodi:cx": float(cx),
            "sodipodi:cy": float(cy), "sodipodi:r1": float(outer), "sodipodi:r2": float(inner),
            "sodipodi:arg1": _angle(first), "sodipodi:arg2": _angle(first + math.pi / tips + math.radians(twist)),
            STAR_FLATSIDED: XML_TRUE if flatsided else XML_FALSE, STAR_ROUNDED: float(rounded), STAR_RANDOMIZED: 0,
        })
        self.redraw()

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]

    def to_params(self) -> dict[str, Any]:
        """The current parameters, as the constructor takes them (saved in files).

        Returns
        -------
        dict
            Parameter names and values.

        Examples
        --------
        >>> import svgwriter as svg
        >>> star = svg.paths.Star(0, 0, 10, 4, 3)
        >>> star.to_params()["tips"]
        3
        """
        return {"cx": self.cx, "cy": self.cy, "outer": self.outer, "inner": self.inner, "tips": self.tips,
                "angle": round(self.angle, DEGREE_PRECISION), "twist": round(self.twist, DEGREE_PRECISION),
                "flatsided": self.flatsided, "rounded": self.rounded}

    def redraw(self) -> None:
        """Recompute ``d`` from the parameters, the way Inkscape draws them.

        Examples
        --------
        >>> import svgwriter as svg
        >>> star = svg.paths.Star(0, 0, 10, 5, 3)
        >>> star.d = "M0 0"
        >>> star.redraw()
        >>> len(star.d)
        7
        """
        outline = star_outline(self.cx, self.cy, (self.outer, self.inner),
                               (self._parameter(STAR_ATTRIBUTES["arg1"]), self._parameter(STAR_ATTRIBUTES["arg2"])),
                               self.tips, flatsided=self.flatsided, rounded=self.rounded)
        self.d = outline.build()

    @property
    def outer(self) -> float:
        """Radius of the tips (``sodipodi:r1``)."""
        return self._parameter(STAR_ATTRIBUTES["r1"])

    @outer.setter
    def outer(self, value: float) -> None:
        self._set_parameters({STAR_ATTRIBUTES["r1"]: float(value)})

    @property
    def inner(self) -> float:
        """Radius of the notches (``sodipodi:r2``)."""
        return self._parameter(STAR_ATTRIBUTES["r2"])

    @inner.setter
    def inner(self, value: float) -> None:
        self._set_parameters({STAR_ATTRIBUTES["r2"]: float(value)})

    @property
    def tips(self) -> int:
        """Number of tips or corners (``sodipodi:sides``); the notch angle follows."""
        return int(self._parameter(STAR_ATTRIBUTES["sides"]))

    @tips.setter
    def tips(self, value: int) -> None:
        twist = self._twist()
        self.attributes[STAR_ATTRIBUTES["sides"]] = int(value)
        self._set_parameters({STAR_ATTRIBUTES["arg2"]: _angle(self._parameter(STAR_ATTRIBUTES["arg1"]) + math.pi / value + twist)})

    @property
    def points(self) -> list[Point]:
        """The vertices before rounding: each tip followed by its notch (only the corners for a polygon).

        Examples
        --------
        >>> import svgwriter as svg
        >>> star = svg.paths.Star(0, 0, 10, 5, 4)
        >>> len(star.points), round(star.points[0].y, 6)
        (8, -10.0)
        """
        first, second = self._parameter(STAR_ATTRIBUTES["arg1"]), self._parameter(STAR_ATTRIBUTES["arg2"])
        step = 2 * math.pi / self.tips
        vertices: list[Point] = []
        for index in range(self.tips):
            vertices.append(Point(self.cx + self.outer * math.cos(first + index * step),
                                  self.cy + self.outer * math.sin(first + index * step)))
            if not self.flatsided:
                vertices.append(Point(self.cx + self.inner * math.cos(second + index * step),
                                      self.cy + self.inner * math.sin(second + index * step)))
        return vertices

    @property
    def angle(self) -> float:
        """Direction of the first tip in degrees (``sodipodi:arg1``); the notches turn with it."""
        return math.degrees(self._parameter(STAR_ATTRIBUTES["arg1"]))

    @angle.setter
    def angle(self, value: float) -> None:
        turn = math.radians(value) - self._parameter(STAR_ATTRIBUTES["arg1"])
        self._set_parameters({STAR_ATTRIBUTES["arg1"]: _angle(math.radians(value)),
                     STAR_ATTRIBUTES["arg2"]: _angle(self._parameter(STAR_ATTRIBUTES["arg2"]) + turn)})

    def _twist(self) -> float:
        arg1, arg2 = self._parameter(STAR_ATTRIBUTES["arg1"]), self._parameter(STAR_ATTRIBUTES["arg2"])
        return arg2 - arg1 - math.pi / max(self.tips, 1)

    @property
    def twist(self) -> float:
        """How far the notches turn away from halfway between tips, in degrees."""
        return math.degrees(self._twist())

    @twist.setter
    def twist(self, value: float) -> None:
        arg1 = self._parameter(STAR_ATTRIBUTES["arg1"])
        self._set_parameters({STAR_ATTRIBUTES["arg2"]: _angle(arg1 + math.pi / self.tips + math.radians(value))})

    @property
    def flatsided(self) -> bool:
        """A regular polygon (``inkscape:flatsided``) instead of a star."""
        return str(self.attributes.get(STAR_FLATSIDED, XML_FALSE)).lower() == XML_TRUE

    @flatsided.setter
    def flatsided(self, value: bool) -> None:
        self._set_parameters({STAR_FLATSIDED: XML_TRUE if value else XML_FALSE})

    @property
    def rounded(self) -> float:
        """Rounding factor (``inkscape:rounded``); 0 is sharp."""
        return self._parameter(STAR_ROUNDED)

    @rounded.setter
    def rounded(self, value: float) -> None:
        self._set_parameters({STAR_ROUNDED: float(value)})


@component("arc")
class Arc(_Shape):
    """An ellipse, arc or pie slice that keeps its parameters: assign one and the outline redraws.

    The parameters are stored with Inkscape's names (``sodipodi:type="arc"``), so the path is also an
    editable ellipse in Inkscape, and a saved file opens as an ``Arc`` again.

    Parameters
    ----------
    cx, cy : float
        Center.
    rx, ry : float
        Radii.
    start, end : float, optional
        Angles in degrees; equal angles give a whole ellipse. Default to 0.
    kind : {"slice", "arc", "chord"}, optional
        A pie slice, an open arc or a closed chord. Defaults to ``"slice"``.
    **kwargs
        Presentation attributes for the path.

    Raises
    ------
    ValueError
        If `kind` is unknown.

    See Also
    --------
    Star : The same for stars and polygons.

    Notes
    -----
    Angles are in degrees, clockwise from the x axis (the stored parameters are radians).

    Examples
    --------
    >>> import svgwriter as svg
    >>> pie = svg.paths.Arc(0, 0, 10, 10, start=0, end=90)
    >>> pie.kind, svg.paths.Arc(5, 5, 4, 2).bbox
    ('slice', BBox(x=1.0, y=3.0, width=8.0, height=4.0))
    """

    shape_type = "arc"
    _opens_from_attributes = True

    @overload
    def __init__(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        *,
        start: float = ...,
        end: float = ...,
        kind: str = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        center: PointLike,
        rx: float,
        ry: float,
        /,
        *,
        start: float = ...,
        end: float = ...,
        kind: str = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        rx: float,
        ry: float,
        /,
        *,
        start: float = ...,
        end: float = ...,
        kind: str = ...,
        **kwargs: Any,
    ) -> None: ...
    @overload
    def __init__(
        self,
        rx: float,
        /,
        *,
        ry: float,
        start: float = ...,
        end: float = ...,
        kind: str = ...,
        **kwargs: Any,
    ) -> None: ...
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._construct(*center_call(tuple(take_points(self, list(args))), kwargs, ("rx", "ry")), **kwargs)

    def _construct(self, cx: float, cy: float, rx: float, ry: float, *, start: float = 0.0, end: float = 0.0,
                 kind: str = ARC_KINDS[0], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.attributes.update({
            PARAMETRIC_TYPE: self.shape_type, ARC_ATTRIBUTES["cx"]: float(cx), ARC_ATTRIBUTES["cy"]: float(cy),
            ARC_ATTRIBUTES["rx"]: float(rx), ARC_ATTRIBUTES["ry"]: float(ry),
        })
        if start != end:
            self.attributes.update({ARC_ATTRIBUTES["start"]: _angle(math.radians(start)),
                                    ARC_ATTRIBUTES["end"]: _angle(math.radians(end))})
        self.kind = kind

    __init__.__signature__ = inspect.signature(_construct)  # type: ignore[attr-defined]

    def to_params(self) -> dict[str, Any]:
        """The current parameters, as the constructor takes them (saved in files).

        Returns
        -------
        dict
            Parameter names and values.

        Examples
        --------
        >>> import svgwriter as svg
        >>> arc = svg.paths.Arc(0, 0, 4, 2, start=0, end=90)
        >>> arc.to_params()["end"]
        90.0
        """
        whole = ARC_ATTRIBUTES["start"] not in self.attributes
        return {"cx": self.cx, "cy": self.cy, "rx": self.rx, "ry": self.ry,
                "start": 0.0 if whole else round(self.start, DEGREE_PRECISION),
                "end": 0.0 if whole else round(self.end, DEGREE_PRECISION), "kind": self.kind}

    def redraw(self) -> None:
        """Recompute ``d`` from the parameters, the way Inkscape draws them."""
        outline = arc_outline(self.cx, self.cy, self.rx, self.ry, self._parameter(ARC_ATTRIBUTES["start"]),
                              self._parameter(ARC_ATTRIBUTES["end"], math.tau), self.kind)
        if outline is not None:
            self.d = outline.build()

    @property
    def rx(self) -> float:
        """Horizontal radius (``sodipodi:rx``)."""
        return self._parameter(ARC_ATTRIBUTES["rx"])

    @rx.setter
    def rx(self, value: float) -> None:
        self._set_parameters({ARC_ATTRIBUTES["rx"]: float(value)})

    @property
    def ry(self) -> float:
        """Vertical radius (``sodipodi:ry``)."""
        return self._parameter(ARC_ATTRIBUTES["ry"])

    @ry.setter
    def ry(self, value: float) -> None:
        self._set_parameters({ARC_ATTRIBUTES["ry"]: float(value)})

    @property
    def start(self) -> float:
        """Start angle in degrees (``sodipodi:start``)."""
        return math.degrees(self._parameter(ARC_ATTRIBUTES["start"]))

    @start.setter
    def start(self, value: float) -> None:
        self._set_parameters({ARC_ATTRIBUTES["start"]: _angle(math.radians(value))})

    @property
    def end(self) -> float:
        """End angle in degrees (``sodipodi:end``); a whole turn when unset."""
        return math.degrees(self._parameter(ARC_ATTRIBUTES["end"], math.tau))

    @end.setter
    def end(self, value: float) -> None:
        self._set_parameters({ARC_ATTRIBUTES["end"]: _angle(math.radians(value))})

    @property
    def kind(self) -> str:
        """``"slice"``, ``"arc"`` (open) or ``"chord"`` (``sodipodi:arc-type``)."""
        value = self.attributes.get(ARC_ATTRIBUTES["kind"])
        if value is None:
            return ARC_KINDS[1] if str(self.attributes.get("sodipodi:open", "")).lower() == XML_TRUE else ARC_KINDS[0]
        return str(value)

    @kind.setter
    def kind(self, value: str) -> None:
        if value not in ARC_KINDS:
            raise ValueError(f"unknown arc type {value!r}; choose one of {', '.join(ARC_KINDS)}")
        self.attributes.pop("sodipodi:open", None)
        self._set_parameters({ARC_ATTRIBUTES["kind"]: value})


def parametric(element: Element) -> Star | Arc | None:
    """The element as a :class:`Star` or :class:`Arc` when it is a parametric path, else None.

    Opening a file already reads Inkscape's stars and arcs as these classes; this turns a path that carries
    the parameters but was built or read some other way into a ``Star`` or ``Arc`` (in place), so assigning
    a parameter redraws it.

    Parameters
    ----------
    element : Element
        Any element, such as a path read from an Inkscape file.

    Returns
    -------
    Star, Arc or None
        The same element, now editable through its parameters.

    See Also
    --------
    Star, Arc : The classes themselves.

    Examples
    --------
    >>> import svgwriter as svg
    >>> path = svg.Path("M4 0", attributes={"sodipodi:type": "star", "sodipodi:sides": 5, "sodipodi:cx": 0,
    ...                                "sodipodi:cy": 0, "sodipodi:r1": 4, "sodipodi:r2": 2,
    ...                                "sodipodi:arg1": 0, "sodipodi:arg2": 0.6})
    >>> star = svg.paths.parametric(path)
    >>> star is path, type(star).__name__, star.tips
    (True, 'Star', 5)
    >>> svg.paths.parametric(svg.rect(0, 0, 1, 1)) is None
    True
    """
    if isinstance(element, (Star, Arc)):
        return element
    kinds: dict[str, type[Star] | type[Arc]] = {Star.shape_type: Star, Arc.shape_type: Arc}
    found = kinds.get(str(element.attributes.get(PARAMETRIC_TYPE)))
    if found is None or type(element) is not Path:
        return None
    object.__setattr__(element, "__class__", found)
    return element  # type: ignore[return-value]
