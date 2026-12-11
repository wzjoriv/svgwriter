"""
Soft proofs: how rendered sRGB pixels will look once printed through an output profile.
"""

from __future__ import annotations

import numpy as np

from ._icc_constants import GAMUT_TOLERANCE, LIGHTNESS_IGNORED, PROOF_LAB
from ._icc_output import OutputProfile, output_profile, print_intent

__all__ = ["out_of_gamut", "proof_pixels"]


def proof_pixels(rgba: np.ndarray, target: OutputProfile, intent: str | None = None,
                 warning: tuple[float, float, float] | None = None) -> np.ndarray:
    """Simulate printing: sRGB to the target's ink and back to sRGB for the screen.

    Parameters
    ----------
    rgba : numpy.ndarray
        Opaque float ``(H, W, 4)`` sRGB pixels, already on the paper colour.
    target : OutputProfile
        The output profile (CMYK, RGB or gray).
    intent : str, optional
        The rendering intent of the print. Defaults to relative colorimetric. Absolute
        colorimetric also shows the paper's own colour.
    warning : (float, float, float), optional
        An sRGB colour painted flat over pixels the output cannot reproduce. Defaults to None.

    Returns
    -------
    numpy.ndarray
        ``float32`` ``(H, W, 4)`` sRGB with the alpha of *rgba*.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> from svgwriter._internal._color._proof import proof_pixels
    >>> white = np.ones((1, 1, 4), np.float32)
    >>> proof_pixels(white, output_profile("srgb")).round(3).tolist()
    [[[1.0, 1.0, 1.0, 1.0]]]
    """
    name, bpc = print_intent(intent)
    srgb = output_profile("srgb").profile
    rgb = np.ascontiguousarray(np.clip(rgba[..., :3], 0.0, 1.0), dtype=np.float64)
    printed = target.profile.transform(srgb.transform(rgb, target.profile, intent=name, bpc=bpc, normalized=True),
                                       srgb, intent="absolute" if name == "absolute" else "relative", normalized=True)
    shown = np.clip(np.asarray(printed, dtype=np.float32), 0.0, 1.0)
    if warning is not None:
        shown[out_of_gamut(rgb, target)] = warning
    return np.concatenate([shown, rgba[..., 3:].astype(np.float32)], axis=-1)


def out_of_gamut(rgb: np.ndarray, target: OutputProfile) -> np.ndarray:
    """Which sRGB colours the output cannot reproduce within a just-visible difference.

    Each colour is sent to the output colorimetrically, without compression, and read back; a
    CIEDE2000 difference in chroma and hue above :data:`GAMUT_TOLERANCE` marks it. Lightness is
    left out: every press prints a lighter black than a screen shows, and black point
    compensation maps it, so dark tones are not warnings.

    Parameters
    ----------
    rgb : numpy.ndarray
        Float ``(..., 3)`` sRGB in ``0..1``.
    target : OutputProfile
        The output profile.

    Returns
    -------
    numpy.ndarray
        Booleans of shape ``rgb.shape[:-1]``.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> from svgwriter._internal._color._proof import out_of_gamut
    >>> out_of_gamut(np.array([[0.5, 0.5, 0.5]]), output_profile("srgb")).tolist()
    [False]
    """
    from lcms2 import delta_e

    srgb = output_profile("srgb").profile
    values = np.ascontiguousarray(rgb, dtype=np.float64)
    wanted = srgb.transform(values, PROOF_LAB, intent="relative")
    device = srgb.transform(values, target.profile, intent="relative", normalized=True)
    device = np.clip(device, 0.0, 1.0)
    reached = target.profile.transform(np.ascontiguousarray(device), PROOF_LAB, intent="relative", normalized=True)
    return np.asarray(delta_e(wanted, reached, Kl=LIGHTNESS_IGNORED) > GAMUT_TOLERANCE)
