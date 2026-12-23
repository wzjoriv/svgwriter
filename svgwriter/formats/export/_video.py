"""
Video files: the document's SMIL animation rendered frame by frame and encoded through ffmpeg, or in the browser
through the page's WebCodecs encoder.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._format import Format

if TYPE_CHECKING:
    from ...document import Document
    from ...types import Renderer

__all__ = ["VideoFormat"]


class VideoFormat(Format, name="video", extensions=(".mp4", ".webm", ".mov", ".m4v"), animated=True, timed=True,
                  extension_options={".mp4": {"container": "mp4"}, ".webm": {"container": "webm"},
                                     ".mov": {"container": "mov"}, ".m4v": {"container": "m4v"}}):
    """Video (MP4, WebM, MOV): the SMIL animation, rendered frame by frame through ffmpeg or WebCodecs."""

    def write(self, document: Document, *, container: str = "mp4", fps: float | None = None,
              duration: float | None = None, renderer: Renderer | str = "raster", ffmpeg: str | None = None,
              cache: bool = True) -> bytes:
        """Video (MP4, WebM, MOV): the SMIL animation, rendered frame by frame through ffmpeg or WebCodecs.

        In the browser, where ffmpeg cannot run, the page's WebCodecs encoder makes the video; ``await
        doc.save_async(path)`` waits for it, and so does ``doc.save(path)`` under JavaScript Promise Integration.

        Parameters
        ----------
        document : Document
            The animated drawing.
        container : str, optional
            ``"mp4"``, ``"webm"``, ``"mov"`` or ``"m4v"``; set by the file extension. Defaults to ``"mp4"``.
        fps, duration, renderer, ffmpeg, cache
            As for :meth:`Document.to_video <svgwriter.Document.to_video>`.

        Returns
        -------
        bytes
            The encoded video.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(40, 40)
        >>> _ = doc.circle(20, 20, 8).animate.fade_in(duration=1)
        >>> doc.save("fade.webm", fps=12)  # doctest: +SKIP
        PosixPath('fade.webm')
        """
        from ...motion.video import DEFAULT_FPS

        footage = document.to_video(fps=fps or DEFAULT_FPS, duration=duration, renderer=renderer, format=container,
                                    ffmpeg=ffmpeg, cache=cache)
        assert footage.path is not None
        return footage.path.read_bytes()
