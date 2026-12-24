"""
Presets that reveal or remove an element: draw-on, create/erase, write, wipes and the typewriter.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from ..._internal._boxes import measured_box
from ..._internal._constants import WIPE_MASK, WIPE_SIDES, WRITE_LAG
from ..theme.theme import motion_defaults
from ._motion_parts import create_part, ink, longest_contour, parts, soft_window, texts
from ._motion_transform import timing
from .animation import Animate, Ease

if TYPE_CHECKING:
    from ...types import EaseLike
    from ._motion import Motion
    from .core import Element

__all__ = ["RevealPresets"]


class RevealPresets:
    """Presets that reveal or remove the element; mixed into :class:`~svgwriter.model.elements.Motion`."""

    __slots__ = ()

    element: Element

    def _add(self, animation: Element) -> Motion:
        raise NotImplementedError

    def draw(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
             freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Draw the stroke on from its start, as if by a pen (dash offset from full length to 0)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        from ...ops.measure import length

        total = length(self.element.local_outline())  # type: ignore[attr-defined]
        self.element.update(stroke_dasharray=f"{total:.4g} {total:.4g}", stroke_dashoffset=f"{total:.4g}")
        return self._add(Animate(attribute_name="stroke-dashoffset", from_=f"{total:.4g}", to=0,
                                 **timing(duration, begin, repeat, freeze, ease)))

    def create(self, duration: float | None = None, *, begin: float = 0.0, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Draw the outline on, then fade the fill in; a group creates every child at once.

        A shape without a stroke is drawn with its fill color. Every contour
        starts drawing together, at the same pen speed. *ease* shapes the
        drawing and the fade each.
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        for part in parts(self.element):
            create_part(part, longest_contour(part), ink(part), duration, begin, freeze, ease=ease)
        return cast("Motion", self)

    def erase(self, duration: float | None = None, *, begin: float = 0.0, freeze: bool = True,
              ease: EaseLike | None = None) -> Motion:
        """The reverse of :meth:`create`: fade the fill out, then draw the outline off."""
        duration, ease = motion_defaults(self.element, duration, ease)
        for part in parts(self.element):
            create_part(part, longest_contour(part), ink(part), duration, begin, freeze, reverse=True, ease=ease)
        return cast("Motion", self)

    def write(self, duration: float | None = None, *, begin: float = 0.0, freeze: bool = True,
              ease: EaseLike | None = None) -> Motion:
        """Create a ``<text>`` character by character (a group child by child), each starting before the last ends.

        *ease* spaces the starts along the curve and shapes each character's drawing.
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        from .text import TSpan

        element = self.element
        if element.tag == "text":
            text = element.text_content
            if not text:
                return cast("Motion", self)
            length, paint = longest_contour(element), ink(element)
            element.text_content = ""
            pieces: list[tuple[Element, float, tuple[bool, float]]] = []
            for char in text:
                span = TSpan(char)
                element.add(span)
                pieces.append((span, length, paint))
        else:
            pieces = [(part, longest_contour(part), ink(part)) for part in parts(element)]
        run = duration / (1 + WRITE_LAG * (len(pieces) - 1)) if pieces else duration
        curve = Ease("linear" if ease is None else ease)
        for index, (piece, length, paint) in enumerate(pieces):
            start = begin + (duration - run) * curve.time_of(index * WRITE_LAG * run / (duration - run)) if duration > run else begin
            create_part(piece, length, paint, run, start, freeze, ease=ease)
        return cast("Motion", self)

    def wipe_in(self, side: str = "left", duration: float | None = None, *, soft: float = 0.0, begin: float = 0.0,
                repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Reveal the element from one side, or from its center, behind a moving edge.

        Parameters
        ----------
        side : str, optional
            Where the reveal starts: ``"left"``, ``"right"``, ``"top"``, ``"bottom"``, or ``"center"``
            for a circle growing from the middle. Defaults to ``"left"``.
        duration : float, optional
            Seconds the reveal takes. Defaults to None, the theme's motion duration (1 s unless set).
        soft : float, optional
            Width of a feathered edge, as a share of the element's size: the element fades in across
            its pixels behind the edge instead of appearing under a hard one. ``0`` is a hard edge.
            Defaults to 0.0.
        begin : float, optional
            Seconds before it starts. Defaults to 0.0.
        repeat : float or str, optional
            ``repeatCount``: a number or ``"indefinite"``. Defaults to None (once).
        freeze : bool, optional
            Keep the end state. Defaults to True.
        ease : str or callable, optional
            Easing name or curve. Defaults to None, the theme's motion easing (linear unless set).

        Returns
        -------
        Motion
            This object, for chaining.

        See Also
        --------
        wipe_out : The reverse: the element disappears towards *side*.

        Raises
        ------
        ValueError
            If *side* is not one of the names above, or *soft* is negative.
        TypeError
            If the element has no size.

        Notes
        -----
        A hard edge is a growing clip. A soft edge, and the center, are a ``<mask>`` holding a shape
        painted with a gradient (white behind the edge, fading to transparent across it); the shape
        moves, or the circle grows, by animating its plain position or radius, which every SVG viewer
        plays. Equal gradients are written once.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 100, 40)
        >>> _ = card.animate.wipe_in("left", 1, soft=0.25)
        >>> card.get("mask") is not None, card.get("clip-path") is None
        (True, True)
        >>> _ = svg.circle(0, 0, 10).animate.wipe_out("center", 0.5, soft=0.5)
        """
        return self._wipe(side, duration, soft, False, begin, repeat, freeze, ease)

    def wipe_out(self, side: str = "left", duration: float | None = None, *, soft: float = 0.0, begin: float = 0.0,
                 repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Hide the element towards one side, or into its center, behind a moving edge: :meth:`wipe_in` backwards.

        Takes the same arguments as :meth:`wipe_in`.
        """
        return self._wipe(side, duration, soft, True, begin, repeat, freeze, ease)

    def _wipe(self, side: str, duration: float | None, soft: float, out: bool, begin: float,
              repeat: float | str | None, freeze: bool, ease: EaseLike | None) -> Motion:
        duration, ease = motion_defaults(self.element, duration, ease)
        from .shapes import Rect

        if side not in WIPE_SIDES:
            raise ValueError(f"wipe side {side!r}: use one of {', '.join(map(repr, WIPE_SIDES))}")
        if soft < 0:
            raise ValueError(f"soft is a share of the element's size, 0 or more; got {soft}")
        element: Any = self.element
        box = element._pivot_box() if hasattr(element, "_pivot_box") else measured_box(element.local_bbox)
        if box is None:
            raise TypeError(f"<{self.element.tag}> has no size to wipe")
        clock = timing(duration, begin, repeat, freeze, ease)
        if soft > 0 or side == "center":
            window = soft_window(box, side, soft, out, clock)
            window.__dict__[WIPE_MASK] = True
            earlier = getattr(self.element.attributes.get("mask"), "element", None)
            if earlier is not None and earlier.__dict__.get(WIPE_MASK):  # a later wipe narrows the earlier one
                from .structure import Group

                inner = Group()
                for child in list(earlier.children):
                    earlier.remove(child)
                    inner.add(child)
                inner.mask = window  # type: ignore[attr-defined]
                earlier.add(inner)
            else:
                self.element.mask = window  # type: ignore[attr-defined]
            return cast("Motion", self)
        horizontal = side in ("left", "right")
        window = Rect(box.x, box.y, 0 if horizontal else box.width, box.height if horizontal else 0)
        size_name, full = ("width", box.width) if horizontal else ("height", box.height)
        window.set(size_name, full if out else 0)
        window.add(Animate(attribute_name=size_name, from_=full if out else 0, to=0 if out else full, **clock))
        if side in ("right", "bottom"):
            position, start = ("x", box.x + box.width) if horizontal else ("y", box.y + box.height)
            end = box.x if horizontal else box.y
            window.set(position, end if out else start)
            window.add(Animate(attribute_name=position, from_=end if out else start, to=start if out else end,
                                  **clock))
        self.element.clip(window)  # type: ignore[attr-defined]
        return cast("Motion", self)

    def typewriter(self, duration: float | None = None, *, begin: float = 0.0,
                   ease: EaseLike | None = None) -> Motion:
        """Show a ``<text>`` one character at a time over *duration* seconds, as if typed.

        Each character appears at once (like ``show``) in turn; spaces take a turn too, like a key
        press, and *ease* spaces the turns over *duration*. The text stays as written: each character is
        wrapped in place in a hidden ``<tspan>``, so styled ranges and range effects made earlier
        keep working and type along. On a group, its texts type one after another. Only text types;
        to draw a path piece by piece, use ``stagger("draw", by="subpath")``.

        Parameters
        ----------
        duration : float, optional
            Seconds the typing takes. Defaults to None, the theme's motion duration (1 s unless set).
        begin : float, optional
            Seconds before the first character shows. Defaults to 0.0.
        ease : str or callable, optional
            Easing name or curve spacing the characters. Defaults to None, the theme's motion easing
            (linear unless set).

        Returns
        -------
        Motion
            This object, for chaining.

        Raises
        ------
        TypeError
            If the element is not a ``<text>`` and holds none.

        See Also
        --------
        stagger : Any preset on each letter, word or line in turn (``by="letter"``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.text("Hi you", x=0, y=20)
        >>> line[3:6].fill = "tomato"
        >>> _ = line.animate.typewriter(1.2)
        >>> [str(span.children[-1].get("begin")) for span in line.iter() if span.get("visibility") == "hidden"]
        ['0s', '0.2s', '0.6s', '0.8s', '1s']
        >>> line.children[-1].get("fill")
        'tomato'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        from .text import Text

        typed = texts(self.element)
        if not typed:
            raise TypeError(f"typewriter() types text: use it on a <text> or a group holding text, "
                            f"not <{self.element.tag}>")
        curve = Ease("linear" if ease is None else ease)
        Text._type_out(typed, lambda fraction: begin + duration * curve.time_of(fraction))
        return cast("Motion", self)

