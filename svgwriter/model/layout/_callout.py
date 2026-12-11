"""
``Callout``: a speech bubble around its content, the outline (box and tail in one path) sized to fit.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ..elements import Path, Rect
from ..elements.core import Element
from ._box import Box
from ._constants import CALLOUT_PADDING, CALLOUT_RADIUS, CALLOUT_TAIL, CALLOUT_TAIL_OFFSET, POINTS
from ._layout import _style_box
from ._lengths import resolve
from ._pins import point_name
from ._text import TextBlock

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, PaddingLike, PaintLike

__all__ = ["Callout"]


@component("callout")
class Callout(Box):
    """A speech bubble: its content in a padded box whose outline runs out to a tail, as one path.

    The content is text (a string becomes a :class:`TextBlock`, which wraps when the callout has a `width`
    or `max_width`) or any elements, layered and aligned like a :class:`Box`. The bubble is the callout's
    :attr:`~Layout.box`: it sizes to the content plus padding and is drawn again when the content or the
    tail changes. The tail's tip sits at a point of the box (`tail`) moved by `tail_offset`, so it follows the
    box as it grows. See :class:`Layout` for the size options and the box parameters.

    Parameters
    ----------
    *children : str or Element
        What the bubble holds; strings become text blocks.
    tail : str, optional
        The point of the box the tip starts from: ``"bottom-left"``, ``"bottom"``, ``"bottom-right"``,
        ``"left"``, ``"right"``, ``"top-left"``, ``"top"``, ``"top-right"``. Defaults to ``"bottom-left"``.
    tail_offset : (length, length), optional
        Where the tip lies from that point, right and down. Defaults to ``(16, 14)``: below the bottom edge,
        a little in from the corner.
    padding : length or sequence of lengths, optional
        Space between the outline and the content. Defaults to 8.
    fill : str, Color or paint, optional
        Bubble fill. Defaults to the theme's ``"surface"`` role.
    radius : length, optional
        Corner radius of the box. Defaults to 8.
    **kwargs
        `stroke`, `stroke_width`, `shadow`, `align`, `width`, `max_width` and the other :class:`Box` and
        ``<g>`` arguments.

    Examples
    --------
    >>> import svgwriter as svg
    >>> say = svg.Callout("Hello there!", font_size=14, stroke="#334155")
    >>> say.parts.bubble.tag, say.parts.content.text_content
    ('path', 'Hello there!')
    >>> round(say.parts.bubble.bbox.height - say.bbox.height)
    14

    Text wraps to a fixed width, and the tail can leave another side:

    >>> note = svg.Callout("A longer remark that needs two lines", width=180, tail="right", tail_offset=(16, 0))
    >>> len(note.parts.content.lines)
    2
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "tail": ("tail", CALLOUT_TAIL), "tail_offset": ("tail_offset", CALLOUT_TAIL_OFFSET),
        "padding": ("padding", CALLOUT_PADDING), "radius": ("_bubble_radius", CALLOUT_RADIUS)}

    def __init__(
        self,
        *children: str | Child,
        tail: str = CALLOUT_TAIL,
        tail_offset: Sequence[LayoutLength] = CALLOUT_TAIL_OFFSET,
        padding: PaddingLike = CALLOUT_PADDING,
        fill: PaintLike = "surface",
        radius: LayoutLength | None = CALLOUT_RADIUS,
        **kwargs: Any,
    ) -> None:
        self.tail = tail
        self.tail_offset = tail_offset
        content = [TextBlock(item) if isinstance(item, str) else item for item in children]
        super().__init__(*content, padding=padding, fill=fill, radius=radius, **kwargs)

    @property
    def tail(self) -> str:
        """The point of the box the tail's tip starts from.

        Examples
        --------
        >>> import svgwriter as svg
        >>> say = svg.Callout("Hi")
        >>> say.tail, say.tail_offset = "top-right", (-16, -14)
        >>> say.parts.bubble.bbox.y < 0
        True
        """
        return self._tail

    @tail.setter
    def tail(self, value: str) -> None:
        self._tail = point_name(value).replace("_", "-")

    @property
    def tail_offset(self) -> tuple[LayoutLength, LayoutLength]:
        """Where the tip lies from the :attr:`tail` point, right and down.

        Examples
        --------
        >>> import svgwriter as svg
        >>> say = svg.Callout("Hi", tail_offset=(10, 30))
        >>> round(say.parts.bubble.bbox.height - say.bbox.height)
        30
        """
        return self._tail_offset

    @tail_offset.setter
    def tail_offset(self, value: Sequence[LayoutLength]) -> None:
        if isinstance(value, str) or len(value) != 2:
            raise ValueError(f"tail_offset is an (x, y) pair, got {value!r}")
        for part in value:
            resolve(part)
        self._tail_offset = (value[0], value[1])

    @property
    def _bubble_radius(self) -> Any:
        return self._box_options.get("radius")

    def _layout_parts(self) -> dict[str, Element]:
        """The bubble outline and the content (the first child)."""
        found: dict[str, Element] = {}
        if self.box is not None:
            found["bubble"] = self.box
        content = next(iter(self.slots), None)
        if content is not None:
            found["content"] = content
        return found

    def _part_baseline(self, name: str) -> dict[str, Any]:
        if name != "bubble":
            content = next(iter(self.slots), None)
            return {} if content is None else dict(content.attributes)
        fresh = Rect(0, 0, 1, 1)
        _style_box(fresh, self._box_options)
        fresh.attributes.pop("rx", None)
        return dict(fresh.attributes)

    def _part_edits(self) -> dict[str, dict[str, Any]]:
        edits = super()._part_edits()
        edits.pop("content", None)
        return edits

    def _build_box(self) -> None:
        """Make or restyle the bubble path (always present: a callout is its bubble)."""
        bubble = self.box
        if bubble is None:
            bubble = Path("M0 0")
            self._box_child = bubble  # type: ignore[assignment]
            self.insert(0, bubble)
        options = dict(self._box_options)
        if not any(name in options for name in ("fill", "stroke", "shadow")):
            options["fill"] = "surface"
        _style_box(bubble, options)  # type: ignore[arg-type]
        bubble.attributes.pop("rx", None)

    def _fit_box(self, rect: Any) -> None:
        from ...library.paths import callout

        width, height = self._size
        fx, fy = POINTS[self._tail.replace("-", "_")]
        scale = self._scale
        tip = (fx * width + resolve(self._tail_offset[0], scale), fy * height + resolve(self._tail_offset[1], scale))
        radius = self._box_options.get("radius")
        outline = callout(0.0, 0.0, max(width, 1e-6), max(height, 1e-6), tail=tip,
                          corner_radius=CALLOUT_RADIUS if radius is None else resolve(radius, scale))
        d = outline.attributes.get("d")
        if rect.attributes.get("d") != d:
            rect.attributes["d"] = d
