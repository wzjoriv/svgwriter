"""
Python motion in a scene: attaching per-frame animations, running them each frame, and baking everything into SMIL.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Concatenate, TypeVar, overload

from ..._internal._numbers import clamp01
from ..._internal._presets import takes_progress
from ..._internal._typing import P
from ._animation import animation_duration
from ._bake import bake_document, bake_times
from ._constants import BAKE_TOLERANCE, LOOP_SLACK

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element
    from ...types import EaseLike

__all__ = ["SceneMotion"]

E = TypeVar("E", bound="Element")


class SceneMotion:
    """Per-frame animations and baking, mixed into :class:`~svgwriter.video.Scene`."""

    fps: float
    duration: float | None
    loop: bool
    _per_frame: list[tuple[Element, Callable[..., None], tuple[Any, ...], dict[str, Any]]]

    if TYPE_CHECKING:
        @property
        def document(self) -> Document: ...

        def step(self, seconds: float) -> None: ...

    @overload
    def attach(self, element: E, animation: Callable[Concatenate[E, float, P], None], *args: P.args,
               **kwargs: P.kwargs) -> E: ...
    @overload
    def attach(self, element: E, animation: Callable[Concatenate[E, float, ...], None], *args: Any, begin: float,
               duration: float | None = None, ease: EaseLike | None = None, **kwargs: Any) -> E: ...
    @overload
    def attach(self, element: E, animation: Callable[Concatenate[E, float, ...], None], *args: Any,
               begin: float = 0.0, duration: float | None, ease: EaseLike | None = None, **kwargs: Any) -> E: ...
    @overload
    def attach(self, element: E, animation: Callable[Concatenate[E, float, ...], None], *args: Any,
               begin: float = 0.0, duration: float | None = None, ease: EaseLike | None, **kwargs: Any) -> E: ...
    def attach(self, element: E, animation: Callable[..., None], *args: Any, **kwargs: Any) -> E:
        """Run the per-frame *animation* on *element* before every frame: ``animation(element, seconds, *args, **kwargs)``.

        Typed with the animation's own options, so editors complete and check them. Per-frame animations run
        in the order they were attached, all before :meth:`step`. The first one attached to an element
        records its :attr:`~svgwriter.Element.home`. ``element.animate.<name>(...)`` does the same for one
        registered with ``@svg.registry.animation(per_frame=True)``.

        An animation whose second parameter is named ``progress`` gets a number from 0 to 1 instead of
        seconds: 0 before *begin*, 1 from *begin* + *duration* on. It then takes three more keywords,
        ``begin`` (seconds, default 0), ``duration`` (seconds, default the scene's) and ``ease`` (a curve,
        see :class:`~svgwriter.Ease`), which the scene consumes rather than passing on.

        Parameters
        ----------
        element : Element
            What the per-frame animation moves; usually already in :attr:`document`.
        animation : callable
            ``animation(element, seconds, *, option=default, ...)`` or, with ``progress`` as the second parameter,
            ``animation(element, progress, ...)``; it need not be registered.
        *args, **kwargs
            Passed on to *animation* after the element and the time.

        Returns
        -------
        Element
            *element*, so it can be kept in one line: ``self.bell = self.attach(doc.rect(...), wiggle)``.

        See Also
        --------
        bake : The per-frame animations as SMIL.

        Examples
        --------
        >>> import svgwriter as svg
        >>> def slide(element: svg.types.Drawable, seconds: float, *, speed: float = 10) -> None:
        ...     element.matrix = element.home.matrix
        ...     element.translate(speed * seconds)
        >>> class Train(svg.video.Scene):
        ...     width, height, duration = 60, 20, 2.0
        ...     def build(self, doc):
        ...         self.car = self.attach(doc.rect(0, 5, 10, 10), slide, speed=20)
        >>> scene = Train()
        >>> scene.snapshot(1.0).export("png")[:4]
        b'\\x89PNG'
        >>> scene.car.matrix.e
        20.0

        With ``progress``, the animation is written once for any duration:

        >>> def grow(element: svg.types.Drawable, progress: float, *, width: float = 40) -> None:
        ...     element.width = 10 + width * progress
        >>> class Bar(svg.video.Scene):
        ...     width, height, duration = 60, 20, 2.0
        ...     def build(self, doc):
        ...         self.bar = self.attach(doc.rect(0, 5, 10, 10), grow, begin=1, duration=0.5)
        >>> scene = Bar()
        >>> [scene.snapshot(t).root[-1].get("width") for t in (0.5, 1.25, 2)]
        [10.0, 30.0, 50.0]
        """
        if "_home" not in element.__dict__:
            element.__dict__["_home"] = element.clone()
        if takes_progress(animation):
            begin, duration, ease = (kwargs.pop(key, default) for key, default in
                                     (("begin", 0.0), ("duration", None), ("ease", None)))
            animation = self._progressive(animation, float(begin), duration, ease)  # type: ignore[arg-type]
        self._per_frame.append((element, animation, args, kwargs))
        return element

    def _progressive(self, animation: Callable[..., None], begin: float, duration: float | None,
                     ease: object) -> Callable[..., None]:
        """*animation* called with seconds, turned into 0..1 over *duration* from *begin*, eased by *ease*."""
        from ...model.elements.animation import Ease

        curve = Ease(ease) if ease is not None else None  # type: ignore[arg-type]

        def run(element: Element, seconds: float, *args: Any, **kwargs: Any) -> None:
            length = duration if duration is not None else self._total()
            progress = 1.0 if length <= 0 else clamp01((seconds - begin) / length)
            animation(element, curve(progress) if curve is not None else progress, *args, **kwargs)

        return run

    def _total(self) -> float:
        """The scene's duration, else the end of its SMIL; raises when it has neither."""
        length = self.duration or animation_duration(self.document)
        if length is None:
            raise ValueError("progress needs a duration: set the scene's duration or pass duration=...")
        return length

    _advancing: bool = False
    """True while rendering moves the scene, so its own step calls do not hold a moment."""

    def _advance(self, document: Document, seconds: float) -> None:
        self._advancing = True
        try:
            for element, animation, args, kwargs in self._per_frame:
                animation(element, seconds, *args, **kwargs)
            self.step(seconds)
        finally:
            self._advancing = False

    def _moves(self) -> bool:
        """Whether Python changes the drawing over time (per-frame animations or an overridden step)."""
        from ._scene import Scene

        return bool(self._per_frame) or type(self).step is not Scene.step

    def bake(self, fps: float | None = None, *, duration: float | None = None,
             tolerance: float = BAKE_TOLERANCE, loop: bool | None = None) -> Document:
        """A copy of the document whose SMIL plays what the per-frame animations and :meth:`step` do.

        The scene is sampled ``fps`` times a second. Each element's changes become ``<animate>``,
        ``<animateTransform>`` and ``<set>`` children with as few keyframes as keep every sample within
        *tolerance*: numbers and colors interpolate (a path's ``d`` while its commands keep their shape),
        transforms split into translate, rotate, skew and scale, and other values switch with ``<set>``.
        Changing text becomes one copy per text shown in turn, and elements added or removed are shown or
        hidden with ``visibility``. The document's own SMIL is kept and plays on top, as in the video.
        Anything SMIL cannot express is left out and listed in one warning.

        Parameters
        ----------
        fps : float, optional
            Samples per second. Defaults to the scene's ``fps``.
        duration : float, optional
            Seconds to sample. Defaults to the scene's ``duration``, else the end of its SMIL.
        tolerance : float, optional
            Largest difference allowed between the baked animation and a sample, in user units, degrees,
            scale factors or color channels (``0..1``). Defaults to 0.01.
        loop : bool, optional
            Repeat forever: animations that span the whole duration from the start get
            ``repeatCount="indefinite"``, so a seamless scene plays on in browsers and notebooks. Defaults to
            None, which uses the scene's :attr:`~svgwriter.video.Scene.loop` (False unless the class sets it).

        Returns
        -------
        Document
            The baked copy; the scene's own document keeps its Python state.

        Raises
        ------
        ValueError
            If no duration is set and the drawing has no SMIL animation.

        See Also
        --------
        save : Uses this for ``.svg``, ``.svgz``, ``.html`` and ``.pptx``.

        Notes
        -----
        Baking runs the per-frame animations and :meth:`step` for every sample, so it leaves the scene at its last
        moment. What is not expressed: an element moved to another parent, changes of an id, CSS
        declarations that are not SVG properties, an attribute removed with no initial value to return to,
        and transforms squashed flat with a skew.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Slide(svg.video.Scene):
        ...     width, height, fps, duration = 100, 20, 10, 1.0
        ...     def build(self, doc):
        ...         self.box = doc.rect(0, 5, 10, 10, fill="red")
        ...     def step(self, seconds):
        ...         self.box.x = 90 * seconds
        >>> baked = Slide().bake()
        >>> animation = baked[0].children[0]
        >>> animation.tag, animation.get("values"), animation.get("keyTimes")
        ('animate', '0;90', '0;1')
        >>> baked.snapshot(0.5)[0].get("x")
        '45'
        """
        from ...document import Document

        length = duration or self.duration or animation_duration(self.document)
        if length is None:
            raise ValueError("pass duration=...; the scene has none and its drawing has no SMIL animation")
        if not self._moves():
            root = self.document.root.clone()
            return Document(root=root, theme=self.document.theme)  # type: ignore[arg-type]
        baked, issues = bake_document(self.document, self._advance, bake_times(fps or self.fps, length), tolerance)
        if issues:
            warnings.warn(f"SMIL cannot express these changes, left out of the baked animation: "
                          f"{'; '.join(dict.fromkeys(issues))}", stacklevel=2)
        if loop if loop is not None else self.loop:
            _repeat_forever(baked, length)
        return baked


def _repeat_forever(document: Document, length: float) -> None:
    """Make the animations that span *length* seconds from the start repeat indefinitely."""
    from ..._internal._animation._timing import clock
    from ...model.elements.animation import AnimationElement

    for animation in document.root.iter():
        if not isinstance(animation, AnimationElement) or animation.tag == "set":
            continue
        begin = clock(str(animation.get("begin", "0s"))) or 0.0
        dur = clock(str(animation.get("dur", "0s"))) or 0.0
        if begin == 0 and abs(dur - length) <= LOOP_SLACK:
            animation.set("repeatCount", "indefinite")
