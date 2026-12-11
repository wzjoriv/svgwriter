"""
Animation presets: show/hide, fades, draw-on, create/write, wipes, typewriter, color changes, morphs, staggers, and the transform presets.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from copy import copy
from typing import TYPE_CHECKING, Any, Concatenate, Generic, cast

from ..._internal._animation._scenes import scene_of
from ..._internal._constants import (
    BLINK_VALUES,
    CONTAINERS,
    CREATE_DRAW_SHARE,
    FOLLOWERS,
    FOREVER,
    ISOLATED_LAYERS,
    MOTION_HELPERS,
    PART_LAYER,
    STAGGER_UNITS,
    WIPE_MASK,
    WIPE_PAD,
    WIPE_SIDES,
    WRITE_LAG,
)
from ..._internal._presets import ANIMATIONS, is_per_frame
from ..._internal._typing import P
from ..theme.theme import motion_defaults
from ._motion_events import Triggered
from ._motion_transform import TransformPresets, timing
from .animation import Animate, AnimateMotion, Ease, Set

if TYPE_CHECKING:
    from ...motion.video import per_frame as _per_frame_presets
    from ...types import EaseLike, EventLike
    from ..pathdata.data import PathData
    from .core import Element
    from .text import Text

__all__ = ["Motion"]


class _PerFrame(Generic[P]):
    """Type-checking stand-in for a per-frame animation on ``element.animate``: its options, without the element and time."""

    def __init__(self, function: Callable[Concatenate[Any, float, P], object]) -> None:
        self.function = function

    def __get__(self, motion: Motion, owner: type | None = None) -> Callable[P, Motion]:
        raise NotImplementedError  # pragma: no cover


def _per_frame(function: Callable[Concatenate[Any, float, P], object]) -> _PerFrame[P]:
    """Type a per-frame animation for editors (a function, so stub generators leave these typing-only names out)."""
    return _PerFrame(function)


def _longest_contour(element: Element) -> float:
    from ...ops.measure import length

    outline = element.local_outline()  # type: ignore[attr-defined]
    return max((length(part) for part in outline.subpaths()), default=0.0)


def _opacity(element: Element) -> float:
    """The element's own ``opacity`` as a number from 0 to 1; 1 when it has none."""
    value = element.get("opacity")
    if value is None:
        return 1.0
    text = str(value).strip()
    try:
        number = float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        return 1.0
    return min(max(number, 0.0), 1.0)


def _parts(element: Element) -> list[Element]:
    from .core import Element

    if element.tag in CONTAINERS:
        return [child for child in element.children if isinstance(child, Element)]
    return [element]


def _ink(element: Element) -> tuple[bool, float]:
    """Give *element* a stroke to draw with (its fill, or black) when it has none; return (filled, fill opacity)."""
    fill = element.get("fill")
    filled = fill is None or str(fill) != "none"
    if element.get("stroke") in (None, "none"):
        element.set("stroke", fill if filled and fill is not None else "black")
    opacity = element.get("fill-opacity")
    return filled, 1.0 if opacity is None else float(opacity)


def _texts(element: Element) -> list[Text]:
    """The ``<text>`` elements in *element* (itself included), without the layers their character ranges made.

    Layout groups are arranged first, so a text block has its lines.
    """
    from ..layout import settle

    settle(element)
    texts =[node for node in element.iter() if node.tag == "text"]
    layers = {id(layer) for text in texts for layer in text.__dict__.get(ISOLATED_LAYERS, {}).values()}
    return [cast("Text", text) for text in texts if id(text) not in layers and not text.__dict__.get(PART_LAYER)]


def _paths(element: Element) -> list[Element]:
    """The ``<path>`` elements in *element* (itself included), without the layers a stagger made of them."""
    return [node for node in element.iter() if node.tag == "path" and not node.__dict__.get(PART_LAYER)]


