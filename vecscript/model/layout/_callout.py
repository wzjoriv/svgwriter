"""
``Callout``: a speech bubble around its content, the outline (box and tail in one path) sized to fit.
"""

from __future__ import annotations

import math
import weakref
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ..._internal._constants import CALLOUT_SHAPE
from ..._internal._tree import link_id, linked
from ..elements import Path, Rect
from ..elements.core import Element
from ..pathdata.data import BBox, Point
from ..theme.theme import theme_for
from ._constants import CALLOUT_TAIL, CALLOUT_TAIL_OFFSET, POINTS
from ._corners import is_per_corner, is_per_side
from ._layout_box import single_length, style_box
from ._lengths import edges, resolve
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
        ``"shout"``, another name in ``vs.registry.callout``, or an outline function. Defaults to
        ``"speech"``.
    tail : str or (length, length), optional
        The point of the box the tip starts from: ``"bottom_left"``, ``"bottom"``, ``"bottom_right"``,
        ``"left"``, ``"right"``, ``"top_left"``, ``"top"``, ``"top_right"``; or the tip itself as an
        ``(x, y)`` point from the box's top-left corner, as :func:`vecscript.paths.callout` takes it (then
        `tail_offset` is ignored). Defaults to None: ``"bottom_left"``, or with a `target` the point facing it.
    tail_offset : (length, length), optional
        Where the tip lies from that point, right and down. Defaults to None: 14 out from the box on the
        tail's side, and 16 in from a corner (``(16, 14)`` for ``"bottom_left"``, ``(-14, 0)`` for
        ``"left"``). Ignored with a `target`.
    target : Element, optional
        An element the tip points at, stopping just off its outline (the edge of a circle, a diamond, a
        turned shape, the shapes of a group, the box of a text), wherever either of them moves
        (:attr:`target`). Saved with the callout as a link to the target's id. Defaults to None.
    padding : length or sequence of lengths, optional
        Space between the outline and the content. Defaults to None, the theme's ``callout.padding`` dimension
        (8 in ``default``).
    fill : str, Color or paint, optional
        Bubble fill. Defaults to the theme's ``"surface"`` role.
    corner_radius : length, optional
        Corner radius of the box. Defaults to None, the theme's ``callout.radius`` (8 in ``default``, which
        follows ``dimensions.radius``).
    **kwargs
        `stroke`, `stroke_width`, `shadow`, `align`, `width`, `max_width` and the other :class:`Overlay` and
        ``<g>`` arguments.

    Examples
    --------
    >>> import vecscript as vs
    >>> say = vs.Callout("Hello there!", font_size=14, stroke="#334155")
    >>> say.parts.bubble.tag, say.parts.content.text_content
    ('path', 'Hello there!')
    >>> round(say.parts.bubble.bbox.height - say.bbox.height)
    14

    Text wraps to a fixed width, and the tail can leave another side:

    >>> note = vs.Callout("A longer remark that needs two lines", width=180, tail="right", tail_offset=(16, 0))
    >>> len(note.parts.content.lines)
    2

    The tail can point at another element and follow it, stopping just off its outline:

    >>> doc = vs.Document(300, 200)
    >>> star = doc.paths.star(250, 150, 20)
    >>> tip = doc.add(vs.Callout("Look!", target=star))
    >>> round(tip.parts.bubble.bbox.right) > round(tip.bbox.right)
    True
    >>> again = vs.Document.from_string(doc.to_string())
    >>> again.root[2].target.id == star.id
    True
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "shape": ("shape", CALLOUT_SHAPE), "tail": ("tail", None), "tail_offset": ("tail_offset", None),
        "target": ("target", None), "padding": ("_padding_given", None),
        "corner_radius": ("_bubble_radius", None)}
    _references: ClassVar[frozenset[str]] = frozenset({"target"})
    """Parameters that name an element elsewhere in the document; saved as links to its id."""
    _padding_given: PaddingLike | None = None

    def __init__(
        self,
        *children: str | Child,
        shape: str | Outline = CALLOUT_SHAPE,
        tail: str | Sequence[LayoutLength] | None = None,
        tail_offset: Sequence[LayoutLength] | None = None,
        target: Element | None = None,
        padding: PaddingLike | None = None,
        fill: PaintLike = "surface",
        corner_radius: LayoutLength | None = None,
        **kwargs: Any,
    ) -> None:
        self.shape = shape
        self.tail = tail
        self.tail_offset = tail_offset
        self._target: Any = None
        content = [TextBlock(item) if isinstance(item, str) else item for item in children]
        super().__init__(*content, padding=0 if padding is None else padding, fill=fill, corner_radius=corner_radius,
                         **kwargs)
        self._padding_given = padding
        self.target = target

    @property  # type: ignore[override]
    def _padding(self) -> PaddingLike:
        given = self._padding_given
        return theme_for(self).dimensions["callout.padding"] if given is None else given

    @_padding.setter
    def _padding(self, value: PaddingLike | None) -> None:
        self._padding_given = value

    @property
    def padding(self) -> PaddingLike:
        """Space between the outline and the content; None for the theme's ``callout.padding``.

        Examples
        --------
        >>> import vecscript as vs
        >>> say = vs.Callout("Hi")
        >>> say.padding
        8
        >>> say.padding = 2
        >>> say.padding
        2
        """
        return self._padding

    @padding.setter
    def padding(self, value: PaddingLike | None) -> None:
        if value is not None:
            edges(value)
        self._padding = value

    @property
    def shape(self) -> str | Outline:
        """The bubble's outline: a name in ``vs.registry.callout`` or an outline function.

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
        >>> import vecscript as vs
        >>> say = vs.Callout("Hmm...", shape="thought")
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
    def tail(self) -> str | tuple[LayoutLength, LayoutLength] | None:
        """The point of the box the tail's tip starts from, or the tip as an ``(x, y)`` point from the box's top-left.

        None means ``"bottom_left"``, or the point facing :attr:`target`.

        Raises
        ------
        ValueError
            If it is neither a point name nor an ``(x, y)`` pair.

        Examples
        --------
        >>> import vecscript as vs
        >>> say = vs.Callout("Hi")
        >>> say.tail, say.tail_offset = "top_right", (-16, -14)
        >>> say.parts.bubble.bbox.y < 0
        True
        >>> say.tail = (-30, 60)
        >>> bubble = say.parts.bubble.bbox
        >>> bubble.x, bubble.y + bubble.height
        (-30.0, 60.0)
        """
        return self._tail

    @tail.setter
    def tail(self, value: str | Sequence[LayoutLength] | None) -> None:
        if value is None or isinstance(value, str):
            self._tail = None if value is None else point_name(value)
            return
        if len(value) != 2:
            raise ValueError(f"tail is a point name or an (x, y) pair, got {value!r}")
        for part in value:
            resolve(part)
        self._tail = (value[0], value[1])

    @property
    def target(self) -> Element | None:
        """The element the tail points at, or None; the tip follows it when either moves.

        The tip stops :attr:`~vecscript.Theme.dimensions` ``callout.target_gap`` (4 in ``default``) short of
        what the target draws, on the way from the tail's point of the box toward the middle of the target:
        the outline of a shape, turned and scaled as it is drawn; the outlines of a group's shapes; the box
        of a text or an image, turned with it. Assigning gives the target an id when it has none, which the
        saved callout links to, so a reopened file points at the same element.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(300, 200)
        >>> dot = doc.circle(250, 30, 5)
        >>> say = doc.add(vs.Callout("Here", target=dot))
        >>> say.target is dot, dot.id, round(say.parts.bubble.bbox.right)
        (True, 'circle1', 241)
        """
        ref = self.__dict__.get("_target")
        held = None if ref is None else ref()
        return None if held is None else linked(self, held)

    @target.setter
    def target(self, value: Element | None) -> None:
        from ..._internal._follow import track, untrack

        if value is not None:
            link_id(value, self)
        self._target = None if value is None else weakref.ref(value)
        if value is None:
            if "_kept" not in self.__dict__:
                untrack(self)
        else:
            track(self)

    def _follow_sources(self) -> tuple[Element | None, ...]:
        return (*super()._follow_sources(), *(() if self._target is None else (self.target,)))

    def _follow_redo(self) -> None:
        if "_kept" in self.__dict__:
            super()._follow_redo()
        object.__setattr__(self, "_stamp", None)

    def _follow_copied(self, placed: Mapping[int, Element]) -> None:
        """Point a clone at the copy of its target when the target was cloned with it."""
        super()._follow_copied(placed)
        held = None if self._target is None else self._target()
        moved = None if held is None else placed.get(id(held))
        if moved is not None:
            self._target = weakref.ref(moved)

    def _box_paint(self) -> BBox | None:
        """The bubble's paint, or with a :attr:`target` the box alone (and the bubble's stroke): a tail
        reaching out to another element takes no room in a parent layout, which would move the callout
        and so the tail again."""
        if self._target is None:
            return super()._box_paint()
        width, height = self._size
        stroke = self.box.get("stroke")
        half = 0.0 if stroke in (None, "none") else float(resolve(single_length(
            self._box_options.get("stroke_width")) or 1, self._scale)) / 2
        return BBox(-half, -half, width + 2 * half, height + 2 * half)

    def _aim(self, width: float, height: float) -> tuple[str, tuple[float, float]] | None:
        """The tail point facing the target and the tip just off the target's outline, in the callout's frame."""
        from ..._internal._aim import outline_hit
        from ..._internal._follow import box_exit, box_in

        target = self.target
        box = box_in(target, self) if target is not None else None
        if target is None or box is None:
            return None
        x, y, w, h = box
        cx, cy = x + w / 2, y + h / 2
        dx, dy = cx - width / 2, cy - height / 2
        if isinstance(self._tail, str):
            name = self._tail
        else:
            column = "left" if dx < -width / 2 else "right" if dx > width / 2 else ""
            row = "top" if dy < -height / 2 else "bottom" if dy > height / 2 else ""
            name = "_".join(part for part in (row, column) if part) or ("right" if abs(dx) >= abs(dy) else "bottom")
        fx, fy = POINTS[name]
        bx, by = fx * width, fy * height
        hit = outline_hit(target, self, (bx, by), (cx, cy))
        ex, ey = box_exit(box, bx - cx, by - cy) if hit is None else hit
        reach = math.hypot(bx - ex, by - ey)
        gap = float(theme_for(self).dimensions["callout.target_gap"])
        if reach > gap:
            ex, ey = ex + (bx - ex) * gap / reach, ey + (by - ey) * gap / reach
        return name, (ex, ey)

    @property
    def tail_offset(self) -> tuple[LayoutLength, LayoutLength] | None:
        """Where the tip lies from the :attr:`tail` point, right and down; None for out from the tail's side.

        Examples
        --------
        >>> import vecscript as vs
        >>> say = vs.Callout("Hi", tail_offset=(10, 30))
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
        if self._drawn_box is not None:
            found["bubble"] = self._drawn_box
        content = next(iter(self.slots), None)
        if content is not None:
            found["content"] = content
        return found

    def _part_baseline(self, name: str) -> dict[str, Any]:
        if name != "bubble":
            content = next(iter(self.slots), None)
            return {} if content is None else dict(content.attributes)
        fresh = Rect(0, 0, 1, 1)
        style_box(fresh, self._box_options, theme_for(self))
        fresh.attributes.pop("rx", None)
        return dict(fresh.attributes)

    def _part_edits(self) -> dict[str, dict[str, Any]]:
        edits = super()._part_edits()
        edits.pop("content", None)
        return edits

    def _wants_box(self, shape: Element) -> bool:
        """Always: a callout is its bubble."""
        return True

    def _build_box(self) -> None:
        """Make or restyle the bubble path (always drawn: a callout is its bubble)."""
        options = self._box_options
        if is_per_corner(options.get("corner_radius")) or is_per_side(options.get("stroke_width")):
            raise ValueError("a callout's corner_radius and stroke_width are one length each, the same all round")
        bubble = self._box_child
        if bubble is None:
            bubble = Path("M0 0")
            self._box_child = bubble  # type: ignore[assignment]
            self.insert(0, bubble)
        options = dict(self._box_options)
        if not any(name in options for name in ("fill", "stroke", "shadow")):
            options["fill"] = "surface"
        style_box(bubble, options, self._paint_theme())
        bubble.attributes.pop("rx", None)

    @property
    def tip(self) -> Point:
        """The point of the tail's tip, in the coordinates of :attr:`bbox`: what the callout points at.

        It follows the box, `tail`, `tail_offset` and :attr:`target`; with a target it is just off its outline.

        Examples
        --------
        >>> import vecscript as vs
        >>> say = vs.Callout("Hi", tail="bottom", tail_offset=(0, 20))
        >>> say.tip.y - say.bbox.bottom
        20.0

        Place something where a callout points:

        >>> dot = vs.circle(0, 0, 3)
        >>> dot.center = say.tip
        >>> dot.center == say.tip
        True
        """
        self.settle()
        width, height = self._size
        x, y = self._tip_in_box(width, height, self._aim(width, height))
        return self.matrix @ (x, y)

    def _tip_in_box(self, width: float, height: float,
                    aim: tuple[str, tuple[float, float]] | None) -> tuple[float, float]:
        """The tail's tip from the top-left corner of a *width* by *height* box, aimed at *aim* (see :meth:`_aim`)."""
        scale = self._scale
        point = self._tail if aim is None and isinstance(self._tail, tuple) else None
        tail = (self._tail if isinstance(self._tail, str) else CALLOUT_TAIL) if aim is None else aim[0]
        fx, fy = POINTS[tail]
        offset = self._tail_offset
        if point is not None:
            fx = fy = 0.0
            offset = point
        elif aim is not None:
            offset = (aim[1][0] - fx * width, aim[1][1] - fy * height)
        elif offset is None:
            out, inset = CALLOUT_TAIL_OFFSET[1], CALLOUT_TAIL_OFFSET[0]
            ox = out if fx == 1 and fy == 0.5 else -out if fx == 0 and fy == 0.5 else inset * (1 - 2 * fx)
            oy = 0.0 if fy == 0.5 else out * (2 * fy - 1)
            if fx == 0.5:
                ox = 0.0
            offset = (ox, oy)
        return fx * width + resolve(offset[0], scale), fy * height + resolve(offset[1], scale)

    def _fit_box(self, rect: Any) -> None:
        from ...library.paths import callout

        width, height = self._size
        scale = self._scale
        tip = self._tip_in_box(width, height, self._aim(width, height))
        corner_radius = single_length(self._box_options.get("corner_radius"))
        outline = callout(0.0, 0.0, max(width, 1e-6), max(height, 1e-6), tail=tip, shape=self._shape,
                          corner_radius=theme_for(self).dimensions["callout.radius"] if corner_radius is None
                          else resolve(corner_radius, scale))
        d = outline.attributes.get("d")
        if rect.attributes.get("d") != d:
            rect.attributes["d"] = d
