"""Named canvas sizes for ``Document(size=name)``, scenes and project files."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._registry import Registry

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import LengthLike




class SizePresets(Registry["PageSize"]):
    """Named canvas sizes for ``Document(size=name)``, ``Scene.size`` and project files.

    Register with a call, ``svg.registry.size(name, width, height, replace=False)``. Sizes with a physical unit
    (``"210mm"``, ``svg.inch(11)``) make documents whose ``viewBox`` counts in that unit; plain numbers are
    pixels. Every name also works with ``-landscape`` and ``-portrait`` appended, and appears as an attribute
    of :data:`svgwriter.sizes` with the name turned into an identifier.

    Examples
    --------
    >>> import svgwriter as svg
    >>> _ = svg.registry.size("poster-50x70", "50cm", "70cm")
    >>> svg.sizes.poster_50x70.landscape.width
    70.0
    >>> svg.Document(size="poster-50x70-landscape").root.get("viewBox").width
    70.0
    >>> _ = svg.registry.size.unregister("poster-50x70")
    """

    def __call__(self, name: str, width: LengthLike, height: LengthLike, *, replace: bool = False) -> PageSize:
        """Register the size *width* by *height* as *name*; a taken name raises ValueError naming its owner."""
        from ...model.units.sizes import PageSize

        return self.register(PageSize.of(width, height), name=name, replace=replace)

    def _name_of(self, item: object) -> str:
        raise TypeError("sizes register with a name: svg.registry.size(name, width, height)")