def _subpath_layers(path: Element) -> list[Element]:
    """Move each subpath of *path* onto a ``<path>`` of its own with the same style, placed right after it.

    *path* stays, hidden, so its geometry and id still answer; the layers draw it piece by piece.
    """
    from .shapes import Path

    pieces = path.local_outline().subpaths()  # type: ignore[attr-defined]
    keep = {key: value if isinstance(value, str) else copy(value) for key, value in path.attributes.items()
            if key not in ("id", "d")}
    layers = []
    for piece in pieces:
        layer = Path(str(piece), attrs=keep)
        vars(layer)[PART_LAYER] = True
        layers.append(layer)
    path.set("visibility", "hidden")
    parent = path.parent
    if parent is None:
        path.__dict__.setdefault(FOLLOWERS, []).extend(layers)
    else:
        at = parent.children.index(path) + 1
        for offset, layer in enumerate(layers):
            parent.insert(at + offset, layer)
    return layers


def _accepted(element: Element) -> str:
    """How *element* can be staggered, for an error message."""
    kinds = ["'child'"]
    if any(True for _ in _paths(element)):
        kinds.append("'subpath'")
    if any(node.tag == "text" for node in element.iter()):
        kinds += ["'letter'", "'word'", "'line'"]
    return f"<{element.tag}> staggers by {' or '.join(kinds)}"


def _soft_window(box: Any, side: str, soft: float, out: bool, clock: dict[str, Any]) -> Element:
    """A ``<mask>`` over *box* whose gradient-painted shape sweeps in from *side* (grows, for the centre).

    The shape carries an opaque part as large as the box and a fading edge *soft* times the box's size;
    its gradient is in its own bounding box, so moving the shape (or growing the circle) moves the edge.
    """
    import math

    from .paint import LinearGradient, Mask, RadialGradient, Stop
    from .shapes import Circle, Rect

    def stops(solid: float) -> list[Stop]:
        return [Stop(offset=0, stop_color="white"), Stop(offset=round(solid, 6), stop_color="white"),
                Stop(offset=1, stop_color="white", stop_opacity=0)]

    def sweep(shape: Element, name: str, start: float, end: float) -> None:
        first, last = (end, start) if out else (start, end)
        shape.set(name, first)
        shape.append(Animate(attribute_name=name, from_=first, to=last, **clock))

    pad = max(box.width, box.height) * WIPE_PAD
    if side == "center":
        reach = math.hypot(box.width, box.height) / 2 + pad
        shape: Element = Circle(box.x + box.width / 2, box.y + box.height / 2, 0,
                                fill=RadialGradient(*stops(1 / (1 + soft))))
        sweep(shape, "r", 0, reach * (1 + soft))
    else:
        horizontal = side in ("left", "right")
        size = box.width if horizontal else box.height
        span, edge = size + 2 * pad, size * soft
        forward = side in ("left", "top")
        far = (1, 0) if horizontal else (0, 1)
        (x1, y1), (x2, y2) = ((0, 0), far) if forward else (far, (0, 0))
        paint = LinearGradient(*stops(span / (span + edge)), x1=x1, y1=y1, x2=x2, y2=y2)
        low = (box.x if horizontal else box.y) - pad
        if horizontal:
            shape = Rect(0, box.y - pad, span + edge, box.height + 2 * pad, fill=paint)
        else:
            shape = Rect(box.x - pad, 0, box.width + 2 * pad, span + edge, fill=paint)
        hidden, shown = (low - span - edge, low) if forward else (low + span, low - edge)
        sweep(shape, "x" if horizontal else "y", hidden, shown)
    return Mask(shape, mask_units="userSpaceOnUse", x=box.x - pad, y=box.y - pad,
                width=box.width + 2 * pad, height=box.height + 2 * pad)


def _start(preset: Callable[..., Any], at: float, options: dict[str, Any]) -> None:
    """Run *preset* from *at* seconds: through its ``begin``, or ``at`` for ``show`` and ``hide``."""
    try:
        names = inspect.signature(preset).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        names = {}  # type: ignore[assignment]
    preset(**{"at" if "at" in names and "begin" not in names else "begin": at}, **options)


