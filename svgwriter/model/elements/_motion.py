"""
Animation presets: the element.animate entry point, tweens, show/hide and fades; the reveal, change, transform and
accent (entrance, exit and emphasis) presets mix in.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Concatenate, Generic, cast

from ..._internal._animation._scenes import scene_of
from ..._internal._constants import MOTION_HELPERS
from ..._internal._numbers import unit_fraction
from ..._internal._pictured import Pictured
from ..._internal._presets import ANIMATIONS, is_per_frame, takes_progress
from ..._internal._typing import P
from ..theme.theme import motion_defaults
from ._motion_accents import AccentPresets
from ._motion_change import ChangePresets
from ._motion_events import Triggered
from ._motion_params import parameter_preset, parameters_of, tween_parameter
from ._motion_reveal import RevealPresets
from ._motion_transform import TransformPresets, timing
from .animation import Animate, Set

if TYPE_CHECKING:
    from ...motion.video import per_frame as _per_frame_presets
    from ...types import EaseLike, EventLike
    from .core import Element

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
def _opacity(element: Element) -> float:
    """The element's own ``opacity`` as a number from 0 to 1; 1 when it has none."""
    value = element.get("opacity")
    if value is None:
        return 1.0
    try:
        return unit_fraction(value)
    except ValueError:
        return 1.0




