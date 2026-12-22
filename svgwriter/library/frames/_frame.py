"""
``DeviceFrame``: the group a frame factory returns, with its screen and content reachable by name.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, TypeVar

from ...model.elements import Group
from ...model.units.sizes import PageSize, resolve_size
from ._constants import CONTENT, PART, SCREEN

if TYPE_CHECKING:
    from ...model.elements import Element, Rect
    from ...model.pathdata.data import BBox

__all__ = ["DeviceFrame", "FitMode", "content_size", "device_size", "fitted", "frame_group", "lifted", "marked", "role"]

FitMode = Literal["contain", "cover", "fill"]
E = TypeVar("E")


def device_size(size: str | PageSize | tuple[float, float]) -> tuple[float, float]:
    """The width and height in user units of a screen given as a size name, a :class:`~svgwriter.PageSize` or a pair."""
    width, height = (side.to_user_units() for side in resolve_size(size).lengths)
    return width, height


def content_size(size: str | PageSize | tuple[float, float] | None, content: Element | None,
                 minimum: tuple[float, float], *, empty: tuple[float, float] | None = None) -> tuple[float, float]:
    """The screen's size: *size* when given, else the content's own size and at least *minimum*.

    Without content to measure it is *empty*, or *minimum* when that is None.
    """
    if size is not None:
        return device_size(size)
    box = None if content is None else content.bbox
    if box is None:
        return minimum if empty is None else empty
    return max(box.width, minimum[0]), max(box.height, minimum[1])


def lifted(element: E, level: float) -> E:
    """*element* raised *level* steps off the page by an elevation shadow; unchanged at level 0."""
    if level < 0:
        raise ValueError(f"a frame's shadow is a level of 0 or more, got {level!r}")
    if level:
        from ..._internal._presets import FILTERS

        element.filter = FILTERS.get("elevation")(level)  # type: ignore[attr-defined]
    return element


class DeviceFrame(Group):
    """A device drawn around content: a phone, a tablet, a laptop or a window, made by :mod:`svgwriter.frames`.

    Everything a :class:`~svgwriter.Group` does works on it. :attr:`screen` is the area the content shows in, a
    placement target like any element (``label.place(frame.screen.top_right)``), and :attr:`display` is the
    content as given.

    Examples
    --------
    >>> import svgwriter as svg
    >>> frame = svg.frames.phone(svg.rect(0, 0, 360, 760, fill="teal"))
    >>> frame.screen.bbox
    BBox(x=14.0, y=14.0, width=360.0, height=760.0)
    >>> frame.display.get("fill")
    'teal'
    """

    @property
    def screen(self) -> Rect:
        """The screen: the rectangle the content is fitted to and clipped by.

        It is a child of the frame, so its points (``center``, ``top_left``, ...) and :attr:`bbox` place other
        elements on the screen wherever the frame moves.

        Examples
        --------
        >>> import svgwriter as svg
        >>> frame = svg.frames.browser(None, size=(640, 400)).translate(10, 10)
        >>> doc = svg.Document(700, 520)
        >>> _ = doc.add(frame)
        >>> tag = doc.add(svg.text("Live", font_size=12)).place(frame.screen.center)
        >>> round(tag.position.x), round(tag.position.y)
        (330, 262)
        """
        return self._part(SCREEN)  # type: ignore[return-value]

    @property
    def display(self) -> Element | None:
        """The content shown on the screen, as it was given (its fitting is on the group around it), or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(10, 10, 10)
        >>> svg.frames.phone(dot).display is dot
        True
        """
        holder = self._part(CONTENT)
        children = [child for child in holder.children if not isinstance(child, str)]
        return children[0] if children else None  # type: ignore[return-value]

    def _part(self, name: str) -> Any:
        for element in self.iter():
            if element.__dict__.get(PART) == name:
                return element
        raise LookupError(f"this frame has no {name}: it was changed after it was drawn")


def marked(element: Any, name: str) -> Any:
    """*element*, marked as the frame part *name*."""
    element.__dict__[PART] = name
    return element


def role(name: str) -> str:
    """The theme role ``frame.<name>``."""
    return f"frame.{name}"


def frame_group(maker: str, color_scheme: str, properties: dict[str, Any]) -> DeviceFrame:
    """The frame's group, showing the theme's *color_scheme* side, with the caller's *properties*.

    Raises
    ------
    TypeError
        For ``dark=``, which ``color_scheme=`` replaced.
    """
    if "dark" in properties:
        raise TypeError(f"{maker}() takes color_scheme=\"dark\" for a dark frame and content (formerly dark=True)")
    return DeviceFrame(color_scheme=color_scheme, **properties)


def fitted(content: Element | None, box: BBox, mode: FitMode | None) -> Group:
    """A group holding *content*, scaled into *box* by *mode* and lined up with its top.

    With *mode* None the content keeps its size and its top left corner moves to the box's.
    """
    holder = marked(Group(), CONTENT)
    if content is None:
        return holder
    holder.add(content)
    drawn = holder.bbox
    if drawn is None or drawn.width <= 0 or drawn.height <= 0:
        return holder
    if mode is None:
        holder.translate(box.x - drawn.x, box.y - drawn.y)
    else:
        holder.fit(box, mode=mode, at="top")
    return holder
