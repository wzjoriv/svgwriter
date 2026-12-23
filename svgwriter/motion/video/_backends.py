"""
Video backends: the ways video files are written and read, behind one interface.

Every backend writes frames into a file (:meth:`VideoBackend.write`), reads a file back as frames
(:meth:`VideoBackend.read`), or both. The one a call uses is its ``encoder=`` or ``decoder=``, else the session
setting (``svg.video.backends.use(...)``), else the first in ``ffmpeg``, ``pyav``, ``webcodecs``, ``builtin`` that
runs here and handles the file's suffix.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from ..._internal._platform._backends import BackendCatalog, Backends
from ..._internal._typing import Self
from ._constants import (
    ANY_SUFFIX,
    FFMPEG,
    VIDEO_BACKEND_KIND,
    VIDEO_BACKEND_ORDER,
    VIDEO_READ,
    VIDEO_WRITE,
    WEB_VIDEO_CONTAINERS,
)

if TYPE_CHECKING:
    from ._frames import Frame
    from ._sources import Source

__all__ = [
    "VIDEO_BACKENDS",
    "VideoBackend",
    "VideoBackends",
    "backends",
    "decoder_for",
    "encoder_for",
    "encoder_waits",
    "reading",
    "writing",
]


def writing(suffix: str) -> str:
    """The need of writing a file with *suffix*, as backends are asked for it.

    Examples
    --------
    >>> from svgwriter.motion.video._backends import writing
    >>> writing(".MP4")
    'write .mp4'
    """
    return f"{VIDEO_WRITE} {suffix.lower()}"


def reading(suffix: str) -> str:
    """The need of reading a file with *suffix*.

    Examples
    --------
    >>> from svgwriter.motion.video._backends import reading
    >>> reading(".webm")
    'read .webm'
    """
    return f"{VIDEO_READ} {suffix.lower()}"


class VideoBackend:
    """A way to write and read video files: the base class of every ``svg.registry.video_backend`` entry.

    A backend says what it handles with class attributes, and does it with :meth:`write` and :meth:`read`.
    Settings are dataclass fields, so :meth:`configure` makes a copy with other settings
    (``svg.video.backends.ffmpeg.configure(executable="/opt/ffmpeg/bin/ffmpeg")``) that ``encoder=``,
    ``decoder=`` and :meth:`~svgwriter._internal._platform._backends.BackendCatalog.use` take like a name.

    Attributes
    ----------
    name : str
        The registered name (``"ffmpeg"``).
    title : str
        The name messages use.
    writes : frozenset of str
        The file suffixes :meth:`write` makes (``".mp4"``); ``"*"`` for any.
    reads : frozenset of str
        The file suffixes :meth:`read` takes; ``"*"`` for any.
    waits : bool
        Whether writing awaits something outside Python (the page's encoder): such a backend implements
        :meth:`write_async`, and synchronous saving waits on it.

    See Also
    --------
    svgwriter.video.backends : The backends by name, and the session setting.

    Examples
    --------
    >>> import pathlib, tempfile
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> class Counter(svg.video.VideoBackend):
    ...     name, title, writes = "counter", "a frame counter", frozenset({".count"})
    ...     def write(self, frames, path, fps):
    ...         path.write_text(str(sum(1 for _ in frames)))
    ...         return path
    >>> footage = svg.video.Footage.from_array(np.zeros((3, 2, 2)), fps=3)
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     footage.save(pathlib.Path(folder) / "clip.count", encoder=Counter()).read_text()
    '3'

    Registered, it is chosen by name, and automatically for the suffixes no earlier backend writes:

    >>> _ = svg.registry.video_backend(Counter())
    >>> svg.video.backends.counter.title
    'a frame counter'
    >>> _ = svg.registry.video_backend.unregister("counter")
    """

    name: str = ""
    title: str = ""
    writes: frozenset[str] = frozenset()
    reads: frozenset[str] = frozenset()
    waits: bool = False

    def usable(self, need: str | None = None) -> bool:
        """Whether it can run here (for *need*, when given); automatic selection skips it otherwise.

        Returns
        -------
        bool
            True for a backend that needs nothing outside Python.
        """
        return True

    def supports(self, need: str) -> bool:
        """Whether it handles *need*: ``"write .mp4"`` or ``"read .webm"``, by :attr:`writes` and :attr:`reads`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.video.backends.builtin.supports("write .gif"), svg.video.backends.builtin.supports("write .mp4")
        (True, False)
        """
        return self.names(need) or ANY_SUFFIX in self._table(need)

    def names(self, need: str) -> bool:
        """Whether :attr:`writes` or :attr:`reads` names the suffix of *need* itself, rather than taking any.

        Automatic selection asks the backends naming a suffix before those taking any, so a backend registered
        for a suffix of its own is used for it.
        """
        return need.partition(" ")[2] in self._table(need)

    def _table(self, need: str) -> frozenset[str]:
        verb = need.partition(" ")[0]
        return self.writes if verb == VIDEO_WRITE else self.reads if verb == VIDEO_READ else frozenset()

    def check(self, need: str) -> None:
        """Raise, before anything is drawn or read, when *need* cannot be done here.

        Raises
        ------
        RuntimeError
            By default, when :meth:`usable` says it cannot run here.
        """
        if not self.usable(need):
            raise RuntimeError(f"the {self.name!r} video backend ({self.title}) cannot {need} here")

    def write(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        """Encode *frames* into *path* at *fps* frames a second.

        Parameters
        ----------
        frames : iterable of Frame
            The frames, all of one size; drawn one at a time as they are taken.
        path : pathlib.Path
            The file; its suffix is one of :attr:`writes`. A ``.png`` path writes numbered frames.
        fps : float
            Frames per second.

        Returns
        -------
        pathlib.Path
            The file written, or the ``%04d`` pattern of numbered frames.
        """
        raise NotImplementedError(f"the {self.name!r} video backend does not write video")

    async def write_async(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        """:meth:`write`, awaiting what the backend waits on; by default the same as :meth:`write`."""
        return self.write(frames, path, fps)

    def read(self, path: Path) -> Source:
        """The frames of the video file *path*, decoded on demand.

        Returns
        -------
        Source
            Width, height, frame rate and count, read on first use, and frames by index or as a stream.
        """
        raise NotImplementedError(f"the {self.name!r} video backend does not read video")

    def configure(self, **settings: Any) -> Self:
        """A copy of this backend with other settings.

        Parameters
        ----------
        **settings
            The backend's settings by name (``executable=`` for ffmpeg).

        Returns
        -------
        VideoBackend
            The copy; register it or pass it as ``encoder=``, ``decoder=`` or to ``use()``.

        Raises
        ------
        TypeError
            If a setting is not one of the backend's.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.video.backends.ffmpeg.configure(executable="/opt/ffmpeg/bin/ffmpeg").executable
        '/opt/ffmpeg/bin/ffmpeg'
        """
        known = [field.name for field in dataclasses.fields(self)] if dataclasses.is_dataclass(self) else []
        unknown = [name for name in settings if name not in known]
        if unknown:
            listing = f"its settings are {', '.join(known)}" if known else "it has no settings"
            raise TypeError(f"the {self.name!r} video backend has no setting {unknown[0]!r}; {listing}")
        return dataclasses.replace(self, **settings) if settings else self  # type: ignore[type-var]


def _builtin_backends() -> None:
    from ._ffmpeg import FFmpegVideo
    from ._pyav import PyAVVideo
    from ._webcodecs import WebCodecsVideo
    from ._write import BuiltinVideo

    for backend in (FFmpegVideo(), PyAVVideo(), WebCodecsVideo(), BuiltinVideo()):
        VIDEO_BACKENDS.register(backend)


class VideoBackends(Backends[VideoBackend]):
    """The video backends: needs are ``"write <suffix>"`` and ``"read <suffix>"``; nothing found names ffmpeg."""

    def runs(self, backend: VideoBackend, need: str | None) -> bool:
        return backend.usable(need) and (need is None or backend.supports(need))

    def candidates(self, need: str | None = None) -> Iterator[VideoBackend]:
        """The backends that may handle *need*, best first: those naming the suffix, then those taking any."""
        found = list(super().candidates(need))
        if need is None:
            return iter(found)
        return iter(sorted(found, key=lambda backend: not backend.names(need)))

    def none_for(self, need: str | None) -> Exception:
        from ..._internal._platform import in_browser, missing
        from ...errors import FFmpegNotFoundError

        verb, _, suffix = (need or VIDEO_WRITE).partition(" ")
        if verb == VIDEO_READ:
            if in_browser():
                return FFmpegNotFoundError(
                    f"reading {suffix} video in the browser needs WebCodecs (VideoDecoder), which this page does not "
                    "have, or a video backend registered with svg.registry.video_backend")
            return missing(FFMPEG, f"{FFMPEG!r} was not found. Reading {suffix} video", FFmpegNotFoundError)
        error = missing(FFMPEG, f"{FFMPEG!r} was not found. Nothing was rendered. Video export", FFmpegNotFoundError)
        if in_browser() and suffix in WEB_VIDEO_CONTAINERS:
            return FFmpegNotFoundError(
                f"{suffix} video in the browser needs WebCodecs (VideoEncoder), which this page does not have; "
                f"{error}. GIF, APNG and numbered PNG frames are written without either")
        return error


VIDEO_BACKENDS: Final = VideoBackends(VIDEO_BACKEND_KIND, _builtin_backends, capability="video",
                                      order=VIDEO_BACKEND_ORDER)
"""The video backend registry, ``svg.registry.video_backend``: ``svg.registry.video_backend(backend)`` adds one.

Examples
--------
>>> import svgwriter as svg
>>> svg.registry.video_backend.list()
['ffmpeg', 'pyav', 'webcodecs', 'builtin']
"""

backends: Final = BackendCatalog(VIDEO_BACKENDS)
"""The video backends by name (``svg.video.backends.ffmpeg``), and the session setting.

``svg.video.backends.use("pyav")`` makes every later save and read use PyAV unless a call passes its own
``encoder=`` or ``decoder=``; ``with svg.video.backends.use(...):`` sets it for a block only, and
``use(None)`` chooses automatically again. ``svg.video.backends.order`` is the automatic order.

Examples
--------
>>> import svgwriter as svg
>>> svg.video.backends.order
['ffmpeg', 'pyav', 'webcodecs', 'builtin']
>>> with svg.video.backends.use("builtin"):
...     svg.video.backends.chosen
'builtin'
>>> svg.video.backends.chosen is None
True
"""


def encoder_for(path: Path, encoder: VideoBackend | str | None = None) -> VideoBackend:
    """The backend writing *path*: *encoder*, the session setting or the first that runs here; checked to work.

    Raises
    ------
    FFmpegNotFoundError
        Before anything is drawn, when no backend here writes the suffix (or ffmpeg was chosen and is missing).
    ValueError
        If the chosen backend does not write the suffix.

    Examples
    --------
    >>> from pathlib import Path
    >>> from svgwriter.motion.video._backends import encoder_for
    >>> encoder_for(Path("clip.gif"), "builtin").name
    'builtin'
    """
    need = writing(path.suffix)
    backend = VIDEO_BACKENDS.resolve(encoder, need=need)
    backend.check(need)
    return backend


def decoder_for(path: Path, decoder: VideoBackend | str | None = None) -> VideoBackend:
    """The backend reading *path*: *decoder*, the session setting or the first that runs here; checked to work.

    Raises
    ------
    FFmpegNotFoundError
        When no backend here reads the suffix (or ffmpeg was chosen and is missing).
    ValueError
        If the chosen backend does not read the suffix.

    Examples
    --------
    >>> from pathlib import Path
    >>> from svgwriter.motion.video._backends import decoder_for
    >>> decoder_for(Path("clip.gif"), "builtin")
    Traceback (most recent call last):
    ...
    ValueError: the 'builtin' video backend (the built-in writers) cannot read .gif; 'ffmpeg' or 'pyav' can
    """
    need = reading(path.suffix)
    backend = VIDEO_BACKENDS.resolve(decoder, need=need)
    backend.check(need)
    return backend


def encoder_waits(suffix: str, encoder: VideoBackend | str | None = None) -> bool:
    """Whether writing *suffix* goes through a backend that awaits something outside Python (the page's encoder).

    False when no backend can write it: saving then raises the reason.

    Examples
    --------
    >>> from svgwriter.motion.video._backends import encoder_waits
    >>> encoder_waits(".gif")
    False
    """
    from ...errors import FFmpegNotFoundError

    try:
        return VIDEO_BACKENDS.resolve(encoder, need=writing(suffix)).waits
    except (FFmpegNotFoundError, ValueError):
        return False

