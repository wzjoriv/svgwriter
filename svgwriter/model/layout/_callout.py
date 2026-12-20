"""
``Callout``: a speech bubble around its content, the outline (box and tail in one path) sized to fit.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ..._internal._constants import CALLOUT_SHAPE
from ..elements import Path, Rect
from ..elements.core import Element
from ._constants import (
    CALLOUT_PADDING,
    CALLOUT_RADIUS,
    CALLOUT_TAIL,
    CALLOUT_TAIL_OFFSET,
    POINTS,
)
from ._corners import is_per_corner, is_per_side
from ._layout_box import single_length, style_box
from ._lengths import resolve
from ._overlay import Overlay
from ._pins import point_name
from ._text import TextBlock

if TYPE_CHECKING:
    from ...library.paths import Outline
    from ...types import Child, LayoutLength, PaddingLike, PaintLike

__all__ = ["Callout"]


@component("callout")
class Callout(Overlay):
    """A speech bubble: its content in a padded box whose outline runs out to a tail, as one path.

    The content is text (a string becomes a :class:`TextBlock`, which wraps when the callout has a `width`
    or `max_width`) or any elements, layered and aligned like an :class:`Overlay`. The bubble is the callout's
    :attr:`~Layout.box`: it sizes to the content plus padding and is drawn again when the content or the
    tail changes. The tail's tip sits at a point of the box (`tail`) moved by `tail_offset`, so it follows the
    box as it grows. See :class:`Layout` for the size options and the box parameters.

    Parameters
    ----------
    *children : str or Element
        What the bubble holds; strings become text blocks.
    shape : str or callable, optional
        The bubble's outline (:attr:`shape`): ``"speech"``, ``"rect"``, ``"round"``, ``"thought"``,
        ``"shout"``, another name in ``svg.registry.callout``, or an outline function. Defaults to
        ``"speech"``.
    tail : str, optional
        The point of the box the tip starts from: ``"bottom-left"``, ``"bottom"``, ``"bottom-right"``,
        ``"left"``, ``"right"``, ``"top-left"``, ``"top"``, ``"top-right"``. Defaults to ``"bottom-left"``.
    tail_offset : (length, length), optional
        Where the tip lies from that point, right and down. Defaults to None: 14 out from the box on the
        tail's side, and 16 in from a corner (``(16, 14)`` for ``"bottom-left"``, ``(-14, 0)`` for
        ``"left"``).
    padding : length or sequence of lengths, optional
        Space between the outline and the content. Defaults to 8.
    fill : str, Color or paint, optional
        Bubble fill. Defaults to the theme's ``"surface"`` role.
    corner_radius : length, optional
        Corner radius of the box. Defaults to 8.
    **kwargs
        `stroke`, `stroke_width`, `shadow`, `align`, `width`, `max_width` and the other :class:`Overlay` and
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
        "shape": ("shape", CALLOUT_SHAPE), "tail": ("tail", CALLOUT_TAIL), "tail_offset": ("tail_offset", None),
        "padding": ("padding", CALLOUT_PADDING), "corner_radius": ("_bubble_radius", CALLOUT_RADIUS)}

    def __init__(
        self,
        *children: str | Child,
        shape: str | Outline = CALLOUT_SHAPE,
        tail: str = CALLOUT_TAIL,
        tail_offset: Sequence[LayoutLength] | None = None,
        padding: PaddingLike = CALLOUT_PADDING,
        fill: PaintLike = "surface",
        corner_radius: LayoutLength | None = CALLOUT_RADIUS,
        **kwargs: Any,
    ) -> None:
        self.shape = shape
        self.tail = tail
        self.tail_offset = tail_offset
        content = [TextBlock(item) if isinstance(item, str) else item for item in children]
        super().__init__(*content, padding=padding, fill=fill, corner_radius=corner_radius, **kwargs)

    @property
    def shape(self) -> str | Outline:
        """The bubble's outline: a name in ``svg.registry.callout`` or an outline function.

        The presets are ``"speech"`` (a rounded box and a pointed tail), ``"rect"`` (square corners),
        ``"round"`` (a pill), ``"thought"`` (a cloud and a trail of circles) and ``"shout"`` (a jagged
        burst). A function ``outline(box, tail, radius)`` (or ``outline(box, tail)``) returns a path, an
        element with an outline or path data for the padded content *box* (a :class:`BBox`) and the tip's
        *tail* point.

        Raises
        ------
        UnknownNameError
            For a name no outline is registered under.

        Examples
        --------
        >>> import svgwriter as svg
        >>> say = svg.Callout("Hmm...", shape="thought")
        >>> say.shape = "shout"
        >>> say.parts.bubble.tag
        'path'
        """
        return self._shape

    @shape.setter
    def shape(self, value: str | Outline) -> None:
        if isinstance(value, str):
            from ...library.paths import OUTLINES

            OUTLINES.get(value)
        elif not callable(value):
            raise TypeError(f"shape is an outline name or function, got {type(value).__name__}")
        self._shape = value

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
    def tail_offset(self) -> tuple[LayoutLength, LayoutLength] | None:
        """Where the tip lies from the :attr:`tail` point, right and down; None for out from the tail's side.

        Examples
        --------
        >>> import svgwriter as svg
        >>> say = svg.Callout("Hi", tail_offset=(10, 30))
        >>> round(say.parts.bubble.bbox.height - say.bbox.height)
        30
        """
        return self._tail_offset

    @tail_offset.setter
    def tail_offset(self, value: Sequence[LayoutLength] | None) -> None:
        if value is None:
            self._tail_offset = None
            return
        if isinstance(value, str) or len(value) != 2:
            raise ValueError(f"tail_offset is an (x, y) pair, got {value!r}")
        for part in value:
            resolve(part)
        self._tail_offset = (value[0], value[1])

    @property
    def _bubble_radius(self) -> Any:
        return self._box_options.get("corner_radius")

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
        style_box(fresh, self._box_options)
        fresh.attributes.pop("rx", None)
        return dict(fresh.attributes)

    def _part_edits(self) -> dict[str, dict[str, Any]]:
        edits = super()._part_edits()
        edits.pop("content", None)
        return edits

    def _build_box(self) -> None:
        """Make or restyle the bubble path (always present: a callout is its bubble)."""
        options = self._box_options
        if is_per_corner(options.get("corner_radius")) or is_per_side(options.get("stroke_width")):
            raise ValueError("a callout's corner_radius and stroke_width are one length each, the same all round")
        bubble = self.box
        if bubble is None:
            bubble = Path("M0 0")
            self._box_child = bubble  # type: ignore[assignment]
            self.insert(0, bubble)
        options = dict(self._box_options)
        if not any(name in options for name in ("fill", "stroke", "shadow")):
            options["fill"] = "surface"
        style_box(bubble, options)
        bubble.attributes.pop("rx", None)

    def _fit_box(self, rect: Any) -> None:
        from ...library.paths import callout

        width, height = self._size
        fx, fy = POINTS[self._tail.replace("-", "_")]
        scale = self._scale
        offset = self._tail_offset
        if offset is None:
            out, inset = CALLOUT_TAIL_OFFSET[1], CALLOUT_TAIL_OFFSET[0]
            ox = out if fx == 1 and fy == 0.5 else -out if fx == 0 and fy == 0.5 else inset * (1 - 2 * fx)
            oy = 0.0 if fy == 0.5 else out * (2 * fy - 1)
            if fx == 0.5:
                ox = 0.0
            offset = (ox, oy)
        tip = (fx * width + resolve(offset[0], scale), fy * height + resolve(offset[1], scale))
        corner_radius = single_length(self._box_options.get("corner_radius"))
        outline = callout(0.0, 0.0, max(width, 1e-6), max(height, 1e-6), tail=tip, shape=self._shape,
                          corner_radius=CALLOUT_RADIUS if corner_radius is None else resolve(corner_radius, scale))
        d = outline.attributes.get("d")
        if rect.attributes.get("d") != d:
            rect.attributes["d"] = d
