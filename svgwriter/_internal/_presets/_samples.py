"""Sample arguments: the keyword arguments a registered entry is drawn with for its preview.

Shapes, path effects and callout outlines take ``sample={...}`` when registered. Shapes draw their sample
inside a :data:`~svgwriter._internal._constants.SAMPLE_FRAME`-unit square at the origin; the preview sheets,
``svgwriter draw`` and the round-trip tests all read it from here, so each entry has one sample.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, TypeVar, overload

from .._registry import Registry

__all__ = ["SampledRegistry", "mark_sample", "sample_of"]

F = TypeVar("F", bound=Callable[..., Any])
_ATTRIBUTE = "__svgwriter_sample__"


def mark_sample(item: F, sample: Mapping[str, Any] | None) -> F:
    """Attach *sample* to *item* (nothing for None) and return *item*.

    Raises
    ------
    TypeError
        If *sample* is not a mapping of keyword names.

    Examples
    --------
    >>> from svgwriter._internal._presets._samples import mark_sample, sample_of
    >>> sample_of(mark_sample(lambda data, radius: data, {"radius": 4}))
    {'radius': 4}
    """
    if sample is None:
        return item
    if not isinstance(sample, Mapping) or not all(isinstance(key, str) for key in sample):
        raise TypeError(f"sample is a mapping of keyword arguments, got {sample!r}")
    setattr(item, _ATTRIBUTE, dict(sample))
    return item


def sample_of(entry: object) -> dict[str, Any] | None:
    """The sample arguments *entry* was registered with (a fresh copy), or None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._presets._samples import sample_of
    >>> sorted(sample_of(svg.registry.shape.get("rounded_rect")))
    ['corner_radius', 'height', 'width', 'x', 'y']
    >>> sample_of(svg.registry.shape.get("star")) is None
    True
    """
    found = getattr(entry, _ATTRIBUTE, None)
    return None if found is None else dict(found)


class SampledRegistry(Registry[F]):
    """A registry whose entries may take ``sample={...}``, the keyword arguments of their preview.

    Examples
    --------
    >>> from svgwriter._internal._presets._samples import SampledRegistry, sample_of
    >>> notes = SampledRegistry("note")
    >>> @notes.register(sample={"size": 2})
    ... def small(size=1):
    ...     return size
    >>> sample_of(notes.get("small"))
    {'size': 2}
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False,
                 sample: Mapping[str, Any] | None = None) -> F: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False,
                 sample: Mapping[str, Any] | None = None) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None, replace: bool = False,
                 sample: Mapping[str, Any] | None = None) -> F | Callable[[F], F]:
        def decorate(function: F) -> F:
            return Registry.register(self, mark_sample(function, sample), name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register
