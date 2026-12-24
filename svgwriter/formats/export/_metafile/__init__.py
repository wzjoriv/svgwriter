"""
Windows enhanced metafiles (``.emf``) out: vector drawings Office, LibreOffice and other Windows programs take in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._format import Format
from .._fallback import FALLBACK_DPI, Fallback, effect_scale
from ._constants import EMF_HEADER, EMF_SIGNATURE_BYTES

if TYPE_CHECKING:
    from ....document import Document

__all__: list[str] = []


def emf(document: Document, *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> bytes:
    """A Windows enhanced metafile: outlines with solid fills, lines and dashes, text as text, pictures.

    Office, LibreOffice and other Windows programs place it as a vector picture that stays sharp when
    scaled, and break it apart into shapes on request (PowerPoint's *Ungroup*, LibreOffice's *Break*).
    EMF has no transparency or gradients: translucent shapes are written opaque and gradients as their
    average color, and the export's report says so.

    Parameters
    ----------
    document : Document
        The drawing; one unit is one pixel at 96 per inch.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks: ``"image"`` embeds a picture of them, ``"drop"``
        keeps their shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    bytes
        The metafile.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(60, 30)
    >>> _ = doc.rect(5, 5, 50, 20, rx=4, fill="gold", stroke="black")
    >>> doc.export("emf")[40:44]
    b' EMF'
    """
    from ._emf import to_emf

    return to_emf(document, effect_scale=effect_scale(fallback, dpi))


class EmfFormat(Format, name="emf", mime="image/emf", mimes=("image/x-emf",), extensions=(".emf",)):
    def write(self, document: Document, *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> bytes:
        """Windows enhanced metafile: vector outlines, text as text and pictures, no transparency."""
        return emf(document, fallback=fallback, dpi=dpi)

    def recognizes(self, data: bytes) -> bool:
        """An ``EMR_HEADER`` record carrying the `` EMF`` signature, so reading one says the format is write-only."""
        return data[:4] == EMF_HEADER and data[40:44] == EMF_SIGNATURE_BYTES
