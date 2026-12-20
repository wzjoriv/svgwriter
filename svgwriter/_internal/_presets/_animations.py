"""Animation presets: keyframe and per-frame functions behind ``element.animate``."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._constants import (
    MOTION_HELPERS,
)
from .._registry import Registry

if TYPE_CHECKING:
    from ...model.elements import Motion


F = TypeVar("F", bound=Callable[..., Any])


_POSITIONAL = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
def is_per_frame(function: object) -> bool:
    """Whether *function* is a per-frame animation: its ``per_frame`` attribute is True.

    ``@svg.registry.animation(per_frame=True)`` sets the attribute; a function shipped through the
    ``svgwriter.animation`` entry-point group sets it itself (``function.per_frame = True``).

    Examples
    --------
    >>> from svgwriter._internal._presets import is_per_frame
    >>> def drift(element, seconds): ...
    >>> drift.per_frame = True
    >>> is_per_frame(drift), is_per_frame(print)
    (True, False)
    """
    return getattr(function, "per_frame", False) is True


def takes_progress(function: object) -> bool:
    """Whether a per-frame *function* names its second positional parameter ``progress``, so it gets 0..1 instead of seconds.

    The answer is read from the signature once and kept on the function (``function.progress``), where registration
    stores it.

    Examples
    --------
    >>> from svgwriter._internal._presets import takes_progress
    >>> def fade(element, progress): ...
    >>> def drift(element, seconds): ...
    >>> takes_progress(fade), takes_progress(drift)
    (True, False)
    """
    known = getattr(function, "progress", None)
    if isinstance(known, bool):
        return known
    try:
        parameters = list(inspect.signature(function).parameters.values())  # type: ignore[arg-type]
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        return False
    found = len(parameters) > 1 and parameters[1].name == "progress" and parameters[1].kind in _POSITIONAL
    try:
        function.progress = found  # type: ignore[attr-defined]
    except AttributeError:  # pragma: no cover - objects that take no attributes
        pass
    return found


def _check_motion(name: str, function: Callable[..., object]) -> None:
    """Raise unless *name* is usable on ``element.animate`` and *function* has the shape its kind needs."""
    if not name.isidentifier() or name.startswith("_") or name in MOTION_HELPERS:
        raise ValueError(f"animation names are Python identifiers, without a leading underscore and other than "
                         f"{', '.join(sorted(MOTION_HELPERS))}; not {name!r}")
    if is_per_frame(function):
        leading, lead = 2, "the element and the time (seconds, or ``progress`` for 0..1) as its first two positional parameters"
        shape = f"def {name}(element: svg.types.Drawable, seconds: float, *, option: float = 1.0) -> None"
    else:
        leading, lead = 1, "the Motion as its first positional parameter"
        shape = f"def {name}(motion: svg.types.Motion, *, option: float = 1.0) -> svg.types.Motion"
    parameters = list(inspect.signature(function).parameters.values())
    if len(parameters) < leading or any(parameter.kind not in _POSITIONAL for parameter in parameters[:leading]):
        raise TypeError(f"animation {name!r} takes {lead}: {shape}")
    for parameter in parameters[leading:]:
        keyword = parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is not inspect.Parameter.empty
        if not keyword and parameter.kind is not inspect.Parameter.VAR_KEYWORD:
            raise TypeError(f"animation {name!r}: option {parameter.name!r} must be keyword-only with a default: "
                            f"{shape}")


class AnimationPresets(Registry[Callable[..., "Motion | None"]]):
    """Animations: a typed function becomes ``element.animate.<name>(...)``.

    Two kinds share the registry, the names and ``element.animate``:

    - A keyframe animation, ``function(motion, *, option=default, ...) -> Motion``: the first positional
      parameter is the element's :class:`~svgwriter.types.Motion`, every option is keyword-only with a default, and
      it returns the motion for chaining (None is accepted). It writes SMIL, so it plays in browsers. The
      function stays an ordinary typed function, so :meth:`Motion.pipe <svgwriter.types.Motion.pipe>` calls it
      with full completion, and :meth:`Motion.stagger <svgwriter.types.Motion.stagger>` takes its name.
    - A per-frame animation (``per_frame=True``), ``function(element, seconds, *, option=default, ...)``:
      Python that a :class:`~svgwriter.video.Scene` runs before every frame. Name the second parameter ``progress``
      instead and the scene passes 0..1 over the call's ``duration=`` (default: the scene's), eased by ``ease=``
      and starting at ``begin=``. ``element.animate.<name>(...)``
      attaches it to the scene owning the element (:meth:`Scene.attach <svgwriter.video.Scene.attach>` does it
      typed); saving the scene as SVG or PowerPoint bakes the motion into keyframes.

    Use bare, or with ``name=``, ``replace=`` and ``per_frame=``; a replaced built-in stays reachable as a
    class attribute (``svg.types.Motion.spin(motion, ...)``), so a replacement can wrap it. A package declares a
    per-frame entry of the ``svgwriter.animation`` group through the function's ``per_frame`` attribute,
    which the decorator sets.

    Examples
    --------
    >>> import math
    >>> import svgwriter as svg
    >>> @svg.registry.animation
    ... def rise(motion: svg.types.Motion, *, height: float = 8, duration: float = 1, begin: float = 0) -> svg.types.Motion:
    ...     return motion.translate(0, -height, duration=duration / 2, begin=begin).translate(0, height, duration=duration / 2, begin=begin + duration / 2)
    >>> dot = svg.circle(10, 10, 4)
    >>> _ = dot.animate.pipe(rise, height=4).fade_out(begin=1)
    >>> _ = dot.animate.rise(begin=2)
    >>> [child.tag for child in dot.children]
    ['animateTransform', 'animateTransform', 'animate', 'animateTransform', 'animateTransform']
    >>> svg.registry.animation(rise)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: animation 'rise' is already registered by ...rise; pass replace=True to replace it
    >>> _ = svg.registry.animation.unregister("rise")

    A per-frame animation:

    >>> @svg.registry.animation(per_frame=True)
    ... def sway(element: svg.types.Drawable, seconds: float, *, angle: float = 10, period: float = 2) -> None:
    ...     element.matrix = element.home.matrix
    ...     element.rotate(angle * math.sin(2 * math.pi * seconds / period))
    >>> class Flag(svg.video.Scene):
    ...     width, height, duration = 40, 40, 2.0
    ...     def build(self, doc):
    ...         doc.rect(15, 5, 10, 30).animate.sway(angle=20)
    >>> Flag().snapshot(0.5).export("png")[:4]
    b'\\x89PNG'
    >>> _ = svg.registry.animation.unregister("sway")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> F: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> F | Callable[[F], F]:
        """Register an animation, or return a decorator that does.

        Parameters
        ----------
        item : callable, optional
            The function. Given when used as a bare decorator or a call.
        name : str, optional
            The name on ``element.animate``. Defaults to None, which takes the function's ``__name__``.
        replace : bool, optional
            Replace an animation already registered under the name, a built-in one included. Defaults to False.
        per_frame : bool, optional
            Register a per-frame animation, ``function(element, seconds, *, ...)``, run by a scene before
            every frame; sets ``function.per_frame = True``. Defaults to False, a keyframe animation
            ``function(motion, *, ...) -> Motion``.

        Returns
        -------
        callable
            The registered function, or a decorator that registers and returns it.

        Raises
        ------
        ValueError
            If the name is taken and `replace` is False, or is not a usable method name.
        TypeError
            If the function's parameters do not fit its kind.
        """

        def decorate(function: F) -> F:
            if per_frame:
                function.per_frame = True  # type: ignore[attr-defined]
                takes_progress(function)
            return super(AnimationPresets, self).register(function, name=name, replace=replace)  # type: ignore[arg-type,return-value]

        return decorate if item is None else decorate(item)

    __call__ = register

    def _prepare(self, name: str, item: Callable[..., Motion | None]) -> Callable[..., Motion | None]:
        _check_motion(name, item)
        return item
