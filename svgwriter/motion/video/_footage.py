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

from ..._internal._keywords import FFMPEG_DECODER, FFMPEG_ENCODER, renamed_keywords
from ..._internal._messages import count
from ._backends import VideoBackend
from ._constants import FOOTAGE_EMBED_LIMIT, FOOTAGE_MEDIA_TYPES
from ._frames import to_frame
from ._sources import ArraySource, BackendSource, Source, rgba_stack
from ._write import write_frames

if TYPE_CHECKING:
    from ...model.elements.structure import Image
    from ...types import PathLike, VideoBackendLike
    from ._element import Video

__all__ = ["Footage"]


class Footage:
    """Video frames, read on demand: ``footage[i]`` is frame *i* as an :class:`~svgwriter.Image`.

    A file is described by its video backend the first time its size or length is needed, and frames are
    decoded only when asked for, so long videos cost nothing until used. Slices and :meth:`trim` are views
    that share the frames; nothing is copied or decoded.

    Parameters
    ----------
    path : str or os.PathLike
        A video file (mp4, webm, mov, gif, ... with ffmpeg or PyAV; mp4, m4v, mov and webm through the
        browser's WebCodecs).
    decoder : str or VideoBackend, optional
        The video backend that reads it, by name or configured
        (``svg.video.backends.ffmpeg.configure(executable=...)``). Defaults to None: the session setting
        (``svg.video.backends.use``), else the first of ffmpeg, PyAV and the page's WebCodecs that runs here
        and reads the extension, chosen on first use.

    Attributes
    ----------
    path : pathlib.Path or None
        The file, or None for footage made with :meth:`from_array`.

    Raises
    ------
    FileNotFoundError
        If there is no file at *path*.
    FFmpegNotFoundError
        On first use of a file's frames or size, when no backend here reads it (ffmpeg, PyAV or, in the
        browser, WebCodecs).
    FFmpegError
        If the file has no video stream ffmpeg can read.

    See Also
    --------
    svgwriter.Video : Places footage in a drawing.
    svgwriter.Document.to_video : Footage of an animated drawing.
    svgwriter.video.backends : The video backends, and the session setting.

    Notes
    -----
    ``doc.add(footage)`` adds a :class:`~svgwriter.Video` that plays it with the document;
    ``doc.video(footage, x, y, ...)`` places one with its size and playback switches.

    In the browser frames are decoded by the page asynchronously: ``footage = await footage.load_async()``
    decodes them all first, after which every frame reads at once.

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

    @renamed_keywords("Footage", FFMPEG_DECODER)
    def __init__(self, path: PathLike, *, decoder: VideoBackendLike | None = None) -> None:
        self.path: Path | None = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"no video file at {str(self.path)!r}")
        self._source: Source = BackendSource(self.path, decoder)
        self._indices: range | None = None
        self._decoder = decoder

    @classmethod
    def _view(cls, source: Source, indices: range | None, path: Path | None,
              decoder: VideoBackendLike | None) -> Footage:
        footage = cls.__new__(cls)
        footage.path, footage._source, footage._indices, footage._decoder = path, source, indices, decoder
        return footage

    @classmethod
    def _unprobed(cls, path: Path, decoder: VideoBackendLike | None) -> Footage:
        return cls._view(BackendSource(path, decoder), None, path, decoder)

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
            raise IndexError(f"the footage has {count(len(frames), 'frame')}, not frame {index}")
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
            return self._view(self._source, self._range[key], self.path, self._decoder)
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

    @renamed_keywords("Footage.save", FFMPEG_ENCODER)
    def save(self, path: PathLike, *, encoder: VideoBackendLike | None = None) -> Path:
        """Write the footage to *path*; the extension picks the format.

        A whole file saved under its own extension is copied as it is; anything else is decoded and
        encoded again.

        Parameters
        ----------
        path : str or os.PathLike
            ``.mp4``, ``.webm``, ``.mov``, ``.m4v``, ``.gif``, ``.apng``, anything else ffmpeg writes, or
            ``.png`` for numbered frames (``intro.png`` becomes ``intro_0000.png``, ...).
        encoder : str or VideoBackend, optional
            The video backend that writes it, by name or configured. Defaults to None: the backend the footage
            was opened with when that is a configured one writing the extension, else the session setting,
            else the first that runs here and writes it (GIF, APNG and PNG frames need nothing installed).

        Returns
        -------
        pathlib.Path
            The file written, or the ``%04d`` pattern of the numbered frames.

        Raises
        ------
        FFmpegNotFoundError
            When nothing here writes the extension (``.gif``, ``.apng`` and ``.png`` frames always work).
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
        if encoder is None and isinstance(self._decoder, VideoBackend):
            from ._backends import writing

            encoder = self._decoder if self._decoder.supports(writing(target.suffix)) else None
        return write_frames(lambda: (to_frame(index, index / self.fps, array) for index, array in enumerate(self._arrays())),
                            target, self.fps, encoder=encoder)

    async def load_async(self) -> Footage:
        """Decode every frame now, awaiting the decoder, and return the footage held in memory.

        In the browser the page's WebCodecs decodes asynchronously, so this is how footage is read there without
        JavaScript Promise Integration; elsewhere the frames are decoded on a worker thread. The footage keeps
        its file when it is the whole of it, so saving it under its own extension still copies the file.

        Returns
        -------
        Footage
            The same frames, at the same rate, read at once from now on.

        Examples
        --------
        >>> import asyncio
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> footage = svg.video.Footage.from_array(np.zeros((6, 2, 2)), fps=3)
        >>> len(asyncio.run(footage[::2].load_async()))
        3
        """
        frames = self._range
        if not frames:
            raise ValueError("the footage has no frames to load")
        if frames.step == 1:
            arrays = await self._source.frames_async(frames.start, len(frames))
        else:
            arrays = [array for index in frames for array in await self._source.frames_async(index, 1)]
        whole = self._whole_file()
        return self._view(ArraySource(np.stack(arrays), self.fps), None, self.path if whole else None,
                          self._decoder if whole else None)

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
