"""
Arithmetic, clipping, gamut mapping and compositing of color arrays, with numpy.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, cast

from ..._internal._lazy import lazy_numpy
from ._constants import COLOR_CHANNELS, COORD_TOLERANCE, DEGREES, GAMUT_EPSILON, GAMUT_JND, GAMUT_STEPS
from ._device import convert_channels
from ._space import ColorSpace, css_space
from ._space_arrays import convert_array
from ._space_info import SPACE_INFO

if TYPE_CHECKING:
    import numpy as np

    from ...types import ArrayLike, ColorSpaceName
    from .color import Color
else:
    np = lazy_numpy(globals())

__all__ = ["VectorMath"]

ArrayOperation = Callable[["np.ndarray", "np.ndarray"], "np.ndarray"]


def _vector_module() -> Any:
    from . import _vector

    return _vector


def mixed_spaces(operation: Any, other: str, mine: str) -> TypeError:
    """The error for channel arithmetic between colors of two spaces."""
    text = _MIXED[operation.__name__].format(other=other, mine=mine)
    return TypeError(f"{text}; convert one first, e.g. other.to({str(mine)!r})")


def _operand(other: Any, space: ColorSpace, operation: Any) -> np.ndarray | None:
    """*other* as channels to combine with colors in *space*: a color in that space, numbers per color or channel."""
    from .color import Color

    if isinstance(other, (Color, str)):
        partner = _vector_module().as_vector(other)
        if partner._space != space:
            raise mixed_spaces(operation, partner._space, space)
        return partner._channels
    try:
        values = np.asarray(other, dtype=float)
    except (TypeError, ValueError):
        return None
    if values.ndim and values.shape[-1] == space.size:
        return values
    return values[..., None]


def _clipped(channels: np.ndarray, space: str) -> np.ndarray:
    info = SPACE_INFO[space]
    planes = []
    for index, (low, high) in enumerate(info.ranges):
        plane = channels[..., index]
        planes.append(plane % DEGREES if index == info.hue else np.clip(plane, low, high))
    return np.stack(planes, axis=-1)


def _inside(rgb: np.ndarray) -> np.ndarray:
    return ((rgb >= -COORD_TOLERANCE) & (rgb <= 1 + COORD_TOLERANCE)).all(axis=-1)


def _rgb_space(name: str) -> ColorSpace | None:
    """The CSS RGB space called *name*, or None when the name is no CSS space (a profile name)."""
    from ..._internal._errors import UnknownNameError

    try:
        space = css_space(name)
    except (UnknownNameError, ValueError):
        return None
    if space.device or SPACE_INFO[space].names[0][0] != "r":
        raise ValueError(f"in_gamut_of needs an RGB space such as 'display-p3' or a profile, not {name!r}")
    return space


def _output(gamut: Any) -> Any:
    """The output profile a gamut check goes through: a profile name, bytes, a file or an ``lcms2.Profile``."""
    from os import PathLike
    from pathlib import Path

    from ..._internal._color._icc_output import output_profile
    from ..._internal._color._transforms import profile_bytes

    if isinstance(gamut, PathLike):
        return output_profile(Path(gamut).read_bytes())
    if isinstance(gamut, (str, bytes, bytearray, memoryview)):
        return output_profile(gamut if isinstance(gamut, str) else bytes(gamut))
    return output_profile(profile_bytes(gamut))


def _distance(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    return np.linalg.norm(convert_array(first, "oklch", "oklab") - convert_array(second, "oklch", "oklab"), axis=-1)


def gamut_map(oklch: np.ndarray, gamut: ColorSpaceName | ColorSpace) -> np.ndarray:
    """CSS Color 4 gamut mapping of OKLCH channels into the RGB *gamut*, as channels in that gamut, clipped."""
    lightness, chroma = oklch[..., 0], oklch[..., 1]
    target = convert_array(oklch, "oklch", gamut)
    settled = _inside(target)
    result = np.where(settled[..., None], target, np.clip(target, 0.0, 1.0))
    result[lightness >= 1] = 1.0
    result[lightness <= 0] = 0.0
    settled |= (lightness >= 1) | (lightness <= 0)
    pending = ~settled & (_distance(convert_array(result, gamut, "oklch"), oklch) >= GAMUT_JND)
    low, high, low_inside = np.zeros_like(chroma), chroma.copy(), np.ones_like(chroma, dtype=bool)
    for _ in range(GAMUT_STEPS):
        middle = (low + high) / 2
        current = oklch.copy()
        current[..., 1] = middle
        rgb = convert_array(current, "oklch", gamut)
        clipped = np.clip(rgb, 0.0, 1.0)
        result = np.where(pending[..., None], clipped, result)
        raise_low = pending & low_inside & _inside(rgb)
        error = _distance(convert_array(clipped, gamut, "oklch"), current)
        close = pending & ~raise_low & (error < GAMUT_JND)
        low_inside &= ~close
        low = np.where(raise_low | close, middle, low)
        high = np.where(pending & ~raise_low & ~close, middle, high)
        pending &= ~(close & (GAMUT_JND - error < GAMUT_EPSILON)) & (high - low > GAMUT_EPSILON)
    return result


class VectorMath:
    """Arithmetic and compositing of color arrays, overriding the single-color forms."""

    __slots__ = ()


    def _arithmetic(self, other: Any, operation: Any, reflected: bool) -> Any:
        colors = cast("Color", self)
        theirs = _operand(other, colors._space, operation)
        if theirs is None:
            return NotImplemented
        mine = colors.channels
        numpy_operation: ArrayOperation = getattr(np, _NUMPY[operation.__name__])
        result = numpy_operation(theirs, mine) if reflected else numpy_operation(mine, theirs)
        return _vector_module().vector(np.array(result, dtype=float), colors._alpha, colors.space)

    def clamp(self) -> Color:
        colors = cast("Color", self)
        return _vector_module().vector(_clipped(colors.channels, colors.space), colors._alpha, colors.space)

    def to_gamut(self, gamut: ColorSpaceName = "srgb") -> Color:
        colors = cast("Color", self)
        name = css_space(gamut)
        if name.device or SPACE_INFO[name].names[0][0] != "r":
            raise ValueError(f"to_gamut needs an RGB gamut such as 'srgb' or 'display-p3', not {gamut!r}")
        if colors._space.device:
            return _vector_module().vector(colors.channels.copy(), colors._alpha, colors._space)
        mapped = gamut_map(colors._in("oklch"), name)
        inside = _inside(convert_array(colors.channels, colors.space, name))
        channels = np.where(inside[..., None], colors.channels, convert_array(mapped, name, colors.space))
        return _vector_module().vector(channels, colors._alpha, colors.space)

    def in_gamut_of(self, gamut: Any) -> Any:
        colors = cast("Color", self)
        if isinstance(gamut, str) and (space := _rgb_space(gamut)) is not None:
            inside = _inside(colors._in(space))
        else:
            from ..._internal._color._proof import lab_out_of_gamut

            inside = ~lab_out_of_gamut(colors._in("lab"), _output(gamut))
        return bool(inside) if np.ndim(inside) == 0 else inside

    def composite(self, backdrop: Any, operator: str = "over", *, k: Sequence[float] = (),
                  opacity: ArrayLike | None = None) -> Color:
        from ...ops.composite import composite_rgba

        module = _vector_module()
        colors = cast("Color", self)
        under = module.as_vector(backdrop)
        alpha = colors._opacity() if opacity is None else colors._opacity() * np.asarray(opacity, dtype=float)
        source = np.concatenate([np.broadcast_to(colors._in("srgb"), alpha.shape + (COLOR_CHANNELS,)),
                                 np.broadcast_to(alpha, alpha.shape)[..., None]], axis=-1)
        bottom = np.concatenate([under._in("srgb"), under._opacity()[..., None]], axis=-1)
        result = np.asarray(composite_rgba(source.astype(float), bottom.astype(float), operator, k=k), dtype=float)
        channels = convert_channels(result[..., :COLOR_CHANNELS], css_space("srgb"), under._space)
        kept = result[..., COLOR_CHANNELS]
        if not (colors.has_alpha or under.has_alpha or opacity is not None) and (kept == 1).all():
            kept = None
        elif kept.ndim == 0:
            kept = float(kept)
        return module.vector(channels, kept, under.space)

    def over(self, backdrop: Any, *, opacity: ArrayLike | None = None) -> Color:
        return self.composite(backdrop, "over", opacity=opacity)

    def blend(self, backdrop: Any, mode: str = "normal", *, opacity: ArrayLike | None = None) -> Color:
        return self.composite(backdrop, mode, opacity=opacity)


_NUMPY: dict[str, str] = {"_add": "add", "_subtract": "subtract", "_multiply": "multiply", "_divide": "divide"}
"""The numpy name of the array form of each single-color channel operation."""
_MIXED: dict[str, str] = {"_add": "cannot add a {other} color to a {mine} color",
                          "_subtract": "cannot subtract a {other} color from a {mine} color",
                          "_multiply": "cannot multiply a {mine} color by a {other} color",
                          "_divide": "cannot divide a {mine} color by a {other} color"}
"""What each channel operation says when the two colors are in different spaces."""
