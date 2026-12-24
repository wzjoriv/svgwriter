"""
Scene output: rendering a scene into video, and saving it as video, frames or a baked document.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..._internal._keywords import FFMPEG_ENCODER, renamed_keywords
from ._constants import BAKE_DOCUMENTS, SCENE_FORMAT, VIDEO_FORMATS
from ._rendering import render_video
from ._write import write_frames

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ...document import Document
    from ...types import PathLike, Renderer, VideoBackendLike
    from ._footage import Footage
    from ._frames import Frame

__all__ = ["SceneOutput"]


class SceneOutput:
    """:meth:`to_video` and :meth:`save`, mixed into :class:`~svgwriter.video.Scene`."""

    name: str
    fps: float
    duration: float | None

    if TYPE_CHECKING:
        @property
        def document(self) -> Document: ...

        def _advance(self, document: Document, seconds: float) -> None: ...

        def _renderer(self) -> Renderer | str: ...

        def bake(self, fps: float | None = None, *, duration: float | None = None) -> Document: ...

        def frames(self, *, fps: float | None = None, duration: float | None = None,
                   renderer: Renderer | str | None = None) -> Iterator[Frame]: ...

    @renamed_keywords("Scene.to_video", FFMPEG_ENCODER)
    def to_video(self, *, fps: float | None = None, duration: float | None = None,
                 renderer: Renderer | str | None = None, format: str = SCENE_FORMAT,
                 encoder: VideoBackendLike | None = None, cache: bool = True) -> Footage:
        """Render the scene frame by frame into a video, kept in the video cache.

        Parameters
        ----------
        fps : float, optional
            Overrides the class's ``fps``.
        duration : float, optional
            Overrides the class's ``duration``.
        renderer : callable or str, optional
            Overrides the class's ``renderer``.
        format : str, optional
            ``"mp4"``, ``"webm"``, ``"mov"``, ``"m4v"``, ``"gif"`` or ``"apng"``. Defaults to ``"mp4"``.
        encoder : str or VideoBackend, optional
            The video backend that writes it, by name or configured
            (``svg.video.backends.ffmpeg.configure(executable=...)``). Defaults to None: the session setting,
            else the first of ffmpeg, PyAV, the page's WebCodecs and the built-in writers that runs here.
        cache : bool, optional
            Keep the video in the cache, and reuse it when every frame would come out the same.
            Defaults to True.

        Returns
        -------
        Footage
            The video; ``.save(path)`` copies it out.

        Raises
        ------
        FFmpegNotFoundError
            Before rendering anything, when nothing here writes the format (GIF and APNG always work).
        FFmpegError
            When ffmpeg fails.
        ValueError
            If the format is not a video format, or no duration is set and the drawing has no SMIL
            animation.

        See Also
        --------
        save : Save in one step.
        svgwriter.video.clear_cache : Empty the cache.

        Notes
        -----
        The cache key is a hash of the drawing at every frame time (after :meth:`step` and the per-frame
        animations), the frame rate, the renderer's name and the svgwriter version. A custom renderer is
        known only by its name, so pass ``cache=False`` while changing one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Grow(svg.video.Scene):
        ...     width, height, duration = 40, 40, 1.0
        ...     def build(self, doc):
        ...         self.dot = doc.circle(20, 20, 4, fill="tomato")
        ...     def step(self, seconds):
        ...         self.dot.r = 4 + 12 * seconds
        >>> footage = Grow().to_video()  # doctest: +SKIP
        >>> footage.save("grow.mp4")  # doctest: +SKIP
        """
        return render_video(self.document, fps=fps or self.fps, duration=duration or self.duration or None,
                            renderer=renderer or self._renderer(), update=self._advance, format=format,
                            encoder=encoder, cache=cache)

    @renamed_keywords("Scene.save", FFMPEG_ENCODER)
    def save(self, path: PathLike | None = None, *, fps: float | None = None, duration: float | None = None,
             renderer: Renderer | str | None = None, encoder: VideoBackendLike | None = None) -> Path:
        """Render the scene into a video, or bake it into an animated SVG or PowerPoint deck.

        Parameters
        ----------
        path : str or path-like, optional
            Output file; the extension picks the format: ``.mp4``, ``.webm``, ``.mov``, ``.m4v``, ``.gif``
            and ``.apng`` go through :meth:`to_video` and its cache; ``.png`` writes numbered frames;
            ``.svg``, ``.svgz``, ``.html`` and ``.pptx`` save :meth:`bake`'s document, with no video backend;
            anything else is left to a backend that writes it (ffmpeg takes any). Defaults to ``<name>.mp4``
            in the current folder.
        fps : float, optional
            Overrides the class's ``fps`` (the sampling rate when baking).
        duration : float, optional
            Overrides the class's ``duration``.
        renderer : callable or str, optional
            Overrides the class's ``renderer``.
        encoder : str or VideoBackend, optional
            The video backend, as for :meth:`to_video`. Defaults to None: the session setting, else automatic.

        Returns
        -------
        pathlib.Path
            The written file, or the pattern of the numbered frames.

        Raises
        ------
        FFmpegNotFoundError
            Before rendering anything, when nothing here writes the extension (``.gif``, ``.apng`` and ``.png``
            frames always work, and in the browser video goes through the page's WebCodecs encoder).
        FFmpegError
            When ffmpeg fails.
        RuntimeError
            In the browser, before rendering anything, when encoding video would have to wait on the page and
            synchronous code cannot; :meth:`save_async` can.

        See Also
        --------
        save_async : The same without blocking, which the browser needs for video.
        to_video : The video as footage.
        frames : The frames without encoding.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Still(svg.video.Scene):
        ...     width, height, duration = 8, 6, 1.0
        >>> missing = svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg")
        >>> Still().save("still.mp4", encoder=missing)
        Traceback (most recent call last):
        ...
        svgwriter.errors.FFmpegNotFoundError: ...
        """
        target = Path(path) if path is not None else Path(f"{self.name}.{SCENE_FORMAT}")
        suffix = target.suffix.lower()
        if suffix in BAKE_DOCUMENTS:
            self.bake(fps, duration=duration).save(target)
            return target
        if suffix in VIDEO_FORMATS:
            return self.to_video(fps=fps, duration=duration, renderer=renderer, format=suffix,
                                 encoder=encoder).save(target)
        return write_frames(lambda: self.frames(fps=fps, duration=duration, renderer=renderer), target,
                            fps or self.fps, encoder=encoder)

    @renamed_keywords("Scene.save_async", FFMPEG_ENCODER)
    async def save_async(self, path: PathLike | None = None, *, fps: float | None = None,
                         duration: float | None = None, renderer: Renderer | str | None = None,
                         encoder: VideoBackendLike | None = None) -> Path:
        """:meth:`save`, without blocking the event loop: the same files and options.

        Outside the browser the scene is saved on a worker thread. In the browser, where Python has no threads,
        drawing runs in place (CanvasKit is fetched first when nothing draws yet), and a video (``.mp4``, ``.m4v``, ``.mov``, ``.webm``) awaits the page's WebCodecs
        encoder, which synchronous :meth:`save` can only wait for through JavaScript Promise Integration.

        Parameters
        ----------
        path, fps, duration, renderer, encoder
            As for :meth:`save`.

        Returns
        -------
        pathlib.Path
            The written file, or the pattern of the numbered frames.

        See Also
        --------
        save : The synchronous version.

        Examples
        --------
        >>> import asyncio, tempfile, pathlib
        >>> import svgwriter as svg
        >>> class Still(svg.video.Scene):
        ...     width, height, duration = 8, 6, 0.25
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     asyncio.run(Still().save_async(pathlib.Path(folder) / "still.svg")).suffix
        '.svg'
        """
        import asyncio

        from ..._internal._platform import in_browser
        from ._backends import encoder_waits
        from ._write import write_frames_async

        target = Path(path) if path is not None else Path(f"{self.name}.{SCENE_FORMAT}")
        if in_browser():
            from ..._internal._backend._canvaskit import load_if_needed

            await load_if_needed()
        if target.suffix.lower() not in BAKE_DOCUMENTS and encoder_waits(target.suffix, encoder):
            return await write_frames_async(lambda: self.frames(fps=fps, duration=duration, renderer=renderer),
                                            target, fps or self.fps, encoder=encoder)
        if in_browser():
            return self.save(target, fps=fps, duration=duration, renderer=renderer, encoder=encoder)
        return await asyncio.to_thread(self.save, target, fps=fps, duration=duration, renderer=renderer,
                                       encoder=encoder)
