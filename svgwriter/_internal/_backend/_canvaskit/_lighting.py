"""
skia's lighting image filters on premultiplied float pixels: surface normals from alpha, then diffuse or
specular shading by a distant, point or spot light.
"""

from __future__ import annotations

import math
from typing import Final

import numpy as np

__all__ = ["light"]

SPECULAR_EXPONENT_RANGE: Final = (1.0, 128.0)
CONE_SMOOTHING: Final = 0.016
"""How far past the cone's cosine a spot light fades in, as skia's anti-aliasing threshold."""
EYE: Final = np.array([0.0, 0.0, 1.0], np.float32)
CHANNEL_MAX: Final = 255
SOBEL_WEIGHT: Final = 4.0
PIXEL_CENTER: Final = 0.5


def _gradient(alpha: np.ndarray, axis: int) -> np.ndarray:
    """The Sobel derivative of *alpha* along *axis* (1 for x), divided by 4, the edge pixels repeated beyond the
    input, as skia computes it everywhere."""
    if axis == 0:
        return _gradient(alpha.T, 1).T
    padded = np.pad(alpha, 1, mode="edge")
    difference = padded[:, 2:] - padded[:, :-2]
    return (difference[:-2] + 2 * difference[1:-1] + difference[2:]) / SOBEL_WEIGHT


def _normals(alpha: np.ndarray, surface_scale: float) -> np.ndarray:
    nx = -surface_scale * _gradient(alpha, 1)
    ny = -surface_scale * _gradient(alpha, 0)
    normals = np.stack([nx, ny, np.ones_like(alpha)], axis=-1)
    return normals / np.linalg.norm(normals, axis=-1, keepdims=True)


def _unit(vectors: np.ndarray) -> np.ndarray:
    length = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return np.divide(vectors, length, out=np.zeros_like(vectors), where=length > 0)


def light(kind: str, args: tuple, alpha: np.ndarray, origin: tuple[int, int]) -> np.ndarray:
    """The lit surface over *alpha* (straight ``0..1``, its top left at grid pixel *origin*), premultiplied.

    *kind* is ``"<distant|point|spot>_<diffuse|specular>"``; *args* are skia's arguments after the input, light
    positions and directions in grid pixels, the color as a ``0xAARRGGBB`` integer.
    """
    source, shading = kind.split("_")
    if source == "distant":
        direction, color, surface_scale, *constants = args
    elif source == "point":
        location, color, surface_scale, *constants = args
    else:
        location, target, exponent, cutoff, color, surface_scale, *constants = args
    rows, columns = alpha.shape
    normals = _normals(alpha, surface_scale)
    rgb = np.array([(color >> shift & 0xFF) / CHANNEL_MAX for shift in (16, 8, 0)], np.float32)
    if source == "distant":
        to_light = np.broadcast_to(_unit(np.array(direction, np.float32)), normals.shape)
        colors = np.broadcast_to(rgb, normals.shape)
    else:
        ys, xs = np.mgrid[origin[1]:origin[1] + rows, origin[0]:origin[0] + columns].astype(np.float32) + PIXEL_CENTER
        surface = np.stack([xs, ys, surface_scale * alpha], axis=-1)
        to_light = _unit(np.array(location, np.float32) - surface)
        colors = np.broadcast_to(rgb, normals.shape)
        if source == "spot":
            axis = _unit(np.array(target, np.float32) - np.array(location, np.float32))
            cosine = -(to_light @ axis)
            outer = math.cos(math.radians(cutoff))
            inner = outer + CONE_SMOOTHING
            scale = np.where(cosine < outer, 0.0, np.power(np.maximum(cosine, 0.0), exponent))
            scale = np.where(cosine < inner, scale * (cosine - outer) / CONE_SMOOTHING, scale)
            colors = rgb * np.maximum(scale, 0.0)[..., None]
    if shading == "diffuse":
        (kd,) = constants
        factor = kd * np.einsum("...i,...i->...", normals, to_light)
        lit = np.clip(colors * factor[..., None], 0.0, 1.0)
        return np.concatenate([lit, np.ones((rows, columns, 1), np.float32)], axis=-1).astype(np.float32)
    ks, shininess = constants
    shininess = min(max(shininess, SPECULAR_EXPONENT_RANGE[0]), SPECULAR_EXPONENT_RANGE[1])
    halfway = _unit(to_light + EYE)
    factor = ks * np.power(np.maximum(np.einsum("...i,...i->...", normals, halfway), 0.0), shininess)
    lit = np.clip(colors * factor[..., None], 0.0, 1.0)
    return np.concatenate([lit, lit.max(axis=-1, keepdims=True)], axis=-1).astype(np.float32)
