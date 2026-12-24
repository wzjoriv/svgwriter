"""
Color grading looks: ``.cube`` 3D LUTs and RGB device links read, applied to sRGB pixels and written.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from os import PathLike, fspath
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeAlias

from ..._internal._color._icc_constants import CUBE_DIGITS, CUBE_SIZE, CUBE_SUFFIX, ICC_SIGNATURE
from ..._internal._lazy import lazy_numpy
from ..._internal._messages import count

if TYPE_CHECKING:
    import numpy as np
else:
    np = lazy_numpy(globals())

__all__ = ["LookLike", "cube_text", "grade_rgb", "look_profile"]

LookLike: TypeAlias = "str | PathLike[str] | bytes | Any"
"""A grading look: a ``.cube`` file, its bytes, an RGB device link (path, bytes or ``lcms2.Profile``) or a
registered profile name."""


def look_profile(look: LookLike) -> Any:
    """The RGB to RGB device link a look stands for.

    Parameters
    ----------
    look : str, os.PathLike, bytes or lcms2.Profile
        A name from ``svg.colors.profiles``, a path to a ``.cube`` LUT or an ICC device link, the
        bytes of either, or a loaded profile.

    Returns
    -------
    lcms2.Profile
        The device link; a file is read once per modification time.

    Raises
    ------
    FileNotFoundError
        If a path names no file.
    ValueError
        If the profile is not an RGB to RGB device link.

    Examples
    --------
    >>> import lcms2
    >>> from svgwriter.model.color._lut import look_profile
    >>> cube = lcms2.Transform("sRGB", "sRGB").to_cube(size=2).encode()
    >>> look_profile(cube).device_class.value
    'link'
    """
    from lcms2 import Profile

    if isinstance(look, str) and not look.lower().endswith(CUBE_SUFFIX):
        from . import PROFILES

        found = PROFILES.find(look)
        if found is not None:
            return _checked(found, look)
    if isinstance(look, (str, PathLike)):
        path = Path(look)
        if not path.is_file():
            raise FileNotFoundError(f"no LUT or device link file at {fspath(look)!r}")
        return _checked(_read(str(path.resolve()), path.stat().st_mtime_ns), fspath(look))
    if isinstance(look, (bytes, bytearray, memoryview)):
        data = bytes(look)
        offset, signature = ICC_SIGNATURE
        is_icc = data[offset:offset + len(signature)] == signature
        return _checked(Profile.from_bytes(data) if is_icc else Profile.from_cube(data), "the bytes")
    return _checked(look, repr(look))


@lru_cache(maxsize=16)
def _read(path: str, modified: int) -> Any:
    from lcms2 import Profile

    return Profile(path)


def _checked(profile: Any, name: str) -> Any:
    kind = str(getattr(profile.device_class, "value", profile.device_class))
    spaces = (str(getattr(profile.color_space, "value", profile.color_space)), str(getattr(profile.pcs, "value", profile.pcs)))
    if kind != "link" or spaces != ("RGB", "RGB"):
        raise ValueError(f"{name} is not a color grading look: expected a .cube LUT or an RGB to RGB device link, "
                         f"got a {kind} profile from {spaces[0]} to {spaces[1]}")
    return profile


def grade_rgb(rgb: np.ndarray, look: LookLike, amount: float = 1.0) -> np.ndarray:
    """sRGB values graded through a look, mixed with the originals by *amount*.

    Parameters
    ----------
    rgb : numpy.ndarray
        Float sRGB ``(..., 3)``; values are clipped to ``0..1`` first, as a LUT covers that range.
    look : str, os.PathLike, bytes or lcms2.Profile
        The look, as :func:`look_profile` takes it.
    amount : float, optional
        How much of the look: 0 keeps the colors, 1 applies it fully. Defaults to 1.0.

    Returns
    -------
    numpy.ndarray
        ``float32`` graded sRGB of the same shape.

    Examples
    --------
    >>> import numpy as np, lcms2
    >>> from svgwriter.model.color._lut import grade_rgb
    >>> identity = lcms2.Transform("sRGB", "sRGB").to_cube(size=2).encode()
    >>> [round(float(v), 2) for v in grade_rgb(np.array([0.2, 0.4, 0.6]), identity)]
    [0.2, 0.4, 0.6]
    """
    from lcms2 import Transform

    source = np.ascontiguousarray(np.clip(rgb, 0.0, 1.0), dtype=np.float64)
    graded = np.asarray(Transform(look_profile(look), normalized=True)(source))
    if amount != 1:
        graded = source + (graded - source) * float(amount)
    return graded.astype(np.float32)


def cube_text(look: Callable[[Any], Any] | LookLike, size: int = CUBE_SIZE, title: str | None = None) -> str:
    """A ``.cube`` 3D LUT sampling a look on a ``size`` cubed grid of sRGB colors.

    Parameters
    ----------
    look : callable, str, os.PathLike, bytes or lcms2.Profile
        A function from a :class:`~svgwriter.Color` array to colors (a Color, or sRGB values
        ``(..., 3)``), or a look as :func:`look_profile` takes it, resampled.
    size : int, optional
        Grid points per axis, 2 to 65. Defaults to 33.
    title : str, optional
        The ``TITLE`` line. Defaults to None, no title.

    Returns
    -------
    str
        The LUT text, red changing fastest as the format wants.

    Raises
    ------
    ValueError
        If *size* is outside 2..65, or the function's result does not hold one color per input.

    Examples
    --------
    >>> from svgwriter.model.color._lut import cube_text
    >>> cube_text(lambda colors: colors, size=2).splitlines()[:3]
    ['LUT_3D_SIZE 2', '0.000000 0.000000 0.000000', '1.000000 0.000000 0.000000']
    """
    from lcms2 import Transform

    if not 2 <= int(size) <= 65:
        raise ValueError(f"a .cube LUT has 2 to 65 grid points per axis, got {size}")
    if not callable(look):
        text = Transform(look_profile(look)).to_cube(size=int(size), title=title)
        return str(text)
    from .color import Color

    axis = np.linspace(0.0, 1.0, int(size))
    blue, green, red = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([red, green, blue], axis=-1).reshape(-1, 3)
    result = look(Color(grid))
    values = result.to("srgb").channels if isinstance(result, Color) else np.asarray(result, dtype=float)[..., :3]
    if values.shape != grid.shape:
        raise ValueError(f"the look returned shape {values.shape} for {count(len(grid), 'color')}; return one color per color")
    lines = [f'TITLE "{title}"'] if title else []
    lines.append(f"LUT_3D_SIZE {int(size)}")
    lines += [" ".join(f"{value:.{CUBE_DIGITS}f}" for value in row) for row in np.clip(values, 0.0, 1.0)]
    return "\n".join(lines) + "\n"
