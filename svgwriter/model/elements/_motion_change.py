"""
Presets that change an element over time: following a path, blinking, color cycles, morphs and staggers.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, cast

from ..._internal._constants import BLINK_VALUES, FOREVER, STAGGER_UNITS
from ..theme.theme import motion_defaults
from ._motion_parts import accepted, paths, subpath_layers, texts
from ._motion_transform import timing
from .animation import Animate, AnimateMotion

if TYPE_CHECKING:
    from ...types import EaseLike
    from ..pathdata.data import PathData
    from ._motion import Motion
    from .core import Element

__all__ = ["ChangePresets"]


def _start(preset: Callable[..., Any], at: float, options: dict[str, Any]) -> None:
    """Run *preset* from *at* seconds: through its ``begin``, or ``at`` for ``appear`` and ``disappear``."""
    try:
        names = inspect.signature(preset).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        names = {}  # type: ignore[assignment]
    preset(**{"at" if "at" in names and "begin" not in names else "begin": at}, **options)



class ChangePresets:
    """Presets that change the element over time; mixed into :class:`~svgwriter.model.elements.Motion`."""

    __slots__ = ()

    element: Element

    def _add(self, animation: Element) -> Motion:
        raise NotImplementedError

    def follow(self, path: Element | PathData | str, duration: float | None = None, *, begin: float = 0.0,
               repeat: float | str | None = None, rotate: bool = True, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Travel along *path* (an element or path data), turning with it when *rotate*."""
        duration, ease = motion_defaults(self.element, duration, ease)
        outline = getattr(path, "outline", None)
        data = outline() if outline is not None else path
        return self._add(AnimateMotion(path=str(data), rotate="auto" if rotate else None,
                                       **timing(duration, begin, repeat, freeze, ease)))

    def blink(self, duration: float | None = None, *, begin: float = 0.0,
              repeat: float | str | None = FOREVER, ease: EaseLike | None = None) -> Motion:
        """Switch fully off and on again, by default forever."""
        duration = motion_defaults(self.element, duration, None)[0]
        return self._add(Animate(attribute_name="opacity", values=BLINK_VALUES, calc_mode="discrete",
                                 **timing(duration, begin, repeat, False, ease)))

    def color_cycle(self, colors: list[Any], duration: float | None = None, *, attribute: str = "fill",
                    begin: float = 0.0, repeat: float | str | None = FOREVER,
                    ease: EaseLike | None = None) -> Motion:
        """Blend through *colors* (and back to the first), by default forever."""
        duration, ease = motion_defaults(self.element, duration, ease)
        from ..color.color import as_color

        values = ";".join(as_color(c).hex for c in [*colors, colors[0]])
        return self._add(Animate(attribute_name=attribute, values=values,
                                 **timing(duration, begin, repeat, False, ease)))

    def morph(self, target: Element, duration: float | None = None, *, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Turn this ``<path>``'s outline into *target*'s, matching their segments first.

        Both outlines are brought to the same commands and segment count, so
        the ``d`` attribute can be interpolated; the path's own ``d`` is
        rewritten to the matched start shape, which looks the same.

        Parameters
        ----------
        target : Element
            Any shape with an outline (``<rect>``, ``<circle>``, ``<path>``...).
        duration : float, optional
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
        svgwriter.ops.interpolate : The segment matching and blending used here.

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
        duration, ease = motion_defaults(self.element, duration, ease)
        from ...ops.interpolate import interpolate

        if self.element.tag != "path":
            raise TypeError("morph animates a <path>'s d; convert first with element.to_path()")
        start = interpolate(self.element.local_outline(), target.outline(), 0.0)  # type: ignore[attr-defined]
        end = interpolate(self.element.local_outline(), target.outline(), 1.0)  # type: ignore[attr-defined]
        self.element.set("d", start)
        return self._add(Animate(attribute_name="d", from_=str(start), to=str(end),
                                 **timing(duration, begin, repeat, freeze, ease)))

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
            An animation preset by name: ``"fade_in"``, ``"rise"``, ``"appear"`` or one you registered.
        step : float, optional
            Seconds between the starts of two parts. Defaults to None, the theme's motion ``stagger``
            (0.2 s unless set).
        by : str, optional
            ``"child"`` (each child element), ``"letter"``, ``"word"`` or ``"line"`` (the lines of a
            text block: spans placed with their own ``x`` or ``y``), or ``"subpath"`` (each piece of a
            ``<path>`` that starts with a move, such as the strokes of a handwritten word). On a group,
            every text or path in it takes part, one after another. Defaults to ``"child"``.
        **options
            The preset's options. ``begin`` (``at`` for ``appear`` and ``disappear``) is when the first part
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
        >>> _ = title.text("Hi all", x=0, y=30).animate.stagger("fade_in", 0.1, by="letter", duration=0.3)
        >>> [str(layer.children[-1].get("begin")) for layer in title.children[1:]]
        ['0s', '0.1s', '0.2s', '0.3s', '0.4s']
        >>> words = svg.group()
        >>> _ = words.text("one two", x=0, y=10).animate.stagger("appear", 0.5, by="word")
        >>> [str(layer.children[-1].get("begin")) for layer in words.children[1:]]
        ['0s', '0.5s']
        >>> strokes = svg.group()
        >>> word = strokes.path("M0 0 L10 0 M0 5 L10 5", stroke="black")
        >>> _ = word.animate.stagger("draw", 0.5, by="subpath", duration=0.4)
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
        from ._motion import Motion

        if by == "child":
            for index, child in enumerate(list(self.element)):
                _start(getattr(Motion(child), preset), begin + index * gap, options)
            return cast("Motion", self)
        from .text import CharacterRange

        if by == "subpath":
            found = paths(self.element)
            if not found:
                raise TypeError(f"stagger by 'subpath' needs a <path>; {accepted(self.element)}")
            layers = [layer for path in found for layer in subpath_layers(path)]
            for index, layer in enumerate(layers):
                _start(getattr(Motion(layer), preset), begin + index * gap, options)
            return cast("Motion", self)
        found_texts = texts(self.element)
        if not found_texts:
            raise TypeError(f"stagger by {by!r} needs text; {accepted(self.element)}")
        index = 0
        for text in found_texts:
            units = text._parts(by)
            layers = text._part_layers(units)
            if layers is None:  # text on a path: each part on a full copy of the text
                layers = [CharacterRange(text, start, stop).isolate() for start, stop in reversed(units)][::-1]
            for layer in layers:
                _start(getattr(Motion(layer), preset), begin + index * gap, options)
                index += 1
        return cast("Motion", self)
