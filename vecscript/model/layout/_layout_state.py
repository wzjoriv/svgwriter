"""
The state every part of a layout shares: its options, its arranged size and its box, as class defaults.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from ..elements import Group, Path, Rect
from ._constants import VISUAL
from ._lengths import Edges

if TYPE_CHECKING:
    from ...types import LayoutLength, PaddingLike

__all__ = ["LayoutState"]


class LayoutState(Group):
    """The fields of :class:`Layout` that its parts (size, box, children, arranging) read and set."""

    _arranges_children: ClassVar[bool] = True
    _line_boxes: ClassVar[bool] = False
    _pad: Edges = Edges(0.0, 0.0, 0.0, 0.0)
    """The padding in user units during an arrangement."""
    _scale: float = 1.0
    """User units per CSS pixel during an arrangement."""
    _size: tuple[float, float] = (0.0, 0.0)
    _padding: PaddingLike = 0
    _width: LayoutLength | None = None
    _height: LayoutLength | None = None
    _arranging: bool = False
    _stamp: tuple[object, tuple[object, ...]] | None = None
    """The generation and context of the last clean arrangement; it holds while both are unchanged."""
    _box_child: Rect | Path | None = None
    _box_styled: dict[str, Any] | None = None
    """The box attributes as the box parameters last styled them, to tell what was set on the box since."""
    _border_child: Path | None = None
    """The border path of a stroke whose width differs between sides."""
    _box_options: ClassVar[dict[str, Any]] = {}
    """The box parameters that are set (`fill`, `stroke`, `stroke_width`, `corner_radius`, `shadow`); replaced, never mutated."""
    _stretched: tuple[float | None, float | None] = (None, None)
    _referred: tuple[float | None, float | None] = (None, None)
    _min_width: LayoutLength | None = None
    _max_width: LayoutLength | None = None
    _min_height: LayoutLength | None = None
    _max_height: LayoutLength | None = None
    _aspect_ratio: float | None = None
    _clip: bool = False
    _clip_box: Rect | None = None
    _takes_children: ClassVar[bool] = True
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "padding": ("padding", 0), "width": ("width", None), "height": ("height", None),
        "min_width": ("min_width", None), "max_width": ("max_width", None), "min_height": ("min_height", None),
        "max_height": ("max_height", None), "aspect_ratio": ("aspect_ratio", None), "clip": ("clipped", False),
        "fill": ("_box_fill", None), "stroke": ("_box_stroke", None), "stroke_width": ("_box_stroke_width", None),
        "corner_radius": ("corner_radius", None), "shadow": ("shadow", None),
        "sizing": ("sizing", VISUAL)}
    """Each constructor argument a layout saves: the property holding it and its default (left out when equal)."""
