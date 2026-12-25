"""
Frame data returned by renderers: PNG bytes or RGBA arrays.
"""

from __future__ import annotations

import math
import struct
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path as FilePath
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from ..._internal._backend import lazy_backend
from ..._internal._constants import DEFAULT_QUALITY
from ..._internal._magic import PNG_SIGNATURE
from ._constants import OPAQUE, PNG_SIZE_OFFSET, RGBA_CHANNELS, RGBA_DTYPE

if TYPE_CHECKING:
    import numpy as np
    import skia as sk

    from ...types import FrameData, PathLike
else:
    sk = lazy_backend(globals(), "video frames")

__all__ = ["Frame", "RGBAArray", "frame_rgba", "frame_times", "padded", "same_size", "to_frame"]


@runtime_checkable
class RGBAArray(Protocol):
    """An array of shape ``(height, width, 4)`` and dtype ``uint8``.

    NumPy arrays qualify, as does anything with ``shape`` and ``tobytes``.

    See Also
    --------
    Frame : What a renderer's output is wrapped into.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.motion.video import RGBAArray
    >>> isinstance(np.zeros((6, 8, 4), dtype="uint8"), RGBAArray)
    True
    """

    @property
    def shape(self) -> tuple[int, ...]: ...

    def tobytes(self) -> bytes: ...


@dataclass(frozen=True, slots=True)
class Frame:
    """One rendered frame, ready for the encoder.

    Parameters
    ----------
    index : int
        Position in the sequence, starting at 0.
    seconds : float
        Sample time in seconds.
    width : int
        Width in pixels.
    height : int
        Height in pixels.
    data : bytes
        Encoded PNG bytes, or raw RGBA bytes when `png` is False. Left out of the repr, which stays one
        line; a notebook shows the frame as its picture.
    png : bool
        Whether `data` is a PNG file rather than raw pixels.

    See Also
    --------
    to_frame : Build a frame from renderer output.

    Examples
    --------
    >>> from vecscript.motion.video import Frame
    >>> frame = Frame(0, 0.0, 2, 1, bytes(8), png=False)
    >>> frame.width * frame.height * 4 == len(frame.data)
    True
    >>> frame
    Frame(index=0, seconds=0.0, width=2, height=1, png=False)
    """

    index: int
    seconds: float
    width: int
    height: int
    data: bytes = field(repr=False)
    png: bool

    def export(self, format: str = "png", *, quality: int = DEFAULT_QUALITY) -> bytes:
        """The frame encoded as an image file.

        Parameters
        ----------
        format : {"png", "jpeg", "jpg", "webp"}, optional
            Image format, case-insensitive. Defaults to "png".
        quality : int, optional
            Compression quality for lossy formats, 0 to 100. Defaults to 90.

        Returns
        -------
        bytes
            The encoded file; a PNG frame is returned as it is.

        Raises
        ------
        ValueError
            If *format* is unknown.

        See Also
        --------
        save : Write the image to a file.

        Examples
        --------
        >>> from vecscript.motion.video import Frame
        >>> Frame(0, 0.0, 2, 1, bytes(8), png=False).export()[:4] == bytes.fromhex("89504e47")
        True
        """
        if self.png and format.lower() == "png":
            return self.data
        import numpy as np

        from ...ops import encode

        if self.png:
            image = sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy(self.data))
            pixels = image.toarray(colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kUnpremul_AlphaType)
        else:
            pixels = np.frombuffer(self.data, dtype=RGBA_DTYPE).reshape(self.height, self.width, RGBA_CHANNELS)
        return encode(pixels, format, quality=quality)

    def save(self, target: PathLike, *, format: str | None = None, quality: int = DEFAULT_QUALITY) -> FilePath:
        """Write the frame as an image file; the format follows *format* or the file extension.

        Parameters
        ----------
        target : str or os.PathLike
            Destination path, such as ``"frame.png"``.
        format : {"png", "jpeg", "jpg", "webp"}, optional
            Image format. Defaults to None, which follows the extension of *target*.
        quality : int, optional
            Compression quality for lossy formats, 0 to 100. Defaults to 90.

        Returns
        -------
        pathlib.Path
            The file written.

        Raises
        ------
        ValueError
            If the format is unknown.

        See Also
        --------
        export : The encoded bytes instead of a file.

        Examples
        --------
        >>> from vecscript.motion.video import Frame
        >>> Frame(0, 0.0, 2, 1, bytes(8), png=False).save("frame.png")  # doctest: +SKIP
        PosixPath('frame.png')
        """
        path = FilePath(target)
        path.write_bytes(self.export(format or path.suffix.lstrip(".") or "png", quality=quality))
        return path

    def _repr_png_(self) -> bytes:
        """Jupyter display: the frame's pixels as PNG."""
        return self.export()