class Motion(RevealPresets, ChangePresets, AccentPresets):
    """Animation presets for one element; every method adds SMIL children and returns ``self`` to chain.

    Reach it as ``element.animate``. The SMIL plays in browsers, and
    :meth:`svgwriter.Document.snapshot`, video export and animated GIF/APNG/WebP
    play it too. Each preset takes ``duration`` (seconds), ``begin`` (seconds),
    ``repeat`` (a count, or ``"indefinite"``), ``freeze`` (keep the end
    state; default True) and ``ease``, a timing curve over the whole preset
    (a name such as ``"ease-in-out"``, a bézier 4-tuple, ``("steps", n)`` or
    a function; see :class:`~svgwriter.Ease`). ``show`` and ``hide`` act at
    one instant, so they take only the moment. Presets added with
    :data:`@svg.registry.animation <svgwriter.library.registry.animation>` are methods too, and so are per-frame
    animations (``@svg.registry.animation(per_frame=True)``), which attach to the scene owning the element.

    On a component, each parameter is a method too (``gauge.animate.value(70, 1)``; a preset of the same name
    wins, and ``tween`` reaches the parameter then): the component is redrawn over time. In a scene that owns
    it, the scene redraws it every frame; anywhere else it is redrawn at 30 samples a second and the changes are
    written as SMIL on the parts that change, so the animation plays in every format that plays SMIL.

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
    >>> _ = dot.animate.place(80, 10, ease="ease-in-out")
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

    def __svgwriter__(self) -> Any:
        """The element, animated, over a timeline of its animations (``doc.add(element.animate)``, notebook display)."""
        from ..._internal._handle_previews import motion_picture

        return motion_picture([self.element], f"{self.element.tag}.animate")

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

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
        >>> _ = ball.animate.on("click", button).place(70, 10, begin=0.2)
        >>> str(ball.children[-1].get("begin"))
        'go.click+0.2s'
        """
        return Triggered(self, event, source)

    def _add(self, animation: Element) -> Motion:
        self.element.add(animation)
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
        if function is not None:
            return self._preset(name, function)
        if name in parameters_of(self.element):
            return parameter_preset(self, name)
        raise ANIMATIONS._missing(name, attribute=True)

    def __dir__(self) -> list[str]:
        return sorted({*super().__dir__(), *ANIMATIONS, *parameters_of(self.element)})

    def _preset(self, name: str, function: Callable[..., Any]) -> Callable[..., Motion]:
        """The method ``element.animate.<name>`` for a registered *function*, keyframe or per-frame."""
        if is_per_frame(function):
            return self._attach(name, function)

        @functools.wraps(function)
        def preset(*args: Any, **options: Any) -> Motion:
            return self.pipe(function, *args, **options)

        return preset

    def _attach(self, name: str, function: Callable[..., Any]) -> Callable[..., Motion]:
        """``element.animate.<name>(**options)``: attach a per-frame animation to the scene owning the element."""

        @functools.wraps(function)
        def attach(**options: Any) -> Motion:
            scene = scene_of(self.element)
            if scene is None:
                raise ValueError(f"per-frame animation {name!r} runs only in a Scene: call it on an element of the "
                                 "document inside the Scene's build(), or use a SMIL animation that plays anywhere, "
                                 "such as el.animate.rotate(10, duration=0.5, repeat='indefinite')")
            scene.attach(self.element, function, **options)
            return self

        try:  # the options only: the scene supplies the element and the time
            signature = inspect.signature(function)
            options = list(signature.parameters.values())[2:]
            if takes_progress(function):
                keyword = inspect.Parameter.KEYWORD_ONLY
                options = [*(o for o in options if o.kind is not inspect.Parameter.VAR_KEYWORD),
                           inspect.Parameter("begin", keyword, default=0.0, annotation="float"),
                           inspect.Parameter("duration", keyword, default=None, annotation="float | None"),
                           inspect.Parameter("ease", keyword, default=None, annotation="EaseLike | None"),
                           *(o for o in options if o.kind is inspect.Parameter.VAR_KEYWORD)]
            attach.__signature__ = signature.replace(  # type: ignore[attr-defined]
                parameters=options, return_annotation="Motion")
        except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
            pass
        return attach

    def pipe(self, function: Callable[Concatenate[Motion, P], Motion | None], *args: P.args,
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
        >>> def lift(motion: svg.types.Motion, *, height: float = 8) -> svg.types.Motion:
        ...     return motion.translate(0, -height)
        >>> dot = svg.circle(0, 0, 2)
        >>> dot.animate.pipe(lift, height=3).fade_in().element is dot
        True
        """
        function(self, *args, **kwargs)
        return self

    def tween(self, attribute: str, start: Any, end: Any, *, duration: float | None = None, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Change any attribute from *start* to *end* (numbers, lengths, colors, lists).

        On a component, a parameter of that name is tweened instead, redrawing the component over time (see
        the parameter methods above); it does not repeat.

        Raises
        ------
        ValueError
            If *attribute* is a component parameter and *repeat* is given.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(10, 10, 5)
        >>> _ = dot.animate.tween("r", 5, 9, duration=1)
        >>> dot.children[-1].get("to")
        9
        """
        if attribute in parameters_of(self.element):
            tween_parameter(self.element, attribute, end, duration, begin=begin, start=start, freeze=freeze, ease=ease,
                            repeat=repeat)
            return self
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._add(Animate(attribute_name=attribute, from_=start, to=end,
                                 **timing(duration, begin, repeat, freeze, ease)))

    def appear(self, at: float = 0.0) -> Motion:
        """Hidden until *at* seconds, then shown at once."""
        self.element.set("visibility", "hidden")
        return self._add(Set(attribute_name="visibility", to="visible", begin=at, fill="freeze"))

    def disappear(self, at: float = 0.0) -> Motion:
        """Shown until *at* seconds, then hidden at once."""
        return self._add(Set(attribute_name="visibility", to="hidden", begin=at, fill="freeze"))

    def fade_in(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
                freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Opacity from 0 to the element's own opacity (1 when it has none, or has 0)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        own = _opacity(self.element) or 1.0
        if begin > 0:
            self.element.set("opacity", 0)
        return self.tween("opacity", 0, own, duration=duration, begin=begin, repeat=repeat, freeze=freeze,
                          ease=ease)

    def fade_out(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
                 freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Opacity from the element's own opacity (1 when it has none) to 0."""
        duration, ease = motion_defaults(self.element, duration, ease)
        return self.tween("opacity", _opacity(self.element), 0, duration=duration, begin=begin, repeat=repeat, freeze=freeze,
                          ease=ease)




for _presets in (Motion, RevealPresets, ChangePresets, TransformPresets, AccentPresets):
    for _name, _member in vars(_presets).items():
        if not _name.startswith("_") and _name not in MOTION_HELPERS and callable(_member):
            ANIMATIONS._add_builtin(_name, cast("Callable[..., Motion | None]", _member))
