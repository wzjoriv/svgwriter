"""
Colour-space conversions over numpy arrays: the conversion tree of :mod:`._spaces`, vectorised.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..._internal._lazy import lazy_numpy
from ._constants import (
    A98_GAMMA,
    A98_TO_XYZ,
    BRADFORD_D50_TO_D65,
    BRADFORD_D65_TO_D50,
    D50_WHITE,
    DEGREES,
    LAB_EPSILON,
    LAB_KAPPA,
    LMS_TO_OKLAB,
    LMS_TO_XYZ,
    OKLAB_TO_LMS,
    P3_TO_XYZ,
    REC2020_ALPHA,
    REC2020_BETA,
    REC2020_GAMMA,
    REC2020_TO_XYZ,
    SRGB_DECODE_THRESHOLD,
    SRGB_ENCODE_THRESHOLD,
    SRGB_GAMMA,
    SRGB_LINEAR_SLOPE,
    SRGB_OFFSET,
    SRGB_TO_XYZ,
    XYZ_TO_LMS,
    XYZ_TO_SRGB,
)
from ._spaces import REC2020_KNEE, REC2020_SLOPE, _lineage, color_space

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import ArrayLike

    from ...types import ColorSpaceName
    from ._space import ColorSpace
else:
    np = lazy_numpy(globals())

__all__ = ["convert_array"]

ArrayConvert = Callable[["np.ndarray"], "np.ndarray"]
HUE_SECTOR = DEGREES / 6


def _signed(values: np.ndarray, function: ArrayConvert) -> np.ndarray:
    return np.copysign(function(np.abs(values)), values)


def _piecewise(knee: float, linear: float, curve: ArrayConvert) -> ArrayConvert:
    def apply(values: np.ndarray) -> np.ndarray:
        magnitude = np.abs(values)
        out = magnitude * linear
        bent = magnitude > knee
        out[bent] = curve(magnitude[bent])
        return np.copysign(out, values)
    return apply


_decode_srgb = _piecewise(SRGB_DECODE_THRESHOLD, 1 / SRGB_LINEAR_SLOPE,
                          lambda c: ((c + SRGB_OFFSET) / (1 + SRGB_OFFSET)) ** SRGB_GAMMA)
_encode_srgb = _piecewise(SRGB_ENCODE_THRESHOLD, SRGB_LINEAR_SLOPE,
                          lambda c: (1 + SRGB_OFFSET) * c ** (1 / SRGB_GAMMA) - SRGB_OFFSET)
_decode_rec2020 = _piecewise(REC2020_KNEE, 1 / REC2020_SLOPE,
                             lambda c: ((c + REC2020_ALPHA - 1) / REC2020_ALPHA) ** REC2020_GAMMA)
_encode_rec2020 = _piecewise(REC2020_BETA, REC2020_SLOPE,
                             lambda c: REC2020_ALPHA * c ** (1 / REC2020_GAMMA) - (REC2020_ALPHA - 1))


def _matrix(matrix: object, *, invert: bool = False) -> ArrayConvert:
    transposed: list[np.ndarray] = []

    def convert(values: np.ndarray) -> np.ndarray:
        if not transposed:  # built on first use, so importing the space table needs no numpy
            array = np.asarray(matrix, dtype=np.float64)
            transposed.append((np.linalg.inv(array) if invert else array).T)
        return values @ transposed[0].astype(values.dtype, copy=False)

    return convert


def _inverse(matrix: object) -> ArrayConvert:
    return _matrix(matrix, invert=True)


def _lab_to_xyz(lab: np.ndarray) -> np.ndarray:
    lightness = lab[..., 0]
    fy = (lightness + 16) / 116
    fx, fz = lab[..., 1] / 500 + fy, fy - lab[..., 2] / 200
    x = np.where(fx ** 3 > LAB_EPSILON, fx ** 3, (116 * fx - 16) / LAB_KAPPA)
    y = np.where(lightness > LAB_KAPPA * LAB_EPSILON, fy ** 3, lightness / LAB_KAPPA)
    z = np.where(fz ** 3 > LAB_EPSILON, fz ** 3, (116 * fz - 16) / LAB_KAPPA)
    return np.stack([x, y, z], axis=-1) * np.asarray(D50_WHITE)


def _xyz_to_lab(xyz: np.ndarray) -> np.ndarray:
    scaled = xyz / np.asarray(D50_WHITE)
    f = np.where(scaled > LAB_EPSILON, np.cbrt(scaled), (LAB_KAPPA * scaled + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def _polar_to_rectangular(lch: np.ndarray) -> np.ndarray:
    angle = np.radians(lch[..., 2])
    return np.stack([lch[..., 0], lch[..., 1] * np.cos(angle), lch[..., 1] * np.sin(angle)], axis=-1)


def _rectangular_to_polar(lab: np.ndarray) -> np.ndarray:
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % DEGREES
    return np.stack([lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), hue], axis=-1)


def _oklab_to_xyz(oklab: np.ndarray) -> np.ndarray:
    return (_matrix(OKLAB_TO_LMS)(oklab) ** 3) @ np.asarray(LMS_TO_XYZ).T


def _xyz_to_oklab(xyz: np.ndarray) -> np.ndarray:
    return np.cbrt(_matrix(XYZ_TO_LMS)(xyz)) @ np.asarray(LMS_TO_OKLAB).T


def _hue(rgb: np.ndarray) -> np.ndarray:
    red, green, blue = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    high, low = rgb.max(axis=-1), rgb.min(axis=-1)
    spread = np.where(high > low, high - low, 1.0)
    sector = np.where(high == red, (green - blue) / spread % 6,
                      np.where(high == green, (blue - red) / spread + 2, (red - green) / spread + 4))
    return np.where(high > low, sector * HUE_SECTOR, 0.0)


def _hue_to_rgb(hue: np.ndarray) -> np.ndarray:
    k = (np.asarray([0.0, 8.0, 4.0]) + hue[..., None] / (DEGREES / 12)) % 12
    return 0.5 - 0.5 * np.clip(np.minimum(k - 3, 9 - k), -1, 1)


def _hsl_to_srgb(hsl: np.ndarray) -> np.ndarray:
    saturation, lightness = hsl[..., 1:2], hsl[..., 2:3]
    amount = saturation * np.minimum(lightness, 1 - lightness)
    return lightness + amount * (2 * _hue_to_rgb(hsl[..., 0]) - 1)


def _srgb_to_hsl(rgb: np.ndarray) -> np.ndarray:
    high, low = rgb.max(axis=-1), rgb.min(axis=-1)
    lightness = (high + low) / 2
    divisor = 1 - np.abs(2 * lightness - 1)
    saturation = np.where((high > low) & (divisor > 0), (high - low) / np.where(divisor > 0, divisor, 1.0), 0.0)
    return np.stack([_hue(rgb), saturation, lightness], axis=-1)


def _hwb_to_srgb(hwb: np.ndarray) -> np.ndarray:
    white, black = hwb[..., 1:2], hwb[..., 2:3]
    total = white + black
    grey = white / np.where(total > 0, total, 1.0)
    return np.where(total >= 1, grey, _hue_to_rgb(hwb[..., 0]) * (1 - total) + white)


def _srgb_to_hwb(rgb: np.ndarray) -> np.ndarray:
    return np.stack([_hue(rgb), rgb.min(axis=-1), 1 - rgb.max(axis=-1)], axis=-1)


TREE: dict[str, tuple[ArrayConvert, ArrayConvert]] = {
    "hsl": (_hsl_to_srgb, _srgb_to_hsl),
    "hwb": (_hwb_to_srgb, _srgb_to_hwb),
    "srgb": (_decode_srgb, _encode_srgb),
    "srgb-linear": (_matrix(SRGB_TO_XYZ), _matrix(XYZ_TO_SRGB)),
    "display-p3": (_decode_srgb, _encode_srgb),
    "display-p3-linear": (_matrix(P3_TO_XYZ), _inverse(P3_TO_XYZ)),
    "a98-rgb": (lambda v: _signed(v, lambda c: c ** A98_GAMMA), lambda v: _signed(v, lambda c: c ** (1 / A98_GAMMA))),
    "a98-rgb-linear": (_matrix(A98_TO_XYZ), _inverse(A98_TO_XYZ)),
    "rec2020": (_decode_rec2020, _encode_rec2020),
    "rec2020-linear": (_matrix(REC2020_TO_XYZ), _inverse(REC2020_TO_XYZ)),
    "xyz-d50": (_matrix(BRADFORD_D50_TO_D65), _matrix(BRADFORD_D65_TO_D50)),
    "lab": (_lab_to_xyz, _xyz_to_lab),
    "lch": (_polar_to_rectangular, _rectangular_to_polar),
    "oklab": (_oklab_to_xyz, _xyz_to_oklab),
    "oklch": (_polar_to_rectangular, _rectangular_to_polar),
}
"""The conversions up to each space's parent and back, on ``(..., 3)`` arrays; parents come from :mod:`._spaces`."""


