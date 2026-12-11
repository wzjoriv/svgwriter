"""
Colours with a shape: the array form of :class:`~svgwriter.model.color.Color`, one colour space over any leading axes.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ._array_blending import lighten_array, mix_arrays
from ._constants import CHANNEL_MAX, COLOR_CHANNELS
from ._space_arrays import convert_array
from ._space_info import SPACE_INFO
from ._spaces import color_space
from ._vector_maths import VectorMaths
from ._vector_shapes import VectorShapes
from .color import Color, as_color

if TYPE_CHECKING:
    from numpy.typing import DTypeLike

    from ...types import ArrayLike, ColorSpaceName

__all__ = ["VectorColor", "as_vector", "become", "colors_of", "promote"]

PER_COLOR = ("saturate", "desaturate", "hue_shift", "complement", "grayscale", "invert", "readable", "tint",
             "shade", "posterize", "sepia", "gamma", "scale")
"""Color methods applied colour by colour, giving a colour array of the same shape."""
PER_NUMBER = ("contrast", "delta", "delta_e2000")
"""Color methods applied colour by colour, giving an array of numbers of the same shape."""
PER_PROPERTY = ("luminance", "is_dark", "is_light", "in_gamut", "hsl", "uint8")
"""Color properties read colour by colour into an array of the leading shape (plus a channel axis)."""
SCALAR_ONLY = ("to_css", "svg_value", "with_icc")
"""Color methods that only make sense for one colour."""
COMPACT_LIMIT = 4096
"""Largest 1-D alpha array checked for being uniform (and then kept as one float) when a colour array is made."""


def canonical(space: str) -> ColorSpaceName:
    return cast("ColorSpaceName", color_space(space))


def checked_alpha(alpha: Any, shape: tuple[int, ...]) -> float | np.ndarray:
    """*alpha* as a float or an array that broadcasts against *shape*, checked to be in ``0..1``."""
    data = np.asarray(alpha, dtype=float)
    if not ((data >= 0) & (data <= 1)).all():
        raise ValueError("alpha must be in 0..1")
    if data.ndim == 0:
        return float(data)
    try:
        np.broadcast_shapes(data.shape, shape)
    except ValueError:
        raise ValueError(f"alpha of shape {data.shape} does not broadcast against colours of shape {shape}") from None
    return np.array(data)


def _listed_colors(values: object) -> bool:
    return isinstance(values, (list, tuple)) and any(isinstance(item, (Color, str)) for item in values)


def colors_of(values: Any, space: str = "srgb", *, alpha: ArrayLike | None = None) -> Color:
    """The colour or colours in *values*: what ``Color(values, space, alpha=)`` builds.

    A shape of ``()`` with a single alpha gives a plain :class:`Color`; anything else a colour array.
    """
    name = canonical(space)
    embedded: Any
    if isinstance(values, str) or (isinstance(values, Color) and not isinstance(values, VectorColor)):
        single = as_color(values)
        if alpha is None:
            return single
        return single.with_alpha(float(np.asarray(alpha))) if np.ndim(alpha) == 0 else promote(single).with_alpha(alpha)
    if isinstance(values, VectorColor):
        channels, embedded = convert_array(values.channels, values.space, name), values._alpha
    elif _listed_colors(values):
        items = [as_color(item) for item in values]
        channels = np.array([item.coords(name) for item in items], dtype=float)
        alphas = np.array([item.a for item in items], dtype=float)
        embedded = alphas if (alphas != 1.0).any() else None
    else:
        data = np.asarray(values)
        data = data.astype(np.float32 if data.dtype == np.float32 else np.float64)
        if data.ndim == 0 or data.shape[-1] not in (COLOR_CHANNELS, COLOR_CHANNELS + 1):
            raise ValueError(f"{name} colours need {COLOR_CHANNELS} channels, or {COLOR_CHANNELS + 1} with "
                             f"alpha, along the last axis; got shape {data.shape}")
        channels = data[..., :COLOR_CHANNELS]
        embedded = data[..., COLOR_CHANNELS] if data.shape[-1] > COLOR_CHANNELS else None
    if not np.isfinite(channels).all():
        raise ValueError("colour channels must be finite")
    if alpha is not None:
        if embedded is not None and not (np.ndim(embedded) == 0 and embedded == 1):
            raise ValueError("alpha given twice: in the values and as alpha=")
        embedded = alpha
    if embedded is not None:
        embedded = checked_alpha(embedded, channels.shape[:-1])
    return VectorColor.made(np.array(channels), embedded, name)


def become(target: Color, values: Any, space: str, alpha: Any) -> None:
    """Fill a fresh ``Color`` with what ``Color(values, space, alpha=)`` describes, switching it to an array if needed."""
    made = colors_of(values, space, alpha=alpha)
    for key, value in vars(made).items():
        object.__setattr__(target, key, value)
    object.__setattr__(target, "__class__", type(made))


def promote(color: Color) -> VectorColor:
    """A plain colour as a colour array of shape ``()``, for maths against arrays."""
    return VectorColor.vector(np.array(color.coords(), dtype=float), color.a, canonical(color.space))


def as_vector(value: Any) -> VectorColor:
    """*value* as a colour array: colours and colour text are accepted, raw numeric arrays are not."""
    if isinstance(value, VectorColor):
        return value
    if isinstance(value, (Color, str)):
        return promote(as_color(value))
    if isinstance(value, np.ndarray) or (isinstance(value, (list, tuple)) and not _listed_colors(value)
                                         and np.ndim(value) != 1):
        raise TypeError("raw arrays are not colors; wrap them as svg.Color(array, space=\"srgb\")")
    made = colors_of(value)
    return made if isinstance(made, VectorColor) else promote(made)


class ScalarAlpha(float):
    """One alpha shared by every colour of an array; ``colors.alpha[mask] = 0.5`` spreads it into an array first."""

    owner: VectorColor

    def __new__(cls, value: float, owner: VectorColor) -> ScalarAlpha:
        made = super().__new__(cls, value)
        made.owner = owner
        return made

    def __setitem__(self, key: Any, value: Any) -> None:
        self.owner.full_alpha()[key] = value


class VectorColor(Color):
    """A :class:`Color` with a shape: channels ``(..., 3)`` in one colour space and alpha kept apart.

    Made by ``Color(values, space, alpha=)``; see :class:`Color` for the public description. The shape tools
    of :class:`VectorShapes` and the maths of :class:`VectorMaths` are copied in below, keeping the instance
    layout of :class:`Color` so a fresh ``Color`` can become an array.
    """

    _color: np.ndarray
    _alpha: float | np.ndarray | None
    _space: ColorSpaceName
    _owner: Any
    __hash__ = None  # type: ignore[assignment]
    __array_ufunc__ = None

    def __init__(self) -> None:
        raise TypeError("build colour arrays with Color(values, space, alpha=)")

    @classmethod
    def vector(cls, color: np.ndarray, alpha: Any, space: ColorSpaceName, owner: Any = None) -> VectorColor:
        """A colour array over *color*, kept as given (no copy), even of shape ``()``."""
        made = object.__new__(cls)
        if isinstance(alpha, np.ndarray) and owner is None and alpha.ndim <= 1 and 0 < alpha.size <= COMPACT_LIMIT:
            first = float(alpha.flat[0])
            alpha = first if (alpha == first).all() else alpha
        for key, value in (("_color", color), ("_alpha", alpha), ("_space", space), ("_owner", owner)):
            object.__setattr__(made, key, value)
        return made

    @classmethod
    def made(cls, color: np.ndarray, alpha: Any, space: ColorSpaceName) -> Color:
        """A colour array over *color*, or a plain :class:`Color` when it holds one colour with one alpha."""
        if isinstance(alpha, np.ndarray) and alpha.ndim == 0:
            alpha = float(alpha)
        if color.ndim == 1 and not isinstance(alpha, np.ndarray):
            return Color.from_space(space, tuple(float(v) for v in color), 1.0 if alpha is None else float(alpha))
        return cls.vector(color, alpha, space)

    @property
    def shape(self) -> tuple[int, ...]:  # type: ignore[override]
        return self._color.shape[:-1]

    @property
    def channels(self) -> np.ndarray:  # type: ignore[override]
        return self._color

    @property
    def alpha(self) -> Any:  # type: ignore[override]
        if isinstance(self._alpha, np.ndarray):
            return self._alpha if self._alpha.shape == self.shape else self.full_alpha()
        return None if self._alpha is None else ScalarAlpha(self._alpha, self)

    @alpha.setter
    def alpha(self, value: Any) -> None:
        self._set_alpha(None if value is None else checked_alpha(value, self.shape))

    def _set_alpha(self, alpha: Any) -> None:
        object.__setattr__(self, "_alpha", alpha)
        if self._owner is not None:
            self._owner._bind_alpha(alpha)

    def full_alpha(self) -> np.ndarray:
        """Alpha spread over :attr:`shape` as a writable array, stored so later writes reach the colours."""
        if not (isinstance(self._alpha, np.ndarray) and self._alpha.shape == self.shape):
            self._set_alpha(np.array(self._opacity()))
        return cast(np.ndarray, self._alpha)

    @property
    def has_alpha(self) -> bool:  # type: ignore[override]
        return self._alpha is not None

    @property
    def space(self) -> ColorSpaceName:  # type: ignore[override]
        return self._space

    def _opacity(self) -> np.ndarray:
        return np.broadcast_to(np.asarray(1.0 if self._alpha is None else self._alpha, dtype=float), self.shape)

    def _srgb(self) -> np.ndarray:
        return np.clip(convert_array(self._color, self._space, "srgb"), 0.0, 1.0)

    @property
    def rgb(self) -> np.ndarray:  # type: ignore[override]
        return self._srgb()

    @property
    def rgba(self) -> np.ndarray:  # type: ignore[override]
        return np.concatenate([self._srgb(), self._opacity()[..., None]], axis=-1)

    r = property(lambda self: self._srgb()[..., 0])  # type: ignore[assignment]
    g = property(lambda self: self._srgb()[..., 1])  # type: ignore[assignment]
    b = property(lambda self: self._srgb()[..., 2])  # type: ignore[assignment]
    a = property(lambda self: self._opacity())  # type: ignore[assignment]
    name = None
    icc = None
    source = None

    @property
    def opaque(self) -> Color:  # type: ignore[override]
        return VectorColor.made(self._color.copy(), None, self._space)

    @property
    def hex(self) -> np.ndarray:  # type: ignore[override]
        codes = np.round(self.rgba * CHANNEL_MAX).astype(int).reshape(-1, COLOR_CHANNELS + 1)
        texts = [f"#{r:02x}{g:02x}{b:02x}" + (f"{a:02x}" if a < CHANNEL_MAX else "") for r, g, b, a in codes]
        return np.array(texts, dtype=object).reshape(self.shape)

    def with_alpha(self, alpha: Any) -> Color:  # type: ignore[override]
        return VectorColor.made(self._color.copy(), checked_alpha(alpha, self.shape), self._space)

    def coords(self, space: ColorSpaceName | None = None) -> np.ndarray:  # type: ignore[override]
        return convert_array(self._color, self._space, space or self._space)

    def to(self, space: ColorSpaceName) -> Color:  # type: ignore[override]
        name = canonical(space)
        return VectorColor.made(convert_array(self._color, self._space, name), self._alpha, name)

    def lighten(self, amount: Any) -> Color:  # type: ignore[override]
        srgb = convert_array(self._color, self._space, "srgb")
        return VectorColor.made(lighten_array(srgb, np.asarray(amount, dtype=float)), self._alpha, "srgb")

    def darken(self, amount: Any) -> Color:  # type: ignore[override]
        return self.lighten(-np.asarray(amount, dtype=float))

    def mix(self, other: Any, weight: Any = 0.5, *, space: ColorSpaceName = "srgb",  # type: ignore[override]
            hue: Any = "shorter") -> Color:
        partner = as_vector(other)
        name = canonical(space)
        mixed, alpha, target = mix_arrays(self.coords(name), self._opacity(), partner.coords(name),
                                          partner._opacity(), np.asarray(weight, dtype=float), name, hue)
        target = canonical(target)
        kept = None
        if self.has_alpha or partner.has_alpha:
            kept = float(alpha) if np.ndim(alpha) == 0 else alpha
        if self._space == "srgb" and partner.space == "srgb":
            return VectorColor.made(np.clip(convert_array(mixed, target, "srgb"), 0.0, 1.0), kept, "srgb")
        return VectorColor.made(np.array(mixed), kept, target)

    def _each(self) -> Iterator[Color]:
        for index in np.ndindex(self.shape):
            yield cast(Color, self[index])

    def _channel_key(self, key: Any) -> bool:
        keys = key if isinstance(key, tuple) else (key,)
        if any(item is Ellipsis for item in keys):
            last = keys[-1]
            if last is Ellipsis:
                return False
            if isinstance(last, (int, np.integer)) and not -COLOR_CHANNELS <= last < COLOR_CHANNELS:
                raise IndexError(f"channel {last} is past the {COLOR_CHANNELS} channels of {self._space}; "
                                 "alpha is colors.alpha")
            return True
        used = sum(0 if item is None else np.ndim(item) if np.asarray(item).dtype == bool else 1 for item in keys)
        return used > len(self.shape)

    def _channel(self, name: str) -> int:
        return SPACE_INFO[self._space].channel(name)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str) and key == "alpha":
            return self.alpha
        if isinstance(key, str):
            return self._color[..., self._channel(key)]
        if self._channel_key(key):
            return self._color[key]
        values = self._color[key]
        alpha = self._alpha
        if isinstance(alpha, np.ndarray):
            alpha = np.array(np.broadcast_to(alpha, self.shape)[key])
        return VectorColor.made(values, alpha, self._space)

    def __setitem__(self, key: Any, value: Any) -> None:
        if isinstance(key, str) and key == "alpha":
            self.alpha = value
            return
        if isinstance(key, str):
            self._color[..., self._channel(key)] = value
            return
        if self._channel_key(key):
            self._color[key] = value
            return
        given = as_vector(value)
        self._color[key] = convert_array(given.channels, given.space, self._space)
        if given._alpha is None and self._alpha is None:
            return
        if not isinstance(given._alpha, np.ndarray) and not isinstance(self._alpha, np.ndarray):
            if (1.0 if given._alpha is None else given._alpha) == (1.0 if self._alpha is None else self._alpha):
                return
        self.full_alpha()[key] = given._opacity()

    def __len__(self) -> int:
        if not self.shape:
            raise TypeError("len() of a colour array of shape ()")
        return self.shape[0]

    def __iter__(self) -> Iterator[Any]:  # type: ignore[override]
        for index in range(len(self)):
            yield self[index]

    def __array__(self, dtype: DTypeLike | None = None, copy: object = None) -> np.ndarray:
        data = self._color if self._alpha is None else np.concatenate([self._color, self._opacity()[..., None]], -1)
        return np.array(data, dtype=dtype)

    def __eq__(self, other: object) -> Any:  # type: ignore[override]
        try:
            partner = as_vector(other)
        except (TypeError, ValueError):
            return NotImplemented
        return np.isclose(self.rgba, partner.rgba).all(axis=-1)

    def __ne__(self, other: object) -> Any:  # type: ignore[override]
        equal = self.__eq__(other)
        return equal if equal is NotImplemented else ~equal

    def __repr__(self) -> str:
        return f"Color(shape={self.shape}, space={self._space!r}, alpha={self.has_alpha})"

    __str__ = __repr__

    def __svgwriter__(self) -> Any:
        raise TypeError(f"a colour array of shape {self.shape} has no single swatch; index one colour first")


def _per_color(name: str) -> Callable[..., Any]:
    def method(self: VectorColor, *args: Any, **kwargs: Any) -> Any:
        found = [getattr(color, name)(*args, **kwargs) for color in self._each()]
        if found and isinstance(found[0], Color):
            channels = np.array([color.coords(self._space) for color in found]).reshape(self._color.shape)
            alphas = np.array([color.a for color in found]).reshape(self.shape)
            kept = None if self._alpha is None and (alphas == 1).all() else alphas
            return VectorColor.made(channels, kept, self._space)
        return np.array(found).reshape(self.shape + np.shape(found[0]) if found else self.shape)

    method.__name__ = name
    method.__doc__ = f"Colour by colour, as :meth:`Color.{name}`."
    return method


def _per_property(name: str) -> property:
    def read(self: VectorColor) -> np.ndarray:
        found = [getattr(color, name) for color in self._each()]
        return np.array(found).reshape(self.shape + np.shape(found[0]) if found else self.shape)

    return property(read, doc=f"Colour by colour, as :attr:`Color.{name}`.")


def _scalar_only(name: str) -> Callable[..., Any]:
    def method(self: VectorColor, *args: Any, **kwargs: Any) -> Any:
        raise TypeError(f"Color.{name.strip('_')} needs a single colour, not a colour array of shape {self.shape}; "
                        "index one colour first")

    method.__name__ = name
    return method


for _mixin in (VectorShapes, VectorMaths):
    for _name, _value in vars(_mixin).items():
        if _name not in ("__module__", "__doc__", "__slots__", "__qualname__", "__firstlineno__", "__static_attributes__"):
            setattr(VectorColor, _name, _value)
for _name in (*PER_COLOR, *PER_NUMBER):
    setattr(VectorColor, _name, _per_color(_name))
for _name in PER_PROPERTY:
    setattr(VectorColor, _name, _per_property(_name))
for _name in SCALAR_ONLY:
    setattr(VectorColor, _name, _scalar_only(_name))


def bound_colors(channels: np.ndarray, alpha: Any, space: ColorSpaceName, owner: Any) -> Color:
    """Colours viewing *channels* in place, writing alpha changes back to *owner* (an image's pixels)."""
    return VectorColor.vector(channels, alpha, space, owner=owner)
