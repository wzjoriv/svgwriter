"""
Video files: the document's SMIL animation rendered frame by frame and encoded by a video backend (ffmpeg, PyAV
or, in the browser, the page's WebCodecs encoder).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from ..._internal._keywords import FFMPEG_ENCODER, Rename
from .._constants import MP4_BOX, PRIORITY_BINARY, QUICKTIME_BRAND, STILL_BRANDS, VIDEO_IMPORTS, WEBM_MAGIC
from .._format import Format

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from ...document import Document
    from ...types import Renderer, VideoBackendLike

__all__ = ["VideoFormat"]


class VideoFormat(Format, name="video", mime="video/mp4", mimes=("video/webm", "video/quicktime", "video/x-m4v"), extensions=(".mp4", ".webm", ".mov", ".m4v"), animated=True, timed=True,
                  priority=PRIORITY_BINARY,
                  extension_options={".mp4": {"container": "mp4"}, ".webm": {"container": "webm"},
                                     ".mov": {"container": "mov"}, ".m4v": {"container": "m4v"}}):
    """Video (MP4, WebM, MOV): the SMIL animation, rendered frame by frame through a video backend."""

    renamed_options: ClassVar[Mapping[str, Rename]] = FFMPEG_ENCODER

    def write(self, document: Document, *, container: str = "mp4", fps: float | None = None,
              duration: float | None = None, renderer: Renderer | str = "raster",
              encoder: VideoBackendLike | None = None, cache: bool = True) -> bytes:
        """Video (MP4, WebM, MOV): the SMIL animation, rendered frame by frame through a video backend.

        The first of ``svg.video.backends.order`` that can write the container encodes it, unless *encoder*
        or ``svg.video.backends.use`` picks one. In the browser, where ffmpeg cannot run, the page's WebCodecs
        encoder makes the video; ``await doc.save_async(path)`` waits for it, and so does ``doc.save(path)``
        under JavaScript Promise Integration.

        Parameters
        ----------
        document : Document
            The animated drawing.
        container : str, optional
            ``"mp4"``, ``"webm"``, ``"mov"`` or ``"m4v"``; set by the file extension. Defaults to ``"mp4"``.
        fps, duration, renderer, encoder, cache
            As for :meth:`Document.to_video <svgwriter.Document.to_video>`.

        Returns
        -------
        bytes
            The encoded video.

        Raises
        ------
        TypeError
            For the ``ffmpeg=`` option of earlier versions; the message spells the ``encoder=`` form.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(40, 40)
        >>> _ = doc.circle(20, 20, 8).animate.fade_in(duration=1)
        >>> doc.save("fade.webm", fps=12, encoder="ffmpeg")  # doctest: +SKIP
        PosixPath('fade.webm')
        >>> try:
        ...     doc.export("mp4", ffmpeg="/opt/ffmpeg")
        ... except TypeError as error:
        ...     print(error)
        video(ffmpeg='/opt/ffmpeg') is now encoder=svg.video.backends.ffmpeg.configure(executable='/opt/ffmpeg')
        """
        from ...motion.video import DEFAULT_FPS

        footage = document.to_video(fps=fps or DEFAULT_FPS, duration=duration, renderer=renderer, format=container,
                                    encoder=encoder, cache=cache)
        assert footage.path is not None
        return footage.path.read_bytes()

    def open(self, path: Path, *, start: float = 0.0, autoplay: bool = True, loop: bool = False,
             muted: bool = True) -> Document:
        """A video file as a document of its frame size holding it as one :class:`~svgwriter.Video`.

        The video plays from the file, so a saved SVG or HTML page links it and stills show its poster.

        Parameters
        ----------
        path : pathlib.Path
            The video file; reading its frames needs a video backend (ffmpeg or PyAV).
        start : float, optional
            Seconds into the footage when the document begins. Defaults to 0.0.
        autoplay, loop, muted : bool, optional
            As for :class:`~svgwriter.Video`. Default to True, False and True.

        Returns
        -------
        Document
            The document.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document.open("talk.mp4")  # doctest: +SKIP
        >>> doc.root[0].footage.duration  # doctest: +SKIP
        12.5
        """
        from ..._internal._codecs._raster_info import RasterInfo
        from ...motion.video import Footage, Video
        from ._raster import page_document

        footage = Footage(path)
        document = page_document(footage.width, footage.height, RasterInfo(None, None, None))
        document.add(Video(footage, 0, 0, start=start, autoplay=autoplay, loop=loop, muted=muted))
        return document

    def read(self, data: bytes, *, start: float = 0.0, autoplay: bool = True, loop: bool = False,
             muted: bool = True) -> Document:
        """Video bytes as :meth:`open` reads a file: kept in svgwriter's cache by content, then opened from there."""
        import hashlib

        from ..._internal._platform import cache_dir

        folder = cache_dir() / VIDEO_IMPORTS
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{hashlib.blake2b(data, digest_size=16).hexdigest()}{_suffix(data)}"
        if not target.exists():
            target.write_bytes(data)
        return self.open(target, start=start, autoplay=autoplay, loop=loop, muted=muted)

    def recognizes(self, data: bytes) -> bool:
        """An MP4 or QuickTime ``ftyp`` box with a video brand, or the EBML header of a WebM file."""
        return _suffix(data) != ""


def _suffix(data: bytes) -> str:
    """The file extension of video *data*: ``.webm``, ``.mov`` or ``.mp4``; empty when it is not video."""
    if data[:4] == WEBM_MAGIC:
        return ".webm"
    if data[4:8] == MP4_BOX and data[8:12] not in STILL_BRANDS:
        return ".mov" if data[8:12] == QUICKTIME_BRAND else ".mp4"
    return ""
