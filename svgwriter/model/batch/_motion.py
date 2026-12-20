"""
Animation presets for every item of a batch, with per-item arguments and a stagger.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from ..._internal._pictured import Pictured

if TYPE_CHECKING:
    import numpy as np

    from ..elements._motion import Motion
    from ._batch import Batch
else:
    np = lazy_numpy(globals())

__all__ = ["BatchMotion"]


def _timing_name(preset: Callable[..., Any]) -> str | None:
    """The keyword a preset takes its start time by: ``begin``, ``at`` (appear, disappear) or none (per-frame animations)."""
    try:
        parameters = inspect.signature(preset).parameters
    except (TypeError, ValueError):
        return "begin"
    return next((name for name in ("begin", "at") if name in parameters), None)


class BatchMotion:
    """``batch.animate``: each preset runs on every item, each item starting *stagger* seconds after the last.

    Every preset of :attr:`Element.animate <svgwriter.model.elements.Element.animate>` is available
    with its own arguments plus ``stagger`` (seconds, default 0). Array arguments with one entry per
    item (``begin`` included) give each item its own value; anything else is shared. :attr:`whole`
    animates the batch as one unit instead.

    Parameters
    ----------
    batch : Batch
        The batch to animate; it is expanded.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> dots = svg.batch.circles([0, 10], 0, 2)
    >>> _ = dots.animate.place(np.array([5, 15]), 20, duration=1)
    >>> len(dots[0].children), len(dots[1].children)
    (1, 1)
    """

    __slots__ = ("batch",)

    def __init__(self, batch: Batch) -> None:
        self.batch = batch

    def __svgwriter__(self) -> Any:
        """The batch, animated, over a timeline of its animations (``doc.add(batch.animate)``, notebook display)."""
        from ..._internal._handle_previews import motion_picture

        return motion_picture([self.batch], "batch.animate")

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    @property
    def whole(self) -> Motion:
        """The presets on the batch as one unit, without expanding it: ``batch.animate.whole.spin(2)``.

        Returns
        -------
        Motion
            :attr:`Element.animate <svgwriter.model.elements.Element.animate>` of the batch's group, so a
            spin turns every item around the batch's center and a fade fades them together.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10, 20], 0, 2)
        >>> _ = dots.animate.whole.fade_in(0.5)
        >>> dots.children[0].tag, len(dots), dots.compact
        ('animate', 3, True)
        """
        from ..elements.core import Element

        return Element.animate.fget(self.batch)  # type: ignore[attr-defined,no-any-return]

    def __call__(self, name: str, /, *args: Any, **options: Any) -> BatchMotion:
        """Run the preset registered as *name* on every item: ``batch.animate("fade_in", 1, stagger=0.1)``.

        Parameters
        ----------
        name : str
            An animation preset name.
        *args, **options
            The preset's arguments, plus ``stagger``.

        Returns
        -------
        BatchMotion
            This object, to chain.
        """
        return getattr(self, name)(*args, **options)  # type: ignore[no-any-return]

    def __getattr__(self, name: str) -> Callable[..., BatchMotion]:
        if name.startswith("_"):
            raise AttributeError(name)
        preset = getattr(self.batch.items[0].animate if len(self.batch) else _probe().animate, name)
        timing = _timing_name(preset)

        def run(*args: Any, stagger: float = 0.0, **options: Any) -> BatchMotion:
            items = self.batch.items
            count = len(items)
            if timing is not None:
                start = np.broadcast_to(np.asarray(options.get(timing, 0.0), dtype=float), (count,))
                options[timing] = start + stagger * np.arange(count)
            for index, item in enumerate(items):
                getattr(item.animate, name)(*(_pick(value, index, count) for value in args),
                                            **{key: _pick(value, index, count) for key, value in options.items()})
            return self

        run.__name__ = name
        run.__doc__ = preset.__doc__
        return run

    def __dir__(self) -> list[str]:
        return sorted({*dir(_probe().animate), "whole"} - {"element"})


def _probe() -> Any:
    from ..elements.shapes import Circle

    return Circle(0, 0, 1)


def _pick(value: Any, index: int, count: int) -> Any:
    """Item *index*'s share of *value*: its entry of a one-per-item array, else *value* itself."""
    if isinstance(value, np.ndarray) and value.ndim >= 1 and value.shape[0] == count:
        entry = value[index]
        return entry.item() if isinstance(entry, np.generic) else entry
    return value
