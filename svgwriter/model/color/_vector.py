"""
The array side of :class:`~svgwriter.model.color.Color`: building colours with a shape, indexing, equality and the
numpy forms of ``to``, ``lighten`` and ``mix``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any, cast

from ..._internal._lazy import lazy_numpy
from ._array_blending import lighten_array, mix_arrays
from ._constants import COMPACT_LIMIT, EQUAL_DECIMALS, FLOAT32_TOLERANCE
from ._space import ColorSpace, css_space
from ._space_arrays import convert_array
from ._space_info import SPACE_INFO

if TYPE_CHECKING:
    import numpy as np

    from .color import Color
else:
    np = lazy_numpy(globals())

__all__ = ["ColorArrays", "as_vector", "bound_colors", "colors_of", "equal", "install", "lighten", "mix", "vector"]

PER_COLOR = ("saturate", "desaturate", "hue_shift", "complement", "grayscale", "invert", "readable", "tint",
             "shade", "posterize", "sepia", "gamma", "scale")
"""Color methods applied colour by colour on an array, giving a colour array of the same shape."""
KEEP_SPACE = frozenset(PER_COLOR) - {"readable"}
"""The colour-by-colour methods whose result an ink or profile colour brings back into its own space."""
PER_NUMBER = ("contrast", "delta", "delta_e2000")
"""Color methods applied colour by colour on an array, giving an array of numbers of the same shape."""
PER_PROPERTY = ("luminance", "is_dark", "is_light", "in_gamut", "hsl", "uint8")
"""Color properties read colour by colour on an array into an array of the leading shape (plus a channel axis)."""
SCALAR_ONLY = ("to_css", "svg_value")
"""Color methods that only make sense for one colour."""


def _color() -> type[Color]:
    from .color import Color

    return Color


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


def vector(channels: np.ndarray, alpha: Any, space: ColorSpace, owner: Any = None) -> Color:
    """Colours over *channels*, kept as given (no copy) unless they hold one colour with one alpha."""
    if isinstance(alpha, np.ndarray) and alpha.ndim == 0:
        alpha = float(alpha)
    if channels.ndim == 1:
        if not isinstance(alpha, np.ndarray):
            return _color()._single(channels, alpha, space)
        channels = np.array(np.broadcast_to(channels, alpha.shape + channels.shape))
    if isinstance(alpha, np.ndarray) and owner is None and alpha.ndim <= 1 and 0 < alpha.size <= COMPACT_LIMIT:
        first = float(alpha.flat[0])
        alpha = first if (alpha == first).all() else alpha
    return _color()._of(channels, alpha, space, owner)



def _listed_colors(values: object) -> bool:
    return isinstance(values, (list, tuple)) and any(isinstance(item, (_color(), str)) for item in values)


def _count_error(target: ColorSpace, given: str) -> ValueError:
    size = target.size
    if target.profile is not None:
        return ValueError(f"profile {str(target)!r} has {size} channels ({', '.join(target.channels)}), got {given}")
    return ValueError(f"{target} needs {size} channels ({size + 1} with alpha), got {given}")


def _by_name(values: dict[str, Any], target: ColorSpace) -> np.ndarray:
    channels = np.zeros(target.size)
    for name, value in values.items():
        if name.lower() == "alpha":
            raise ValueError("give alpha as alpha=, not as a channel")
        channels[SPACE_INFO[target].channel(name)] = float(value)
    return channels


def colors_of(values: Any, space: str | ColorSpace = "srgb", *, alpha: Any = None) -> Color:
    """The colour or colours in *values*: what ``Color(values, space, alpha=)`` builds."""
    from .color import as_color

    target = css_space(space)
    size = target.size
    embedded: Any = None
    if isinstance(values, str) or (isinstance(values, _color()) and not values.shape):
        single = as_color(values)
        if alpha is None:
            return single
        return vector(single._channels, checked_alpha(alpha, ()), single._space)
    if isinstance(values, _color()):
        channels, embedded = values._in(target), values._alpha
    elif isinstance(values, dict):
        channels = _by_name(values, target)
    elif _listed_colors(values):
        items = [as_color(item) for item in values]
        channels = np.array([item._values(target) for item in items], dtype=float)
        alphas = np.array([item.a for item in items], dtype=float)
        embedded = alphas if (alphas != 1.0).any() else None
    else:
        data = np.asarray(values)
        data = data.astype(np.float32 if data.dtype == np.float32 else np.float64)
        if data.ndim == 0:
            raise _count_error(target, "a single number")
        if data.shape[-1] not in (size, size + 1):
            raise _count_error(target, str(data.shape[-1]))
        channels = data[..., :size]
        embedded = data[..., size] if data.shape[-1] > size else None
    if not np.isfinite(channels).all():
        raise ValueError("colour channels must be finite")
    if alpha is not None:
        if embedded is not None and not (np.ndim(embedded) == 0 and embedded == 1):
            raise ValueError("alpha given twice: in the values and as alpha=")
        embedded = alpha
    if embedded is not None:
        embedded = checked_alpha(embedded, channels.shape[:-1])
    return vector(np.array(channels), embedded, target)


def as_vector(value: Any) -> Color:
    """*value* as colours of any shape: colours and colour text are accepted, raw numeric arrays are not."""
    from .color import as_color

    if isinstance(value, _color()):
        return value
    if isinstance(value, str):
        return as_color(value)
    if isinstance(value, np.ndarray) or (isinstance(value, (list, tuple)) and not _listed_colors(value)
                                         and np.ndim(value) != 1):
        raise TypeError("raw arrays are not colors; wrap them as svg.Color(array, space=\"srgb\")")
    return colors_of(value)


def lighten(colors: Color, amount: Any) -> Color:
    """The numpy form of :meth:`Color.lighten`."""
    srgb = colors._in("srgb")
    return vector(lighten_array(srgb, np.asarray(amount, dtype=float)), colors._alpha, css_space("srgb"))


def mix(colors: Color, other: Any, weight: Any, space: str, hue: Any) -> Color:
    """The numpy form of :meth:`Color.mix`."""
    partner = as_vector(other)
    name = css_space(space)
    mixed, alpha, target = mix_arrays(colors._in(name), colors._opacity(), partner._in(name), partner._opacity(),
                                      np.asarray(weight, dtype=float), name, hue)
    kept = None
    if colors.has_alpha or partner.has_alpha:
        kept = float(alpha) if np.ndim(alpha) == 0 else alpha
    if colors._space == "srgb" and partner._space == "srgb":
        srgb = css_space("srgb")
        return vector(np.clip(convert_array(mixed, css_space(target), srgb), 0.0, 1.0), kept, srgb)
    return vector(np.array(mixed), kept, css_space(target))


def equal(first: Color, other: Any) -> Any:
    """Colour by colour, whether *first* and *other* are the same space with the same channels and alpha."""
    partner = as_vector(other)
    shape = np.broadcast_shapes(first.shape, partner.shape)
    if first._space != partner._space:
        return np.zeros(shape, dtype=bool)
    if first._channels.dtype == partner._channels.dtype == np.float64:
        same = ((np.round(first._channels, EQUAL_DECIMALS) == np.round(partner._channels, EQUAL_DECIMALS)).all(-1)
                & (np.round(first._opacity(), EQUAL_DECIMALS) == np.round(partner._opacity(), EQUAL_DECIMALS)))
    else:
        same = ((np.abs(first._channels - partner._channels) <= FLOAT32_TOLERANCE).all(-1)
                & (np.abs(first._opacity() - partner._opacity()) <= FLOAT32_TOLERANCE))
    return np.broadcast_to(same, shape)


class ScalarAlpha(float):
    """One alpha shared by every colour of an array; ``colors.alpha[mask] = 0.5`` spreads it into an array first."""

    owner: Color

    def __new__(cls, value: float, owner: Color) -> ScalarAlpha:
        made = super().__new__(cls, value)
        made.owner = owner
        return made

    def __setitem__(self, key: Any, value: Any) -> None:
        self.owner.full_alpha()[key] = value


class ColorArrays:
    """Alpha storage, indexing and iteration of a :class:`Color`, numpy style over the leading axes."""

    __slots__ = ()

    _channels: np.ndarray
    _alpha: Any
    _space: ColorSpace
    _owner: Any

    @property
    def alpha(self) -> Any:
        """Opacity: the float :attr:`a` for one colour; for a colour array None (opaque), a float or an array
        that broadcasts against :attr:`shape`. Arrays take a new alpha by assignment.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Color.from_string("#ff000080").alpha, svg.Color([[1, 0, 0]] * 2).alpha
        (0.5019607843137255, None)
        """
        colors = cast("Color", self)
        if self._channels.ndim == 1:
            return colors.a
        if isinstance(self._alpha, np.ndarray):
            return self._alpha if self._alpha.shape == colors.shape else self.full_alpha()
        return None if self._alpha is None else ScalarAlpha(self._alpha, colors)

    @alpha.setter
    def alpha(self, value: Any) -> None:
        if self._channels.ndim == 1:
            raise TypeError("a single colour is immutable; use color.with_alpha(alpha)")
        self._set_alpha(None if value is None else checked_alpha(value, cast("Color", self).shape))

    def _set_alpha(self, alpha: Any) -> None:
        self._alpha = alpha
        if self._owner is not None:
            self._owner._bind_alpha(alpha)

    def full_alpha(self) -> np.ndarray:
        """Alpha spread over :attr:`shape` as a writable array, stored so later writes reach the colours."""
        colors = cast("Color", self)
        if not (isinstance(self._alpha, np.ndarray) and self._alpha.shape == colors.shape):
            self._set_alpha(np.array(colors._opacity()))
        return cast(np.ndarray, self._alpha)

    def _each(self) -> Iterator[Color]:
        colors = cast("Color", self)
        for index in np.ndindex(colors.shape):
            yield colors[index]

    def _channel_key(self, key: Any) -> bool:
        keys = key if isinstance(key, tuple) else (key,)
        if any(item is Ellipsis for item in keys):
            last = keys[-1]
            if last is Ellipsis:
                return False
            size = self._channels.shape[-1]
            if isinstance(last, (int, np.integer)) and not -size <= last < size:
                raise IndexError(f"channel {last} is past the {size} channels of {self._space}; "
                                 "alpha is colors.alpha")
            return True
        used = sum(0 if item is None else np.ndim(item) if np.asarray(item).dtype == bool else 1 for item in keys)
        return used > self._channels.ndim - 1

    def _channel(self, name: str) -> int:
        return SPACE_INFO[self._space].channel(name)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str) and key == "alpha":
            return self.alpha
        if isinstance(key, str):
            found = self._channels[..., self._channel(key)]
            return float(found) if found.ndim == 0 else found
        if self._channel_key(key):
            return self._channels[key]
        values = self._channels[key]
        alpha = self._alpha
        if isinstance(alpha, np.ndarray):
            alpha = np.array(np.broadcast_to(alpha, cast("Color", self).shape)[key])
        return vector(values, alpha, self._space)

    def __setitem__(self, key: Any, value: Any) -> None:
        if self._channels.ndim == 1:
            raise TypeError("a single colour is immutable; build a new one, e.g. with color.to() or arithmetic")
        if isinstance(key, str) and key == "alpha":
            self.alpha = value
            return
        if isinstance(key, str):
            self._channels[..., self._channel(key)] = value
            return
        if self._channel_key(key):
            self._channels[key] = value
            return
        given = as_vector(value)
        self._channels[key] = given._in(self._space)
        if given._alpha is None and self._alpha is None:
            return
        if not isinstance(given._alpha, np.ndarray) and not isinstance(self._alpha, np.ndarray):
            if (1.0 if given._alpha is None else given._alpha) == (1.0 if self._alpha is None else self._alpha):
                return
        self.full_alpha()[key] = given._opacity()

    def __len__(self) -> int:
        if self._channels.ndim == 1:
            raise TypeError("a single colour has no length; its channels are color.channels")
        return self._channels.shape[0]

    def __bool__(self) -> bool:
        return self._channels.ndim == 1 or len(self) > 0

    def __iter__(self) -> Iterator[Any]:
        if self._channels.ndim == 1:
            values = self._channels.tolist()
            return iter(values if self._alpha is None else [*values, self._alpha])
        return (self[index] for index in range(len(self)))

    def __array__(self, dtype: Any = None, copy: object = None) -> np.ndarray:
        colors = cast("Color", self)
        data = self._channels if self._alpha is None else np.concatenate(
            [self._channels, colors._opacity()[..., None]], -1)
        return np.array(data, dtype=dtype)


def _per_color(name: str, single: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(single)
    def method(self: Color, *args: Any, **kwargs: Any) -> Any:
        if self._channels.ndim == 1:
            found = single(self, *args, **kwargs)
            if self._space.device and name in KEEP_SPACE and found._space != self._space:
                return found.to(self._space)
            return found
        found = [single(color, *args, **kwargs) for color in self._each()]
        if found and isinstance(found[0], _color()):
            channels = np.array([color._values(self._space) for color in found]).reshape(self._channels.shape)
            alphas = np.array([color.a for color in found]).reshape(self.shape)
            kept = None if self._alpha is None and (alphas == 1).all() else alphas
            return vector(channels, kept, self._space)
        return np.array(found).reshape(self.shape + np.shape(found[0]) if found else self.shape)

    return method


def _per_property(single: property) -> property:
    read = cast(Callable[[Any], Any], single.fget)

    def get(self: Color) -> Any:
        if self._channels.ndim == 1:
            return read(self)
        found = [read(color) for color in self._each()]
        return np.array(found).reshape(self.shape + np.shape(found[0]) if found else self.shape)

    return property(get, doc=single.__doc__)


def _scalar_only(name: str, single: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(single)
    def method(self: Color, *args: Any, **kwargs: Any) -> Any:
        if self._channels.ndim != 1:
            raise TypeError(f"Color.{name} needs a single colour, not a colour array of shape {self.shape}; "
                            "index one colour first")
        return single(self, *args, **kwargs)

    return method


def install(cls: type[Color]) -> None:
    """Give *cls* the array forms of its single-colour methods: colour by colour, or refusing arrays."""
    for name in (*PER_COLOR, *PER_NUMBER):
        setattr(cls, name, _per_color(name, getattr(cls, name)))
    for name in PER_PROPERTY:
        setattr(cls, name, _per_property(getattr(cls, name)))
    for name in SCALAR_ONLY:
        setattr(cls, name, _scalar_only(name, getattr(cls, name)))


def bound_colors(channels: np.ndarray, alpha: Any, space: str, owner: Any) -> Color:
    """Colours viewing *channels* in place, writing alpha changes back to *owner* (an image's pixels)."""
    return _color()._of(channels, alpha, css_space(space), owner)