def same_size(frames: Iterator[Frame], first: Frame) -> Iterator[Frame]:
    """*first*, then *frames*, each checked to match its kind (PNG or raw) and pixel size.

    Raises
    ------
    ValueError
        At the first frame that differs.

    Examples
    --------
    >>> from vecscript.motion.video import Frame
    >>> from vecscript.motion.video._frames import same_size
    >>> first = Frame(0, 0.0, 2, 1, bytes(8), png=False)
    >>> list(same_size(iter([Frame(1, 0.1, 1, 1, bytes(4), png=False)]), first))
    Traceback (most recent call last):
    ...
    ValueError: frame 1 is 1x1 RGBA; frame 0 was 2x1 RGBA
    """
    yield first
    for frame in frames:
        if (frame.png, frame.width, frame.height) != (first.png, first.width, first.height):
            raise ValueError(
                f"frame {frame.index} is {frame.width}x{frame.height}"
                f"{' PNG' if frame.png else ' RGBA'}; frame 0 was {first.width}x{first.height}"
                f"{' PNG' if first.png else ' RGBA'}"
            )
        yield frame


def frame_rgba(frame: Frame) -> np.ndarray:
    """The frame's pixels as ``(height, width, 4)`` straight uint8 RGBA, a PNG frame decoded as stored.

    Examples
    --------
    >>> from vecscript.motion.video import Frame
    >>> from vecscript.motion.video._frames import frame_rgba
    >>> frame_rgba(Frame(0, 0.0, 2, 1, bytes(range(8)), png=False))[0, 1].tolist()
    [4, 5, 6, 7]
    """
    import numpy as np

    if frame.png:
        from ..._internal._codecs._skia import skia_rgba

        return skia_rgba(frame.data, managed=False)
    return np.frombuffer(frame.data, RGBA_DTYPE).reshape(frame.height, frame.width, RGBA_CHANNELS)


def padded(rgba: np.ndarray, rows: int, columns: int) -> np.ndarray:
    """*rgba* grown to *rows* by *columns* with opaque black, as 4:2:0 video frames need even sides.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.motion.video._frames import padded
    >>> padded(np.zeros((3, 5, 4), np.uint8), 4, 6)[3, 5].tolist()
    [0, 0, 0, 255]
    """
    import numpy as np

    if rgba.shape[:2] == (rows, columns):
        return rgba
    grown = np.zeros((rows, columns, rgba.shape[2]), np.uint8)
    grown[..., 3] = OPAQUE
    grown[:rgba.shape[0], :rgba.shape[1]] = rgba
    return grown


def _png_size(data: bytes) -> tuple[int, int]:
    width, height = struct.unpack(">II", data[PNG_SIZE_OFFSET:PNG_SIZE_OFFSET + 8])
    return width, height


def to_frame(index: int, seconds: float, data: FrameData) -> Frame:
    """Check and wrap renderer output.

    Parameters
    ----------
    index : int
        Position of the frame in the sequence.
    seconds : float
        Sample time in seconds.
    data : bytes, bytearray, memoryview or RGBAArray
        PNG bytes or an ``(height, width, 4)`` uint8 array.

    Returns
    -------
    Frame
        The wrapped frame with its pixel size read from `data`.

    Raises
    ------
    TypeError
        If bytes are not a PNG, or `data` is of an unsupported type.
    ValueError
        If an array does not have shape ``(height, width, 4)`` and dtype uint8.

    See Also
    --------
    frame_times : The sample times passed as `seconds`.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.motion.video._frames import to_frame
    >>> frame = to_frame(0, 0.0, np.zeros((6, 8, 4), dtype="uint8"))
    >>> frame.width, frame.height, frame.png
    (8, 6, False)
    >>> to_frame(0, 0.0, b"abc")
    Traceback (most recent call last):
    ...
    TypeError: renderer returned bytes that are not a PNG; return PNG bytes or an RGBA array
    """
    if isinstance(data, (bytes, bytearray, memoryview)):
        raw = bytes(data)
        if not raw.startswith(PNG_SIGNATURE):
            raise TypeError("renderer returned bytes that are not a PNG; return PNG bytes or an RGBA array")
        width, height = _png_size(raw)
        return Frame(index, seconds, width, height, raw, True)
    if isinstance(data, RGBAArray):
        shape = tuple(data.shape)
        if len(shape) != 3 or shape[2] != RGBA_CHANNELS:
            raise ValueError(f"RGBA frames need shape (height, width, 4), got {shape}")
        dtype = getattr(data, "dtype", RGBA_DTYPE)
        if str(dtype) != RGBA_DTYPE:
            raise ValueError(f"RGBA frames need dtype uint8, got {dtype}")
        return Frame(index, seconds, int(shape[1]), int(shape[0]), data.tobytes(), False)
    raise TypeError(f"renderer returned {type(data).__name__}; expected PNG bytes or an RGBA array")


def frame_times(fps: float, duration: float) -> list[float]:
    """Sample times ``0, 1/fps, ...`` covering *duration* seconds.

    Parameters
    ----------
    fps : float
        Frames per second. Must be positive.
    duration : float
        Length in seconds. Must be positive.

    Returns
    -------
    list of float
        One time per frame; at least one.

    Raises
    ------
    ValueError
        If `fps` or `duration` is not positive.

    See Also
    --------
    frames : Renders a frame at each of these times.

    Examples
    --------
    >>> from vecscript.motion.video import frame_times
    >>> frame_times(4, 1)
    [0.0, 0.25, 0.5, 0.75]
    """
    if fps <= 0:
        raise ValueError(f"fps must be positive, got {fps}")
    if duration <= 0:
        raise ValueError(f"duration must be positive, got {duration}")
    count = max(1, math.ceil(round(fps * duration, 9)))
    return [index / fps for index in range(count)]