def _create(element: Element, length: float, paint: tuple[bool, float], dur: float, begin: float, freeze: bool,
            *, reverse: bool = False, ease: EaseLike | None = None) -> None:
    """Stroke drawn on (or off) by its dash offset, with the fill faded in after (or out before)."""
    filled, opacity = paint
    drawing = dur * CREATE_DRAW_SHARE if filled else dur
    dash = f"{length:.4g}"
    element.set("stroke-dasharray", f"{dash} {dash}")
    if not reverse or element.get("stroke-dashoffset") is None:
        element.set("stroke-dashoffset", 0 if reverse else dash)
    if reverse:
        stroke, fade = (0, dash, begin + dur - drawing), (opacity, 0, begin)
    else:
        stroke, fade = (dash, 0, begin), (0, opacity, begin + drawing)
        if filled:
            element.set("fill-opacity", 0)
    element.append(Animate(attribute_name="stroke-dashoffset", from_=stroke[0], to=stroke[1],
                           **timing(drawing, stroke[2], None, freeze, ease)))
    if filled:
        element.append(Animate(attribute_name="fill-opacity", from_=fade[0], to=fade[1],
                               **timing(dur - drawing, fade[2], None, freeze, ease)))


class Motion(TransformPresets):
    """Animation presets for one element; every method adds SMIL children and returns ``self`` to chain.

    Reach it as ``element.animate``. The SMIL plays in browsers, and
    :meth:`svgwriter.Document.at`, video export and animated GIF/APNG/WebP
    play it too. Each preset takes ``dur`` (seconds), ``begin`` (seconds),
    ``repeat`` (a count, or ``"indefinite"``), ``freeze`` (keep the end
    state; default True) and ``ease``, a timing curve over the whole preset
    (a name such as ``"ease-in-out"``, a bézier 4-tuple, ``("steps", n)`` or
    a function; see :class:`~svgwriter.Ease`). ``show`` and ``hide`` act at
    one instant, so they take only the moment. Presets added with
    :data:`@svg.registry.animation <svgwriter.library.registry.animation>` are methods too, and so are per-frame
    animations (``@svg.registry.animation(per_frame=True)``), which attach to the scene owning the element.

    Parameters
    ----------
    element : Element
        What to animate.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.circle(10, 10, 5, fill="red")
    >>> _ = dot.animate.fade_in(0.5).spin(2, begin=0.5)
    >>> [child.tag for child in dot.children]
    ['animate', 'animateTransform']
    >>> _ = dot.animate.move_to(80, 10, ease="ease-in-out")
    >>> dot.children[-1].get("keySplines")
    '0.42 0 0.58 1'
    """

    __slots__ = ("element",)

    if TYPE_CHECKING:
        bob = _per_frame(_per_frame_presets.bob)
        breathe = _per_frame(_per_frame_presets.breathe)
        wiggle = _per_frame(_per_frame_presets.wiggle)

    def __init__(self, element: Element) -> None:
        self.element = element

    def on(self, event: EventLike, source: Element | None = None) -> Triggered:
        """The presets started by an event instead of the clock: ``el.animate.on("click").pulse()``.

        Each preset's ``begin`` becomes a delay after the event. SVG in browsers and viewers plays the
        animation when the event happens, and can replay it; still images, PDF and video show the resting
        state.

        Parameters
        ----------
        event : str or Event
            ``"click"``, ``"hover"``, ``"leave"``, ``"press"``, ``"release"``, ``"focus"``, ``"blur"``, an SVG
            1.1 event name, or any name registered with ``svg.registry.event``.
        source : Element, optional
            The element the event happens on, such as a button that animates something else. Defaults to
            this element.

        Returns
        -------
        Triggered
            The presets, each returning the same object to chain.

        Raises
        ------
        UnknownNameError
            If *event* is not registered; the message suggests the closest names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(width=80, height=30)
        >>> button = doc.rect(0, 0, 30, 20, id="go")
        >>> ball = doc.circle(50, 10, 5)
        >>> _ = ball.animate.on("click", button).move_to(70, 10, begin=0.2)
        >>> str(ball.children[-1].get("begin"))
        'go.click+0.2s'
        """
        return Triggered(self, event, source)

    def _add(self, animation: Element) -> Motion:
        self.element.append(animation)
        return self

    def __call__(self, name: str, /, *args: Any, **options: Any) -> Motion:
        """Run the animation registered as *name*: ``el.animate("fade_in", 1)``.

        Parameters
        ----------
        name : str
            An animation (``"fade_in"``, ``"spin"``, ... or your own), keyframe or per-frame.
        *args, **options
            The preset's arguments.

        Returns
        -------
        Motion
            This object, to chain.

        Raises
        ------
        svgwriter.errors.UnknownNameError
            If no animation has that name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(10, 10, 5)
        >>> _ = dot.animate("fade_in", 0.5).spin(2)
        >>> [child.tag for child in dot.children]
        ['animate', 'animateTransform']
        """
        ANIMATIONS.get(name)
        return getattr(self, name)(*args, **options)  # type: ignore[no-any-return]

    def __getattribute__(self, name: str) -> Any:
        function = ANIMATIONS.user.get(name)
        if function is None:
            return object.__getattribute__(self, name)
        return self._preset(name, function)

    def __getattr__(self, name: str) -> Any:
        function = ANIMATIONS.find(name)
        if function is None:
            raise ANIMATIONS.missing(name)
        return self._preset(name, function)

    def __dir__(self) -> list[str]:
        return sorted({*super().__dir__(), *ANIMATIONS})

    def _preset(self, name: str, function: Callable[..., Any]) -> Callable[..., Motion]:
        """The method ``element.animate.<name>`` for a registered *function*, keyframe or per-frame."""
        if is_per_frame(function):
            return self._attach(name, function)

        @functools.wraps(function)
        def preset(*args: Any, **options: Any) -> Motion:
            return self.apply(function, *args, **options)

        return preset

    def _attach(self, name: str, function: Callable[..., Any]) -> Callable[..., Motion]:
        """``element.animate.<name>(**options)``: attach a per-frame animation to the scene owning the element."""

        @functools.wraps(function)
        def attach(**options: Any) -> Motion:
            scene = scene_of(self.element)
            if scene is None:
                raise ValueError(f"per-frame animation {name!r} runs only in a Scene: call it on an element of the "
                                 "document inside the Scene's build(), or use a SMIL animation that plays anywhere, "
                                 "such as el.animate.rotate(10, 0.5, repeat='indefinite')")
            scene.attach(self.element, function, **options)
            return self

        try:  # the options only: the scene supplies the element and the time
            signature = inspect.signature(function)
            attach.__signature__ = signature.replace(  # type: ignore[attr-defined]
                parameters=list(signature.parameters.values())[2:], return_annotation="Motion")
        except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
            pass
        return attach

    def apply(self, function: Callable[Concatenate[Motion, P], Motion | None], *args: P.args,
              **kwargs: P.kwargs) -> Motion:
        """Run an animation function on this element: ``function(self, *args, **kwargs)``.

        Typed with the function's own parameters, so editors complete and check its options. The
        function need not be registered; :data:`@svg.registry.animation <svgwriter.library.registry.animation>` also makes it
        ``element.animate.<name>``.

        Parameters
        ----------
        function : callable
            ``function(motion, *, option=default, ...)`` returning the motion or None.
        *args, **kwargs
            Passed on to *function*.

        Returns
        -------
        Motion
            This motion, to chain further presets.

        Examples
        --------
        >>> import svgwriter as svg
        >>> def lift(motion: svg.Motion, *, height: float = 8) -> svg.Motion:
        ...     return motion.move_by(0, -height)
        >>> dot = svg.circle(0, 0, 2)
        >>> dot.animate.apply(lift, height=3).fade_in().element is dot
        True
        """
        function(self, *args, **kwargs)
        return self

    def tween(self, attribute: str, start: Any, end: Any, dur: float | None = None, *, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Change any attribute from *start* to *end* (numbers, lengths, colors, lists)."""
        dur, ease = motion_defaults(self.element, dur, ease)
        return self._add(Animate(attribute_name=attribute, from_=start, to=end,
                                 **timing(dur, begin, repeat, freeze, ease)))

    def show(self, at: float = 0.0) -> Motion:
        """Hidden until *at* seconds, then shown at once."""
        self.element.set("visibility", "hidden")
        return self._add(Set(attribute_name="visibility", to="visible", begin=at, fill="freeze"))

    def hide(self, at: float = 0.0) -> Motion:
        """Shown until *at* seconds, then hidden at once."""
        return self._add(Set(attribute_name="visibility", to="hidden", begin=at, fill="freeze"))

    def fade_in(self, dur: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
                freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Opacity from 0 to the element's own opacity (1 when it has none, or has 0)."""
        dur, ease = motion_defaults(self.element, dur, ease)
        own = _opacity(self.element) or 1.0
        if begin > 0:
            self.element.set("opacity", 0)
        return self.tween("opacity", 0, own, dur, begin=begin, repeat=repeat, freeze=freeze,
                          ease=ease)

    def fade_out(self, dur: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
                 freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Opacity from the element's own opacity (1 when it has none) to 0."""
        dur, ease = motion_defaults(self.element, dur, ease)
        return self.tween("opacity", _opacity(self.element), 0, dur, begin=begin, repeat=repeat, freeze=freeze,
                          ease=ease)

    def draw(self, dur: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
             freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Draw the stroke on from its start, as if by a pen (dash offset from full length to 0)."""
        dur, ease = motion_defaults(self.element, dur, ease)
        from ...ops.measure import length

        total = length(self.element.local_outline())  # type: ignore[attr-defined]
        self.element.update(stroke_dasharray=f"{total:.4g} {total:.4g}", stroke_dashoffset=f"{total:.4g}")
        return self.tween("stroke-dashoffset", f"{total:.4g}", 0, dur, begin=begin, repeat=repeat, freeze=freeze,
                          ease=ease)

    def create(self, dur: float | None = None, *, begin: float = 0.0, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Draw the outline on, then fade the fill in; a group creates every child at once.

        A shape without a stroke is drawn with its fill color. Every contour
        starts drawing together, at the same pen speed. *ease* shapes the
        drawing and the fade each.
        """
        dur, ease = motion_defaults(self.element, dur, ease)
        for part in _parts(self.element):
            _create(part, _longest_contour(part), _ink(part), dur, begin, freeze, ease=ease)
        return self

    def uncreate(self, dur: float | None = None, *, begin: float = 0.0, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """The reverse of :meth:`create`: fade the fill out, then draw the outline off."""
        dur, ease = motion_defaults(self.element, dur, ease)
        for part in _parts(self.element):
            _create(part, _longest_contour(part), _ink(part), dur, begin, freeze, reverse=True, ease=ease)
        return self

    def write(self, dur: float | None = None, *, begin: float = 0.0, freeze: bool = True,
              ease: EaseLike | None = None) -> Motion:
        """Create a ``<text>`` character by character (a group child by child), each starting before the last ends.

        *ease* spaces the starts along the curve and shapes each character's drawing.
        """
        dur, ease = motion_defaults(self.element, dur, ease)
        from .text import TSpan

        element = self.element
        if element.tag == "text":
            text = element.text_content
            if not text:
                return self
            length, paint = _longest_contour(element), _ink(element)
            element.text_content = ""
            pieces: list[tuple[Element, float, tuple[bool, float]]] = []
            for char in text:
                span = TSpan(char)
                element.append(span)
                pieces.append((span, length, paint))
        else:
            pieces = [(part, _longest_contour(part), _ink(part)) for part in _parts(element)]
        run = dur / (1 + WRITE_LAG * (len(pieces) - 1)) if pieces else dur
        curve = Ease("linear" if ease is None else ease)
        for index, (piece, length, paint) in enumerate(pieces):
            start = begin + (dur - run) * curve.time_of(index * WRITE_LAG * run / (dur - run)) if dur > run else begin
            _create(piece, length, paint, run, start, freeze, ease=ease)
        return self

    def wipe(self, side: str = "left", dur: float | None = None, *, soft: float = 0.0, out: bool = False,
             begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
             ease: EaseLike | None = None) -> Motion:
        """Reveal the element from one side, or from its centre, behind a moving edge.

        Parameters
        ----------
        side : str, optional
            Where the reveal starts: ``"left"``, ``"right"``, ``"top"``, ``"bottom"``, or ``"center"``
            for a circle growing from the middle. Defaults to ``"left"``.
        dur : float, optional
            Seconds the reveal takes. Defaults to None, the theme's motion duration (1 s unless set).
        soft : float, optional
            Width of a feathered edge, as a share of the element's size: the element fades in across
            its pixels behind the edge instead of appearing under a hard one. ``0`` is a hard edge.
            Defaults to 0.0.
        out : bool, optional
            Run backwards, so the element disappears towards *side*. Defaults to False.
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

        Raises
        ------
        ValueError
            If *side* is not one of the names above, or *soft* is negative.
        TypeError
            If the element has no size.

        Notes
        -----
        A hard edge is a growing clip. A soft edge, and the centre, are a ``<mask>`` holding a shape
        painted with a gradient (white behind the edge, fading to transparent across it); the shape
        moves, or the circle grows, by animating its plain position or radius, which every SVG viewer
        plays. Equal gradients are written once.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 100, 40)
        >>> _ = card.animate.wipe("left", 1, soft=0.25)
        >>> card.get("mask") is not None, card.get("clip-path") is None
        (True, True)
        >>> _ = svg.circle(0, 0, 10).animate.wipe("center", 0.5, soft=0.5, out=True)
        """
        dur, ease = motion_defaults(self.element, dur, ease)
        from .shapes import Rect

        if side not in WIPE_SIDES:
            raise ValueError(f"wipe side {side!r}: use one of {', '.join(map(repr, WIPE_SIDES))}")
        if soft < 0:
            raise ValueError(f"soft is a share of the element's size, 0 or more; got {soft}")
        box = self.element.local_bbox  # type: ignore[attr-defined]
        if box is None:
            raise TypeError(f"<{self.element.tag}> has no size to wipe")
        clock = timing(dur, begin, repeat, freeze, ease)
        if soft > 0 or side == "center":
            window = _soft_window(box, side, soft, out, clock)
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
            return self
        horizontal = side in ("left", "right")
        window = Rect(box.x, box.y, 0 if horizontal else box.width, box.height if horizontal else 0)
        size_name, full = ("width", box.width) if horizontal else ("height", box.height)
        window.set(size_name, full if out else 0)
        window.append(Animate(attribute_name=size_name, from_=full if out else 0, to=0 if out else full, **clock))
        if side in ("right", "bottom"):
            position, start = ("x", box.x + box.width) if horizontal else ("y", box.y + box.height)
            end = box.x if horizontal else box.y
            window.set(position, end if out else start)
            window.append(Animate(attribute_name=position, from_=end if out else start, to=start if out else end,
                                  **clock))
        self.element.clip(window)  # type: ignore[attr-defined]
        return self

    def typewriter(self, dur: float | None = None, *, begin: float = 0.0,
                   ease: EaseLike | None = None) -> Motion:
        """Show a ``<text>`` one character at a time over *dur* seconds, as if typed.

        Each character appears at once (like ``show``) in turn; spaces take a turn too, like a key
        press, and *ease* spaces the turns over *dur*. The text stays as written: each character is
        wrapped in place in a hidden ``<tspan>``, so styled ranges and range effects made earlier
        keep working and type along. On a group, its texts type one after another. Only text types;
        to draw a path piece by piece, use ``stagger("draw", by="subpath")``.

        Parameters
        ----------
        dur : float, optional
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
        dur, ease = motion_defaults(self.element, dur, ease)
        from .text import Text

        curve = Ease("linear" if ease is None else ease)
        Text._type_out(_texts(self.element), lambda fraction: begin + dur * curve.time_of(fraction))
        return self

    def follow(self, path: Element | PathData | str, dur: float | None = None, *, begin: float = 0.0,
               repeat: float | str | None = None, rotate: bool = True, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Travel along *path* (an element or path data), turning with it when *rotate*."""
        dur, ease = motion_defaults(self.element, dur, ease)
        outline = getattr(path, "outline", None)
        data = outline() if outline is not None else path
        return self._add(AnimateMotion(path=str(data), rotate="auto" if rotate else None,
                                       **timing(dur, begin, repeat, freeze, ease)))

    def blink(self, dur: float | None = None, *, begin: float = 0.0,
              repeat: float | str | None = FOREVER, ease: EaseLike | None = None) -> Motion:
        """Switch fully off and on again, by default forever."""
        dur = motion_defaults(self.element, dur, None)[0]
        return self._add(Animate(attribute_name="opacity", values=BLINK_VALUES, calc_mode="discrete",
                                 **timing(dur, begin, repeat, False, ease)))

    def color_cycle(self, colors: list[Any], dur: float | None = None, *, attribute: str = "fill",
                    begin: float = 0.0, repeat: float | str | None = FOREVER,
                    ease: EaseLike | None = None) -> Motion:
        """Blend through *colors* (and back to the first), by default forever."""
        dur, ease = motion_defaults(self.element, dur, ease)
        from ..color.color import as_color

        values = ";".join(as_color(c).hex for c in [*colors, colors[0]])
        return self._add(Animate(attribute_name=attribute, values=values,
                                 **timing(dur, begin, repeat, False, ease)))

    def morph(self, target: Element, dur: float | None = None, *, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Turn this ``<path>``'s outline into *target*'s, matching their segments first.

        Both outlines are brought to the same commands and segment count, so
        the ``d`` attribute can be interpolated; the path's own ``d`` is
        rewritten to the matched start shape, which looks the same.

        Parameters
        ----------
        target : Element
            Any shape with an outline (``<rect>``, ``<circle>``, ``<path>``...).
        dur : float, optional
            Seconds the morph takes. Defaults to None, the theme's motion duration (1 s unless set).
        begin : float, optional
            Seconds before it starts. Defaults to 0.0.
        repeat : float or str, optional
            ``repeatCount``: a number or ``"indefinite"``. Defaults to None (once).
        freeze : bool, optional
            Keep the target shape after the end. Defaults to True.
        ease : str or callable, optional
            Easing name or curve. Defaults to None, the theme's motion easing (linear unless set).

        Returns
        -------
        Motion
            This object, for chaining.

        Raises
        ------
        TypeError
            If the element is not a ``<path>``; convert it with ``to_path()`` first.

        See Also
        --------
        svgwriter.interpolate : The segment matching and blending used here.

        Examples
        --------
        >>> import svgwriter as svg
        >>> shape = svg.rect(0, 0, 20, 20).to_path()
        >>> _ = shape.animate.morph(svg.circle(10, 10, 10), 2)
        >>> anim = shape.find(svg.Animate)
        >>> anim.get("attributeName"), anim.get("dur")
        ('d', '2s')
        >>> svg.circle(0, 0, 1).animate.morph(shape)
        Traceback (most recent call last):
        ...
        TypeError: morph animates a <path>'s d; convert first with element.to_path()
        """
        dur, ease = motion_defaults(self.element, dur, ease)
        from ...ops.interpolate import interpolate

        if self.element.tag != "path":
            raise TypeError("morph animates a <path>'s d; convert first with element.to_path()")
        start = interpolate(self.element.local_outline(), target.outline(), 0.0)  # type: ignore[attr-defined]
        end = interpolate(self.element.local_outline(), target.outline(), 1.0)  # type: ignore[attr-defined]
        self.element.set("d", start)
        return self._add(Animate(attribute_name="d", from_=str(start), to=str(end),
                                 **timing(dur, begin, repeat, freeze, ease)))

    def stagger(self, preset: str, step: float | None = None, *, by: str = "child", **options: Any) -> Motion:
        """Run *preset* on each part of the element in turn, each starting *step* seconds after the last.

        The parts are the child elements, or with *by* the letters, words or lines of the text, or the
        subpaths of a path. Each part moves onto a small element of its own placed right after the
        original, which stays hidden: text parts stay live text, in their styles and places, and a
        subpath keeps the path's style (on its own, so a hole drawn as a subpath fills in). Spaces are
        not parts and take no turn.

        Parameters
        ----------
        preset : str
            An animation preset by name: ``"fade_in"``, ``"rise"``, ``"show"`` or one you registered.
        step : float, optional
            Seconds between the starts of two parts. Defaults to None, the theme's motion ``stagger``
            (0.2 s unless set).
        by : str, optional
            ``"child"`` (each child element), ``"letter"``, ``"word"`` or ``"line"`` (the lines of a
            text block: spans placed with their own ``x`` or ``y``), or ``"subpath"`` (each piece of a
            ``<path>`` that starts with a move, such as the strokes of a handwritten word). On a group,
            every text or path in it takes part, one after another. Defaults to ``"child"``.
        **options
            The preset's options. ``begin`` (``at`` for ``show`` and ``hide``) is when the first part
            starts.

        Returns
        -------
        Motion
            This object, for chaining.

        Raises
        ------
        ValueError
            If *by* is not one of the parts above.
        TypeError
            If *by* asks for letters, words or lines of an element that holds no text, or subpaths of
            one that holds no path; the message names what that element staggers by.

        See Also
        --------
        typewriter : Letters appearing one at a time, in place.

        Examples
        --------
        >>> import svgwriter as svg
        >>> title = svg.group()
        >>> _ = title.text("Hi all", x=0, y=30).animate.stagger("fade_in", 0.1, by="letter", dur=0.3)
        >>> [str(layer.children[-1].get("begin")) for layer in title.children[1:]]
        ['0s', '0.1s', '0.2s', '0.3s', '0.4s']
        >>> words = svg.group()
        >>> _ = words.text("one two", x=0, y=10).animate.stagger("show", 0.5, by="word")
        >>> [str(layer.children[-1].get("begin")) for layer in words.children[1:]]
        ['0s', '0.5s']
        >>> strokes = svg.group()
        >>> word = strokes.path("M0 0 L10 0 M0 5 L10 5", stroke="black")
        >>> _ = word.animate.stagger("draw", 0.5, by="subpath", dur=0.4)
        >>> [str(piece.get("d")) for piece in strokes.children[1:]], word.get("visibility")
        (['M0 0 L10 0', 'M0 5 L10 5'], 'hidden')
        """
        if by not in STAGGER_UNITS:
            raise ValueError(f"stagger by {by!r}: use one of {', '.join(map(repr, STAGGER_UNITS))}")
        if step is None:
            from ..theme.theme import motion_of

            gap: float = motion_of(self.element)["stagger"]
        else:
            gap = step
        begin = float(options.pop("at" if "at" in options else "begin", 0.0))
        if by == "child":
            for index, child in enumerate(list(self.element)):
                _start(getattr(Motion(child), preset), begin + index * gap, options)
            return self
        from .text import CharacterRange

        if by == "subpath":
            paths = _paths(self.element)
            if not paths:
                raise TypeError(f"stagger by 'subpath' needs a <path>; {_accepted(self.element)}")
            layers = [layer for path in paths for layer in _subpath_layers(path)]
            for index, layer in enumerate(layers):
                _start(getattr(Motion(layer), preset), begin + index * gap, options)
            return self
        texts = _texts(self.element)
        if not texts:
            raise TypeError(f"stagger by {by!r} needs text; {_accepted(self.element)}")
        index = 0
        for text in texts:
            units = text._parts(by)
            layers = text._part_layers(units)
            if layers is None:  # text on a path: each part on a full copy of the text
                layers = [CharacterRange(text, start, stop).isolate() for start, stop in reversed(units)][::-1]
            for layer in layers:
                _start(getattr(Motion(layer), preset), begin + index * gap, options)
                index += 1
        return self


for _name, _member in vars(Motion).items():
    if not _name.startswith("_") and _name not in MOTION_HELPERS and callable(_member):
        ANIMATIONS.add_builtin(_name, cast("Callable[..., Motion | None]", _member))
for _name, _member in vars(TransformPresets).items():
    if not _name.startswith("_") and callable(_member):
        ANIMATIONS.add_builtin(_name, cast("Callable[..., Motion | None]", _member))
