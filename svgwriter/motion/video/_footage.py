"""
Footage: frames from a video file or an array, read lazily, cut into views and saved.
"""

from __future__ import annotations

import base64
import math
import shutil
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, overload

import numpy as np

from ._constants import FOOTAGE_EMBED_LIMIT, FOOTAGE_MEDIA_TYPES
from ._frames import to_frame
from ._sources import ArraySource, FileSource, Source, rgba_stack
from ._write import write_frames

if TYPE_CHECKING:
    from ...model.elements.structure import Image
    from ...types import PathLike
    from ._element import Video

__all__ = ["Footage"]


class Footage:
    """Video frames, read on demand: ``footage[i]`` is frame *i* as an :class:`~svgwriter.Image`.

    A file is described by ffmpeg the first time its size or length is needed, and frames are decoded
    only when asked for, so long videos cost nothing until used. Slices and :meth:`trim` are views
    that share the frames; nothing is copied or decoded.

    Parameters
    ----------
    path : str or os.PathLike
        Any video ffmpeg can read (mp4, webm, mov, gif, ...).
    ffmpeg : str, optional
        The ffmpeg executable. Defaults to None (``SVGWRITER_FFMPEG``, else ``ffmpeg`` on ``PATH``).

    Attributes
    ----------
    path : pathlib.Path or None
        The file, or None for footage made with :meth:`from_array`.

    Raises
    ------
    FileNotFoundError
        If there is no file at *path*.
    FFmpegNotFoundError
        On first use of a file's frames or size, when ffmpeg is not installed.
    FFmpegError
        If the file has no video stream ffmpeg can read.

    See Also
    --------
    svgwriter.Video : Places footage in a drawing.
    svgwriter.Document.to_video : Footage of an animated drawing.

    Notes
    -----
    ``doc.add(footage)`` adds a :class:`~svgwriter.Video` that plays it with the document;
    ``doc.video(footage, x, y, ...)`` places one with its size and playback switches.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> ramp = svg.video.Footage.from_array(np.linspace(0, 1, 10)[:, None, None] * np.ones((10, 4, 6)), fps=5)
    >>> len(ramp), ramp.duration, ramp[2].shape
    (10, 2.0, (4, 6))
    >>> later = ramp.trim(1.0, 2.0)
    >>> len(later), bool(later[0].to_array(alpha=True)[0, 0, 0] == ramp[5].to_array(alpha=True)[0, 0, 0])
    (5, True)
    >>> len(ramp[::2])
    5
    >>> clip = svg.video.Footage("talk.mp4")  # doctest: +SKIP
    """

    def __init__(self, path: PathLike, *, ffmpeg: str | None = None) -> None:
        self.path: Path | None = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"no video file at {str(self.path)!r}")
        self._source: Source = FileSource(self.path, ffmpeg)
        self._indices: range | None = None
        self._ffmpeg = ffmpeg

    @classmethod
    def _view(cls, source: Source, indices: range | None, path: Path | None, ffmpeg: str | None) -> Footage:
        footage = cls.__new__(cls)
        footage.path, footage._source, footage._indices, footage._ffmpeg = path, source, indices, ffmpeg
        return footage

    @classmethod
    def _unprobed(cls, path: Path, ffmpeg: str | None) -> Footage:
        return cls._view(FileSource(path, ffmpeg), None, path, ffmpeg)

    @classmethod
    def from_array(cls, frames: np.ndarray | Sequence[Any], *, fps: float) -> Footage:
        """Footage held in memory.

        Parameters
        ----------
        frames : numpy.ndarray or sequence
            A ``(count, height, width)``, ``(count, height, width, 3)`` or ``(count, height, width, 4)``
            array, or a sequence of frame arrays, :class:`~svgwriter.Image` or
            :class:`~svgwriter.Pixels`; floats are read in ``0..1``.
        fps : float
            Frames per second.

        Returns
        -------
        Footage
            Footage without a file; :meth:`save` encodes it.

        Raises
        ------
        ValueError
            If there are no frames, their sizes differ, or *fps* is not positive.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.video.Footage.from_array(np.zeros((3, 4, 6, 3)), fps=30)
        Footage(<array>, 6x4, 30 fps, 3 frames)
        """
        return cls._view(ArraySource(rgba_stack(frames), fps), None, None, None)

    @property
    def _range(self) -> range:
        return self._indices if self._indices is not None else range(self._source.count)

    @property
    def width(self) -> int:
        """Frame width in pixels."""
        return self._source.width

    @property
    def height(self) -> int:
        """Frame height in pixels."""
        return self._source.height

    @property
    def fps(self) -> float:
        """Frames per second (of the source; a stepped slice keeps it)."""
        return self._source.fps

    @property
    def duration(self) -> float:
        """Length in seconds: the frame count over :attr:`fps`."""
        return len(self) / self.fps

    def __len__(self) -> int:
        return len(self._range)

    def _array(self, index: int) -> np.ndarray:
        frames = self._range
        if not -len(frames) <= index < len(frames):
            raise IndexError(f"the footage has {len(frames)} frames, not frame {index}")
        return self._source.frame(frames[index])

    def _arrays(self) -> Iterator[np.ndarray]:
        frames = self._range
        if not frames:
            return
        if frames.step == 1:
            yield from self._source.stream(frames.start, len(frames))
        elif frames.step > 1:
            stream = self._source.stream(frames.start, frames[-1] - frames.start + 1)
            for offset, array in enumerate(stream):
                if offset % frames.step == 0:
                    yield array
        else:
            for index in frames:
                yield self._source.frame(index)

    @overload
    def __getitem__(self, key: int) -> Image: ...

    @overload
    def __getitem__(self, key: slice) -> Footage: ...

    def __getitem__(self, key: int | slice) -> Image | Footage:
        """``footage[i]`` is frame *i* as an image; ``footage[a:b:step]`` is a view."""
        if isinstance(key, slice):
            return self._view(self._source, self._range[key], self.path, self._ffmpeg)
        from ...model.elements.structure import Image

        return Image(self._array(key))

    def __iter__(self) -> Iterator[Image]:
        """Every frame in order as an image, decoded in one stream."""
        from ...model.elements.structure import Image

        for array in self._arrays():
            yield Image(array)

    def trim(self, start: float, end: float | None = None) -> Footage:
        """The frames shown from *start* up to *end* seconds, as a view.

        Parameters
        ----------
        start : float
            Seconds from the start of this footage.
        end : float, optional
            Seconds from the start; past the end means the end. Defaults to None, the end.

        Returns
        -------
        Footage
            A view sharing these frames.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> footage = svg.video.Footage.from_array(np.zeros((30, 2, 2)), fps=10)
        >>> footage.trim(0.5, 1.5).duration, footage.trim(2.0).duration
        (1.0, 1.0)
        """
        first = max(math.ceil(round(start * self.fps, 6)), 0)
        last = len(self) if end is None else max(math.ceil(round(end * self.fps, 6)), first)
        return self[first:last]

    def frame(self, seconds: float) -> Image:
        """The frame shown at *seconds* as an image at pixel size; the last frame past the end.

        Parameters
        ----------
        seconds : float
            Time from the start of this footage.

        Returns
        -------
        Image
            The frame.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> footage = svg.video.Footage.from_array(np.arange(4)[:, None, None] / 3 * np.ones((4, 2, 2)), fps=2)
        >>> float(footage.frame(1.2).to_array(alpha=True)[0, 0, 0]), float(footage.frame(9).to_array(alpha=True)[0, 0, 0])
        (0.6666666865348816, 1.0)
        """
        from ...model.elements.structure import Image

        return Image(self._array_at(seconds))

    def _array_at(self, seconds: float) -> np.ndarray:
        return self._array(min(max(int(math.floor(round(seconds * self.fps, 6))), 0), len(self) - 1))

    @property
    def poster(self) -> Image:
        """The first frame as an image.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.video.Footage.from_array(np.zeros((2, 3, 5)), fps=1).poster.shape
        (3, 5)
        """
        return self[0]

    def _whole_file(self) -> bool:
        return self.path is not None and (self._indices is None or self._indices == range(self._source.count))

    def save(self, path: PathLike, *, ffmpeg: str | None = None) -> Path:
        """Write the footage to *path*; the extension picks the format.

        A whole file saved under its own extension is copied as it is; anything else is decoded and
        encoded again.

        Parameters
        ----------
        path : str or os.PathLike
            ``.mp4``, ``.webm``, ``.mov``, ``.m4v``, ``.gif``, ``.apng``, anything else ffmpeg writes, or
            ``.png`` for numbered frames (``intro.png`` becomes ``intro_0000.png``, ...).
        ffmpeg : str, optional
            The ffmpeg executable. Defaults to the one the footage was opened with.

        Returns
        -------
        pathlib.Path
            The file written, or the ``%04d`` pattern of the numbered frames.

        Raises
        ------
        FFmpegNotFoundError
            When encoding needs ffmpeg and it is missing (``.gif``, ``.apng`` and ``.png`` frames work without it).
        FFmpegError
            When ffmpeg fails.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> svg.video.Footage.from_array(np.zeros((4, 8, 8)), fps=4).save("dark.gif")  # doctest: +SKIP
        PosixPath('dark.gif')
        """
        target = Path(path)
        if self._whole_file() and self.path is not None and target.suffix.lower() == self.path.suffix.lower():
            if target.resolve() != self.path.resolve():
                shutil.copyfile(self.path, target)
            return target
        return write_frames(lambda: (to_frame(index, index / self.fps, array) for index, array in enumerate(self._arrays())),
                            target, self.fps, ffmpeg=ffmpeg or self._ffmpeg)

    def __svgwriter__(self) -> Video:
        """A :class:`~svgwriter.Video` playing this footage, for ``doc.add(footage)``."""
        from ._element import Video

        return Video(self)

    def _repr_svg_(self) -> str:
        from ...document import Document

        return Document.from_object(self.poster)._repr_svg_()

    def _repr_html_(self) -> str | None:
        """A playing ``<video>`` (or ``<img>`` for a GIF) when the footage is a whole, small enough file."""
        if not self._whole_file() or self.path is None:
            return None
        kind = FOOTAGE_MEDIA_TYPES.get(self.path.suffix.lower())
        if kind is None or not self.path.is_file() or self.path.stat().st_size > FOOTAGE_EMBED_LIMIT:
            return None
        data = base64.b64encode(self.path.read_bytes()).decode("ascii")
        source = f"data:{kind};base64,{data}"
        if kind.startswith("image/"):
            return f'<img src="{source}" alt="{self.path.name}"/>'
        return f'<video src="{source}" controls loop muted playsinline style="max-width:100%"></video>'

    def __repr__(self) -> str:
        where = repr(str(self.path)) if self.path is not None else "<array>"
        return f"Footage({where}, {self.width}x{self.height}, {self.fps:g} fps, {len(self)} frames)"
