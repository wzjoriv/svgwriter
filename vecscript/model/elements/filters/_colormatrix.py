"""
Shortcut constructors for ``<feColorMatrix>``: saturate, hue rotation, luminance-to-alpha and grayscale.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._typing import Self
from ._constants import LUMA_BLUE, LUMA_GREEN, LUMA_RED

__all__ = ["ColorMatrixShortcuts"]


class ColorMatrixShortcuts:
    """Common color matrices; mixed into :class:`~vecscript.model.elements.filters.FeColorMatrix`."""

    __slots__ = ()

    if TYPE_CHECKING:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            """Declared for type checkers: the element class this mixes into takes the arguments."""

    @classmethod
    def saturate(cls, amount: float, **kwargs: Any) -> Self:
        """Create a saturation adjustment.

        Parameters
        ----------
        amount : float
            0 gives grayscale and 1 leaves colors unchanged.
        **kwargs
        Sub-region (``x``, ``y``, ``width``, ``height``), ``result``, ``in_``
        and other SVG attributes in Python spelling.

        Returns
        -------
        FeColorMatrix
            The new primitive.

        Examples
        --------
        >>> import vecscript as vs
        >>> str(vs.elements.FeColorMatrix.saturate(0.5))
        '<feColorMatrix type="saturate" values="0.5"/>'
        """
        from ._effects import ColorMatrixType

        return cls(ColorMatrixType.SATURATE, amount, **kwargs)

    @classmethod
    def hue_rotate(cls, degrees: float, **kwargs: Any) -> Self:
        """Create a hue rotation.

        Parameters
        ----------
        degrees : float
            Angle of the rotation around the hue circle.
        **kwargs
        Sub-region (``x``, ``y``, ``width``, ``height``), ``result``, ``in_``
        and other SVG attributes in Python spelling.

        Returns
        -------
        FeColorMatrix
            The new primitive.

        Notes
        -----
        The matrix works on the values in the filter's ``color-interpolation-filters`` space, ``linearRGB``
        unless the ``<filter>`` says otherwise; :func:`vecscript.filters.hue_rotate` asks for ``sRGB``.

        Examples
        --------
        >>> import vecscript as vs
        >>> str(vs.elements.FeColorMatrix.hue_rotate(90))
        '<feColorMatrix type="hueRotate" values="90"/>'
        """
        from ._effects import ColorMatrixType

        return cls(ColorMatrixType.HUE_ROTATE, degrees, **kwargs)

    @classmethod
    def luminance_to_alpha(cls, **kwargs: Any) -> Self:
        """Create a transform that moves luminance into the alpha channel.

        Parameters
        ----------
        **kwargs
        Sub-region (``x``, ``y``, ``width``, ``height``), ``result``, ``in_``
        and other SVG attributes in Python spelling.

        Returns
        -------
        FeColorMatrix
            The new primitive.

        Examples
        --------
        >>> import vecscript as vs
        >>> str(vs.elements.FeColorMatrix.luminance_to_alpha())
        '<feColorMatrix type="luminanceToAlpha"/>'
        """
        from ._effects import ColorMatrixType

        return cls(ColorMatrixType.LUMINANCE_TO_ALPHA, **kwargs)

    @classmethod
    def grayscale(cls, **kwargs: Any) -> Self:
        """Create a matrix converting colors to luminance gray, keeping alpha.

        Parameters
        ----------
        **kwargs
        Sub-region (``x``, ``y``, ``width``, ``height``), ``result``, ``in_``
        and other SVG attributes in Python spelling.

        Returns
        -------
        FeColorMatrix
            The new primitive.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.elements.FeColorMatrix.grayscale().get("type") is None  # SVG's matrix
        True
        """
        row = (LUMA_RED, LUMA_GREEN, LUMA_BLUE, 0.0, 0.0)
        return cls(values=row * 3 + (0.0, 0.0, 0.0, 1.0, 0.0), **kwargs)