def convert_array(values: ArrayLike, source: ColorSpaceName | ColorSpace, target: ColorSpaceName | ColorSpace) -> np.ndarray:
    """Convert many colours between two CSS colour spaces at once.

    Parameters
    ----------
    values : array-like
        Shape ``(..., 3)``: channels in `source`, in their CSS units (Lab and LCH lightness
        ``0..100``, OKLab and OKLCH lightness ``0..1``, hues in degrees, HSL and HWB percentages
        as ``0..1``, RGB spaces ``0..1``).
    source, target : str
        CSS colour space names, as in :meth:`Color.mix`: ``"srgb"``, ``"srgb-linear"``,
        ``"display-p3"``, ``"a98-rgb"``, ``"rec2020"``, ``"lab"``, ``"lch"``, ``"oklab"``,
        ``"oklch"``, ``"hsl"``, ``"hwb"``, ``"xyz"``, ``"xyz-d65"`` or ``"xyz-d50"``.

    Returns
    -------
    numpy.ndarray
        The same shape in `target`, ``float32`` for ``float32`` input and ``float64`` otherwise.
        Nothing is clipped, so out-of-gamut values survive.

    Raises
    ------
    ValueError
        If a space is unknown or the last axis is not 3.

    See Also
    --------
    Color.to_space : The same conversion for one colour.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> print(svg.colors.convert_array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], "srgb", "oklab").round(3))
    [[ 0.628  0.225  0.126]
     [ 0.452 -0.032 -0.312]]
    >>> svg.colors.convert_array(np.zeros((2, 2, 3)), "lab", "srgb").shape
    (2, 2, 3)
    """
    data = np.asarray(values)
    data = data.astype(np.float32 if data.dtype == np.float32 else np.float64)
    if data.ndim == 0 or data.shape[-1] != 3:
        raise ValueError(f"expected colours along a last axis of 3, got shape {data.shape}")
    up, down = _lineage(color_space(source)), _lineage(color_space(target))
    common = next(space for space in up if space in down)
    for space in up[:up.index(common)]:
        data = TREE[space][0](data)
    for space in reversed(down[:down.index(common)]):
        data = TREE[space][1](data)
    return data
