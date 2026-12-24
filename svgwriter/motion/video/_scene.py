"""
Scenes: one animation per class, several per file.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, ClassVar

from ..._internal._animation._scenes import adopt
from ...model.units.sizes import PageSize, resolve_size
from ._animation import DEFAULT_FPS, animation_duration
from ._animation import frames as document_frames
from ._constants import SCENE_HEIGHT, SCENE_RENDERER, SCENE_WIDTH
from ._frames import Frame
from ._scene_motion import SceneMotion
from ._scene_output import SceneOutput

if TYPE_CHECKING:
    from ...document import Document
    from ...model.theme.theme import Theme
    from ...types import Renderer

__all__ = ["Scene"]


class Scene(SceneMotion, SceneOutput):
    """An animation: a drawing built once, then changed over time.

    Subclass it, set the class attributes and override :meth:`build` and,
    for procedural motion, :meth:`step`; :meth:`attach` adds reusable
    per-frame animations. SMIL animations in the drawing play as well. :meth:`to_video` renders it
    into a video; saving as SVG or PowerPoint bakes the Python motion into SMIL (:meth:`bake`). One
    file can hold several scenes; ``svgwriter animate`` renders each one.

    Parameters
    ----------
    document : Document, optional
        A finished drawing to animate as it is, instead of calling
        :meth:`build`; only for scenes that do not define :meth:`build`.
        Defaults to None.
    name : str, optional
        The scene's name, used for output files. Defaults to the class name.

    Raises
    ------
    TypeError
        If *document* is given to a scene class that defines :meth:`build`.

    Attributes
    ----------
    width, height : float
        Size of the document handed to :meth:`build`. Default 640 by 360.
    size : str, PageSize or None
        A named size instead (``"video-1080p"``, ``svg.sizes.instagram_story``, ... see
        :data:`~svgwriter.sizes`); it sets `width` and `height`. Default None.
    fps : float
        Frames per second. Default 30.0.
    duration : float
        Seconds to render. Default 0: until the SMIL animations end. A scene may also set it per instance
        (``self.duration = 4 / speed`` in ``__init__``).
    loop : bool
        Repeat forever once baked into SMIL (a saved ``.svg`` or ``.html``, :meth:`bake`, a notebook), for a
        scene whose motion ends where it starts. Default False.
    renderer : callable or str
        ``renderer(document, seconds)``, a registered name or
        ``"module:function"``. Default ``"raster"``.
    theme : Theme, str or None
        The theme of the document handed to :meth:`build`, as for ``Document(theme=...)``.
        Default None, the current theme.

    See Also
    --------
    svgwriter.motion.video.load_scenes : Collect the scenes of a file or module.
    to_video : The scene as a video.

    Notes
    -----
    :meth:`build` receives an empty document of the class's size rather than
    returning one, so ``width`` and ``height`` mean one thing and the method
    holds only drawing code. It runs when the scene is created, so the
    elements it stores are there before the first :meth:`step`. Keep the elements that :meth:`step` changes on
    ``self``. :meth:`step` receives absolute time, so frames can be rendered
    in any order and a scene can be saved more than once.

    In a notebook a scene shows its animation from the start. Once you move it to a moment
    yourself (``scene.step(t)``, ``scene.snapshot(t)`` or ``scene.time = t``), it shows that moment
    as a still instead, so what you see matches what you did; ``scene.time = None`` plays it again.

    Examples
    --------
    >>> import svgwriter as svg
    >>> class Grow(svg.video.Scene):
    ...     width, height, fps, duration = 40, 40, 4, 1.0
    ...     def build(self, doc):
    ...         self.dot = doc.circle(20, 20, 4, fill="tomato")
    ...     def step(self, seconds):
    ...         self.dot.r = 4 + 12 * seconds
    >>> scene = Grow()
    >>> [frame.index for frame in scene.frames()]
    [0, 1, 2, 3]
    >>> scene.snapshot(0.5).export("png")[:4]
    b'\\x89PNG'
    >>> scene.to_video().save("grow.mp4")  # doctest: +SKIP
    >>> class Story(svg.video.Scene):
    ...     size = "instagram-story"
    >>> Story.width, Story.height
    (1080.0, 1920.0)
    >>> class Night(svg.video.Scene):
    ...     theme = svg.themes.default.dark
    >>> Night().document.theme.label
    'Default Dark'
    """

    width: ClassVar[float] = SCENE_WIDTH
    height: ClassVar[float] = SCENE_HEIGHT
    size: ClassVar[str | PageSize | None] = None
    fps: ClassVar[float] = DEFAULT_FPS
    duration: float = 0.0
    loop: ClassVar[bool] = False
    renderer: ClassVar[Renderer | str] = SCENE_RENDERER
    theme: ClassVar[Theme | str | None] = None
    _held: float | None = None

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if "update" in cls.__dict__:
            raise TypeError(f"{cls.__name__} defines update(); a scene's per-frame hook is step(self, seconds)")
        own = cls.__dict__.get("step")
        if own is not None and not getattr(own, "_holds", False):
            cls.step = _holding(own)  # type: ignore[method-assign]
        if cls.__dict__.get("size") is not None:
            cls.width, cls.height = (side.value for side in resolve_size(cls.size).lengths)  # type: ignore[arg-type]
        elif "width" in cls.__dict__ or "height" in cls.__dict__:
            cls.size = None

    def __init__(self, document: Document | None = None, *, name: str | None = None) -> None:
        from ...document import Document

        self._per_frame = []
        self.name = name or type(self).__name__
        built = document is None
        if not built and type(self).build is not Scene.build:
            raise TypeError(
                f"{type(self).__name__} defines build(), which draws into a new document of the class's size, so it "
                f"cannot also take a finished document: create it as {type(self).__name__}() and draw in build(), "
                "or animate an existing document with svg.video.Scene(document) and attach per-frame animations")
        if document is None:
            document = (Document(size=self.size, theme=self.theme) if self.size
                        else Document(self.width, self.height, theme=self.theme))
        self._document = document
        adopt(document.root, self)
        if built:
            self.build(document)

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name!r} {self.width:g}x{self.height:g} at {self.fps:g} fps>"

    def build(self, document: Document) -> None:
        """Draw the scene into *document*; called once, when the scene is created.

        Parameters
        ----------
        document : Document
            An empty document of size ``width`` by ``height``.

        See Also
        --------
        step : Change the drawing for each frame.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Card(svg.video.Scene):
        ...     width, height = 80, 40
        ...     def build(self, doc):
        ...         doc.rect(0, 0, 80, 40, fill="navy")
        >>> len(Card().document)
        1
        """

    def step(self, seconds: float) -> None:
        """Set the drawing to its state at *seconds*; called before every frame, after the per-frame animations.

        Parameters
        ----------
        seconds : float
            Time since the start of the scene.

        See Also
        --------
        build : Draw the scene once.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Slide(svg.video.Scene):
        ...     def build(self, doc):
        ...         self.box = doc.rect(0, 0, 10, 10)
        ...     def step(self, seconds):
        ...         self.box.x = 100 * seconds
        >>> scene = Slide()
        >>> scene.step(0.5)
        >>> scene.box.x
        50.0
        """

    @property
    def time(self) -> float | None:
        """The moment the scene was moved to and shows as a still, or None to show the animation.

        Calling :meth:`step` or :meth:`snapshot` yourself sets it; rendering and saving do not.
        Assigning a time moves the scene there; assigning None shows the animation again.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Slide(svg.video.Scene):
        ...     width, height, duration = 40, 10, 1.0
        ...     def build(self, doc):
        ...         self.box = doc.rect(0, 0, 10, 10)
        ...     def step(self, seconds):
        ...         self.box.x = 30 * seconds
        >>> scene = Slide()
        >>> scene.time is None
        True
        >>> scene.step(0.5)
        >>> scene.time, "<animate" in scene._repr_svg_()
        (0.5, False)
        >>> scene.time = None
        >>> "<animate" in scene._repr_svg_()
        True
        """
        return self._held

    @time.setter
    def time(self, value: float | None) -> None:
        if value is None:
            self._held = None
            return
        self.snapshot(value)

    @property
    def document(self) -> Document:
        """The drawing the scene animates.

        Returns
        -------
        Document
            The document passed in, or a new one filled by :meth:`build`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.video.Scene().document.view_box.width
        640.0
        """
        return self._document

    def frames(self, *, fps: float | None = None, duration: float | None = None,
               renderer: Renderer | str | None = None) -> Iterator[Frame]:
        """Render the frames without encoding them.

        Parameters
        ----------
        fps : float, optional
            Overrides the class's ``fps``.
        duration : float, optional
            Overrides the class's ``duration``.
        renderer : callable or str, optional
            Overrides the class's ``renderer``.

        Yields
        ------
        Frame
            One frame per ``1 / fps`` seconds.

        Raises
        ------
        ValueError
            If no duration is set and the drawing has no SMIL animation.

        See Also
        --------
        to_video : Encode the frames into a video.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Blank(svg.video.Scene):
        ...     width, height, duration = 8, 6, 1.0
        >>> [(f.width, f.height) for f in Blank().frames(fps=2)]
        [(8, 6), (8, 6)]
        """
        return document_frames(self.document, fps=fps or self.fps, duration=duration or self.duration or None,
                               renderer=renderer or self._renderer(), update=self._advance)

    def snapshot(self, seconds: float | None = None, *, progress: float | None = None) -> Document:
        """The scene as it is at *seconds* or *progress*: per-frame animations and :meth:`step` run, SMIL sampled.

        Parameters
        ----------
        seconds : float, optional
            The moment, from the start of the scene.
        progress : float, optional
            The moment as a fraction of the scene's total duration, ``0..1``; use it instead of *seconds*.
            The total is the scene's ``duration``, else the end of its SMIL.

        Raises
        ------
        ValueError
            If both or neither of *seconds* and *progress* are given, or *progress* is outside 0..1, or the
            scene has no duration to take it of.

        Returns
        -------
        Document
            A still copy, like :meth:`Document.snapshot <svgwriter.Document.snapshot>`; the scene's own document
            keeps the Python state of that moment.

        See Also
        --------
        svgwriter.Document.snapshot : The SMIL-only moment of a document.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Grow(svg.video.Scene):
        ...     width, height = 10, 10
        ...     def build(self, doc):
        ...         self.box = doc.rect(0, 0, 1, 1)
        ...     def step(self, seconds):
        ...         self.box.width = 1 + seconds
        >>> Grow().snapshot(2).root[-1].get("width")
        3
        >>> class Slow(Grow):
        ...     duration = 4.0
        >>> Slow().snapshot(progress=0.5).root[-1].get("width")
        3.0
        """
        if (seconds is None) == (progress is None):
            raise ValueError("pass seconds or progress, one of them: snapshot(1.5) or snapshot(progress=0.4)")
        if seconds is None:
            if not 0 <= progress <= 1:  # type: ignore[operator]
                raise ValueError(f"progress is a fraction from 0 to 1, not {progress!r}")
            seconds = progress * self._total()  # type: ignore[operator]
        self._advance(self.document, seconds)
        self._held = seconds
        return self.document.snapshot(seconds)

    def _renderer(self) -> Renderer | str:
        """The ``renderer`` setting as given: a function stored on the class is not bound to the scene."""
        return inspect.getattr_static(self, "renderer")

    def _shown(self) -> Document:
        """What a notebook displays: the held moment as a still, the baked document when Python moves the
        drawing, else the drawing."""
        if self._held is not None:
            return self.snapshot(self._held)
        if self._moves() and (self.duration or animation_duration(self.document)):
            return self.bake()
        return self.document

    def __svgwriter__(self) -> Document:
        """What the notebook shows, for ``doc.add(scene)``: the baked animation, else the drawing (copied)."""
        return self._shown()

    def _repr_svg_(self) -> str:
        return self._shown()._repr_svg_()

    def _repr_png_(self) -> bytes:
        return self._shown()._repr_png_()

    def _repr_html_(self) -> str:
        return self._shown()._repr_html_()


def _holding(update: Callable[[Scene, float], None]) -> Callable[[Scene, float], None]:
    """Wrap a scene class's own ``step`` so a call from user code holds that moment for display."""

    @functools.wraps(update)
    def held(self: Scene, seconds: float) -> None:
        update(self, seconds)
        if not self._advancing:
            self._held = seconds

    held._holds = True  # type: ignore[attr-defined]
    return held
