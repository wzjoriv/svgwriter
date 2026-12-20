"""
Compositing for :class:`~svgwriter.model.elements.structure.Pixels`: operators and drawing elements onto a pixel grid.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ...._internal._lazy import lazy_numpy

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import ArrayLike

    from ....types import AlphaLike, ColorLike, Operator
    from ._pixels import Pixels
else:
    np = lazy_numpy(globals())

__all__ = ["PixelCompositing"]


class PixelCompositing:
    """Porter-Duff and blend operators between pixel grids, elements and documents."""

    __slots__ = ()

    if TYPE_CHECKING:
        @classmethod
        def from_array(cls, array: ArrayLike, alpha: AlphaLike | None = None) -> Pixels: ...
        @property
        def shape(self) -> tuple[int, int]: ...
        def rgba(self) -> np.ndarray: ...

    def composite(self, backdrop: Pixels | np.ndarray | ColorLike, operator: Operator = "over", *,
                  k: Sequence[float] = ()) -> Pixels:
        """Composite these pixels onto *backdrop*, pixel for pixel.

        ``a | b``, ``a & b``, ``a - b`` and ``a ^ b`` are ``over``, ``in``,
        ``out`` and ``xor``; ``a * b`` is the ``multiply`` blend. To combine
        images, composite their pixels: ``image.pixels | other.pixels``.

        Parameters
        ----------
        backdrop : Pixels, numpy.ndarray or ColorLike
            Pixels underneath, a straight RGBA array, or one color under every
            pixel: a :class:`~svgwriter.Color`, a color string such as
            ``"orange"`` or an RGB(A) sequence of floats in ``0..1``. Arrays
            broadcast, so ``(1, 1, 4)`` is a solid color too.
        operator : CompositeOperator, BlendMode or str, optional
            An ``feComposite`` operator or ``feBlend`` mode. Defaults to ``"over"``.
        k : sequence of float, optional
            ``(k1, k2, k3, k4)`` for ``"arithmetic"``. Defaults to ().

        Returns
        -------
        Pixels
            New pixels; both operands are left unchanged.

        Raises
        ------
        ValueError
            If the operator is unknown, the pixel shapes do not broadcast or a
            color sequence does not hold 3 or 4 values.

        See Also
        --------
        svgwriter.ops.composite_rgba : The same on raw RGBA arrays.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> glass = svg.Pixels.from_array(np.full((2, 2, 3), 1.0), alpha=0.25)
        >>> (glass | np.array([[[0, 0, 0, 1.0]]])).rgba()[0, 0].tolist()
        [0.25, 0.25, 0.25, 1.0]

        A color tints every pixel, here a multiply with orange:

        >>> gray = svg.Pixels.from_array(np.full((2, 2, 3), 0.5))
        >>> [round(v, 3) for v in gray.composite("orange", "multiply").rgba()[0, 0].tolist()]
        [0.5, 0.324, 0.0, 1.0]
        """
        from ....ops.composite import composite_rgba

        under = backdrop.rgba() if isinstance(backdrop, PixelCompositing) else _backdrop_array(backdrop)
        try:
            return type(self).from_array(composite_rgba(self.rgba(), under, operator, k=k))
        except ValueError as error:
            if "broadcast" not in str(error):
                raise
            raise ValueError(f"pixel shapes {self.shape} and {under.shape[:2]} differ; "
                             "rasterize the elements onto one canvas first") from None

    def on_grid(self, element: object) -> Pixels:
        """Render *element* onto a transparent canvas the size of these pixels.

        The element's user units are pixels of this grid, so ``circle(10, 10, 5)``
        lands around pixel ``(10, 10)``. This is how ``pixels | element`` and the
        other operators composite shapes, text and whole documents with an image.

        Parameters
        ----------
        element : Element or Document
            What to draw; it is copied, never moved.

        Returns
        -------
        Pixels
            The rendering, with the same shape as these pixels.

        Raises
        ------
        TypeError
            If *element* is neither an element nor a document.

        See Also
        --------
        composite : Combine two equal-sized grids.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> import svgwriter as svg
        >>> grid = svg.Pixels.from_array(np.zeros((8, 8, 3)))
        >>> grid.on_grid(svg.rect(0, 0, 4, 8, fill="red")).rgba()[4, 1].tolist()
        [1.0, 0.0, 0.0, 1.0]
        """
        from ....document import Document
        from ..core import Element

        rows, columns = self.shape
        if isinstance(element, Document):
            source = element.root.clone()
        elif isinstance(element, Element):
            source = element.clone()
        else:
            raise TypeError(f"cannot draw {type(element).__name__} onto pixels; pass an element or a document")
        canvas = Document(columns, rows)
        canvas.add(source)
        return type(self).from_array(canvas.rasterize(pixels=(columns, rows)))

    def _pair(self, other: object, operator: str) -> Pixels:
        from ....document import Document
        from ..core import Element

        if isinstance(other, (Element, Document)):
            other = self.on_grid(other)
        return self.composite(other, operator) if isinstance(other, (PixelCompositing, np.ndarray)) else NotImplemented  # type: ignore[return-value]

    def __or__(self, other: object) -> Pixels:
        return self._pair(other, "over")

    def __and__(self, other: object) -> Pixels:
        return self._pair(other, "in")

    def __sub__(self, other: object) -> Pixels:
        return self._pair(other, "out")

    def __xor__(self, other: object) -> Pixels:
        return self._pair(other, "xor")

    def __mul__(self, other: object) -> Pixels:
        return self._pair(other, "multiply")


def _backdrop_array(backdrop: object) -> np.ndarray:
    """A straight RGBA float array for *backdrop*: an array as given, a color as one ``(1, 1, 4)`` pixel."""
    from ...color import Color

    if isinstance(backdrop, str):
        backdrop = Color.from_string(backdrop)
    if isinstance(backdrop, Color):
        rgba = np.asarray(backdrop.rgba, dtype=np.float32)
        return rgba.reshape(1, 1, 4) if rgba.ndim == 1 else rgba
    array = np.asarray(backdrop, dtype=np.float32)
    if array.ndim != 1:
        return array
    if array.size == 3:
        array = np.append(array, np.float32(1.0))
    if array.size != 4:
        raise ValueError(f"a color sequence needs 3 or 4 values in 0..1, not {array.size}")
    return array.reshape(1, 1, 4)
