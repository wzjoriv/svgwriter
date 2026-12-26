"""
Document output: text, notebook display, rendering, files, formats and animation.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from pathlib import Path as FilePath
from typing import TYPE_CHECKING, Any, Literal, TypeVar, cast, overload

from .._internal._constants import DEFAULT_FPS
from .._internal._keywords import FFMPEG_ENCODER, renamed_keywords
from .._internal._lazy import lazy_numpy
from .._internal._pictured import inline_html, notebook_markup
from ..model.elements.core import Element
from ._constants import LINK_TARGET_KEY, SVG_SUFFIX

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    import numpy as np
    import skia

    from .._internal._color._icc_output import IccLike, RenderingIntent
    from .._internal._typing import BinaryFormatName, TextFormatName
    from ..document import Document
    from ..model.attributes.protocols import TextSink
    from ..model.color import Color
    from ..model.elements.structure import Image, Svg
    from ..motion.video import Footage
    from ..types import (
        ColorLike,
        EventLike,
        FormatName,
        PathLike,
        PointLike,
        Renderer,
        RendererName,
        VideoBackendLike,
    )
else:
    np = lazy_numpy(globals())


E = TypeVar("E", bound=Element)


class Output:
    """Serialization, rendering, saving and loading; mixed into :class:`~vecscript.Document`."""

    root: Svg

    if TYPE_CHECKING:
        def _prepared(self) -> AbstractContextManager[None]: ...

    @property
    def link_target(self) -> str | None:
        """Where a browser opens the links of the written document that name no ``target`` of their own.

        ``"_top"`` makes the links of an SVG embedded in a page replace the whole page; links within the
        document (``"#id"``) stay in place, and a link's own ``target`` wins. The written file carries the
        target on each link. None (the default) leaves them without one.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 20, link_target="_top")
        >>> _ = doc.rect(0, 0, 40, 20).link("https://example.com")
        >>> 'target="_top"' in doc.to_string()
        True
        >>> doc.link_target = None
        >>> 'target="_top"' in doc.to_string()
        False
        """
        return self.root.__dict__.get(LINK_TARGET_KEY)

    @link_target.setter
    def link_target(self, value: str | None) -> None:
        self.root.__dict__[LINK_TARGET_KEY] = value

    @contextmanager
    def _targeted(self) -> Generator[None, None, None]:
        """Give each outward link without a ``target`` the :attr:`link_target` while the block writes."""
        given: list[Element] = []
        if self.link_target is not None:
            for element in self.root.iter("a"):
                href = str(element.get("href") or element.get("xlink:href") or "")
                if href and not href.startswith("#") and "target" not in element.attributes:
                    element.attributes["target"] = self.link_target
                    given.append(element)
        try:
            yield
        finally:
            for element in given:
                element.attributes.pop("target", None)

    def to_string(self, **options: Any) -> str:
        """Serialize; see :class:`vecscript.formats.io.SerializeOptions`. Auto-sized documents get their size here.

        Parameters
        ----------
        **options
            Fields of :class:`~vecscript.formats.io.SerializeOptions`.

        Returns
        -------
        str
            The SVG text.

        See Also
        --------
        save : Write to a file or stream.

        Examples
        --------

        >>> from vecscript import Document, Rect
        >>> doc = Document(10, 10)
        >>> _ = doc.circle(5, 5, 2)
        >>> print(doc.to_string(pretty=False, xml_declaration=False))
        <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10" version="1.1"><circle cx="5" cy="5" r="2"/></svg>
        >>> with doc.layer("Cut", operation="cut"):
        ...     _ = doc.circle(5, 5, 4, fill="none", stroke="magenta")
        >>> 'width="0.1042in"' in doc.to_string(cutter="print-then-cut")
        True
        """
        if _cutter_asked(options):
            return cast("str", self.export("svg", **options))
        with self._prepared():
            return self.root.to_string(**options)

    def __str__(self) -> str:
        return self.to_string(xml_declaration=False)

    def plain(self) -> Document:
        """A copy of the document made of SVG element classes only (see :meth:`Element.plain`).

        Components (layouts, shape classes, your own element subclasses) become the elements they
        draw, so the copy has the same drawing and saves without ``vecscript:`` data.

        Returns
        -------
        Document
            The plain copy, with the same theme.

        See Also
        --------
        to_string : ``plain=True`` writes plain SVG without making a copy.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> _ = doc.add(vs.paths.Gear(20, 20, 15))
        >>> flat = doc.plain()
        >>> type(flat[0]).__name__, "vecscript:" in flat.to_string()
        ('Polygon', False)
        """
        from ..document import Document

        with self._prepared():
            root = self.root.plain()
        return Document(root=root, theme=self.theme)  # type: ignore[arg-type]

    def wireframe(self, *, stroke: str = "#0ea5e9", stroke_width: float | None = None,
                  bounds: bool = False) -> Any:
        """A copy drawn as thin outlines, to see the geometry under the paint (for debugging).

        Parameters
        ----------
        stroke : str, optional
            Outline color. Defaults to sky blue.
        stroke_width : float, optional
            Outline width in user units. Defaults to None: a hairline scaled to the drawing.
        bounds : bool, optional
            Also draw each shape's bounding box, dashed. Defaults to False.

        Returns
        -------
        Document
            The wireframe; this one is unchanged.

        See Also
        --------
        vecscript.ops.wireframe : The function behind it.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Document(width=10, height=10).wireframe().root.get("fill") or "none"
        'none'
        """
        from ..ops.wireframe import wireframe

        return wireframe(cast("Document", self), stroke=stroke, stroke_width=stroke_width, bounds=bounds)

    def _repr_svg_(self) -> str:
        return notebook_markup(self.to_string(xml_declaration=False))

    def _repr_html_(self) -> str:
        """Jupyter display as inline SVG, so text in the drawing stays selectable and copyable."""
        return inline_html(self._repr_svg_())

    def show(self, *, seconds: float | None = None, window: bool = False,
             viewer: Callable[[Document], Any] | None = None) -> None:
        """Show the document now: inline in a notebook, else in the script's live browser tab.

        Parameters
        ----------
        seconds : float, optional
            Show this moment of the animation as a still. Defaults to None.
        window : bool, optional
            Open a desktop window with the picture as PNG instead (needs Tk). Defaults to False.
        viewer : callable, optional
            Takes the document to show instead. Defaults to None.

        See Also
        --------
        vecscript.show : Several drawings side by side.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> _ = doc.circle(20, 20, 15, fill="teal")
        >>> shown = []
        >>> doc.show(viewer=shown.append)
        >>> shown[0] is doc
        True
        """
        from ..tools.show import show

        show(self, seconds=seconds, window=window, viewer=viewer)

    def snapshot(self, seconds: float, *,
           events: Iterable[tuple[Element | str | PointLike | None, EventLike, float]] = ()) -> Document:
        """A static copy with every SMIL animation applied at *seconds* (and removed).

        Parameters
        ----------
        seconds : float
            Seconds since the document began.
        events : iterable of (Element or str or (float, float) or None, str or Event, float), optional
            What a viewer did before *seconds*, each ``(where, event, seconds)``: animations started by those
            events (``el.animate.on("click")``, ``begin="go.click"``) play from then, and an element the pointer
            is over shows its ``interact.hover`` style. *where* is an element, its id, a page point (the
            topmost element there that takes pointer events, as ``pointer-events`` and ``visibility`` allow)
            or None for the whole document. Events bubble to ancestors, and an event on a ``<use>`` reaches
            the element it shows. A ``"click"`` also presses, releases and activates, and activating a link
            to an animation (``<a xlink:href="#fade">``) begins it. Defaults to none, the state before anyone
            interacts.

        Returns
        -------
        Document
            The frame at that moment; this document is unchanged.

        See Also
        --------
        to_video : Uses this for each frame.

        Notes
        -----
        Supports ``animate``, ``set``, ``animateColor``, ``animateTransform``
        and ``animateMotion`` with clock, sync-base and event timing,
        ``repeatCount``, ``repeatDur``, ``fill="freeze"``,
        ``values``/``from``/``to``/``by``, ``keyTimes``, every ``calcMode``
        and ``additive="sum"``.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(100, 20)
        >>> ball = doc.circle(10, 10, 5)
        >>> _ = ball.add(vs.Animate(attribute_name="cx", from_=10, to=90, dur=2))
        >>> doc.snapshot(1.0)[0].get("cx")
        '50'
        >>> button = doc.rect(0, 0, 10, 10, id="go")
        >>> _ = ball.animate.on("click", button).fade_out(1)
        >>> doc.snapshot(5.0, events=[("go", "click", 4.5)])[0].get("opacity")
        '0.5'
        """
        from .._internal._animation._smil import snapshot
        from .._internal._follow import follow

        follow(self.root)
        return snapshot(cast("Document", self), seconds, events)

    def _repr_png_(self) -> bytes:
        return self._png()

    @overload
    def rasterize(self, *, scale: float = ..., pixels: tuple[int, int] | int | None = ..., padding: float = ...,
                  background: ColorLike | None = ..., snapshot: Literal[False] = ...) -> np.ndarray: ...
    @overload
    def rasterize(self, *, scale: float = ..., pixels: tuple[int, int] | int | None = ..., padding: float = ...,
                  background: ColorLike | None = ..., snapshot: Literal[True]) -> skia.Image: ...
    def rasterize(self, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None, padding: float = 0.0,
                  background: ColorLike | None = None, snapshot: bool = False) -> np.ndarray | skia.Image:
        """Render into a float32 RGBA array (see :func:`vecscript.ops.rasterize`).

        Parameters
        ----------
        scale : float, optional
            Pixels per user unit. Defaults to 1.0.
        pixels : (int, int) or int, optional
            Output size in pixels as ``(width, height)``, or one int for the longer side (the other follows
            the page's aspect). Defaults to None, which
            uses the document size times `scale`.
        padding : float, optional
            Margin around the content, in user units. Defaults to 0.0.
        background : str, optional
            Background color. Defaults to None (transparent).
        snapshot : bool, optional
            Return the ``skia.Image`` instead of an array (encoders use it directly). Defaults to False.

        Returns
        -------
        numpy.ndarray or skia.Image
            Array of shape ``(height, width, 4)``, or the image when `snapshot` is true.

        See Also
        --------
        export : Encode the drawing as a PNG file (``export("png")``).
        to_image : The page as an ``<image>`` element that can be added and saved.
        vecscript.Image : Wrap an array (``vs.Image(arr)``) to place or save the pixels.

        Notes
        -----
        The result is a plain array, so it has no ``.save``; use :meth:`to_image` or
        ``vs.Image(arr)`` for an element, or ``export("png")`` for PNG bytes.

        Examples
        --------

        >>> from vecscript import Document, Rect
        >>> doc = Document()
        >>> _ = doc.circle(0, 0, 10)
        >>> doc.rasterize(pixels=(64, 64), padding=2).shape
        (64, 64, 4)
        """
        from ..ops._render import rasterize_prepared

        with self._prepared():
            return rasterize_prepared(cast("Document", self), scale=scale, pixels=pixels, padding=padding, background=background,
                                      snapshot=snapshot)

    def to_image(self, *, scale: float = 1.0, padding: float = 0.0, background: ColorLike | None = None) -> Image:
        """A picture of the page: an ``<image>`` rendered at *scale* and sized to the page in user units.

        Adding the document itself (``doc.add(other)``, ``vs.HStack(other, ...)``) keeps it vector;
        a picture is for when pixels are wanted (heavy content, effects to bake, raster-only targets).

        Parameters
        ----------
        scale : float, optional
            Pixels per user unit; 2 or more keeps it sharp on high-density screens. Defaults to 1.0.
        padding : float, optional
            Margin around the content, in user units. Defaults to 0.0.
        background : str or Color, optional
            Background color. Defaults to None (transparent).

        Returns
        -------
        Image
            The picture at ``(0, 0)``, as wide and tall as the page in user units.

        See Also
        --------
        rasterize : The pixels as an array.
        vecscript.Rect.to_image : The same for one element.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 20)
        >>> _ = doc.circle(10, 10, 8)
        >>> picture = doc.to_image(scale=3)
        >>> picture.bbox, picture.pixels.color.shape[:2]
        (BBox(x=0.0, y=0.0, width=40.0, height=20.0), (60, 120))
        """
        from ..model.elements.structure import Image

        pixels = self.rasterize(scale=scale, padding=padding, background=background)
        height, width = pixels.shape[:2]
        return Image(pixels, 0, 0, width / scale, height / scale)

    def proof(self, icc: IccLike, *, intent: RenderingIntent | None = None,
              gamut_warning: bool | ColorLike = False, scale: float = 1.0, dpi: float | None = None) -> Document:
        """Preview on screen how the document will look printed with an ICC profile.

        The page is rendered on white paper, converted to the printer's ink as an export with
        the same `icc` and `intent` would, and converted back for the screen, so colors the
        printer cannot reach look as they will on paper.

        Parameters
        ----------
        icc : bytes or {"srgb", "display-p3"}
            The printing profile, usually CMYK profile bytes from the print shop.
        intent : {"relative-colorimetric", "perceptual", "saturation", "absolute-colorimetric"}, optional
            The rendering intent, as for the export. ``"absolute-colorimetric"`` also shows the
            paper's own tint. Defaults to None, relative colorimetric with black point compensation.
        gamut_warning : bool or color, optional
            Paint colors the printer cannot reproduce in one flat color: True for magenta, or
            any color. Defaults to False.
        scale : float, optional
            Pixels per user unit. Defaults to 1.0.
        dpi : float, optional
            Pixels per printed inch instead of `scale`, to inspect fine detail. Defaults to None.

        Returns
        -------
        Document
            A document of the same size holding the preview as one image; save it as PNG or
            show it in a notebook.

        Raises
        ------
        ValueError
            If `icc` is not a readable profile or `intent` is unknown.

        See Also
        --------
        save : Write the print file with ``icc=`` and ``intent=``.

        Examples
        --------
        >>> import vecscript as vs
        >>> from lcms2 import Profile, spaces
        >>> press = Profile.from_space(spaces.cmyk).to_bytes()
        >>> doc = vs.Document(40, 20)
        >>> _ = doc.rect(0, 0, 40, 20, fill="orange")
        >>> preview = doc.proof(press, gamut_warning=True)
        >>> preview.rasterize().shape
        (20, 40, 4)
        """
        from .._internal._color._icc_constants import GAMUT_WARNING
        from .._internal._color._icc_output import output_profile
        from .._internal._color._proof import proof_pixels
        from ..document import Document
        from ..formats.export._units import dpi_scale
        from ..model.color import as_color
        from ..model.elements.structure import Image
        from ..ops._render import page_size

        page = cast("Document", self)
        target = output_profile(icc)
        if dpi is not None:
            scale = dpi_scale(page, dpi)
        warning = None
        if gamut_warning is not False:
            color = as_color(GAMUT_WARNING if gamut_warning is True else gamut_warning)
            warning = (color.r, color.g, color.b)
        pixels = proof_pixels(self.rasterize(scale=scale, background="white"), target, intent, warning)
        width, height = page.root.get("width"), page.root.get("height")
        result = Document(width, height) if width is not None and height is not None else Document(*page_size(page))
        page_width, page_height = (box.width, box.height) if (box := result.root.view_box) else page_size(result)
        result.add(Image(pixels, 0, 0, page_width, page_height, preserve_aspect_ratio="none"))
        return result

    def out_of_gamut(self, icc: IccLike) -> list[tuple[Element, str, Color]]:
        """Every paint of the document that a printer's profile cannot reproduce, to fix before printing.

        Each ``fill``, ``stroke``, ``stop-color``, ``flood-color``, ``lighting-color`` and
        ``color``, as an attribute or in a ``style``, is checked as
        :meth:`Color.in_gamut_of` checks it: the same test ``proof(gamut_warning=True)`` paints
        in magenta, without rendering. Pixels of images are not checked; proof the page for
        those.

        Parameters
        ----------
        icc : bytes or str
            The printing profile: a name from ``vs.colors.profiles`` (``"coated-cmyk"`` or one
            you registered) or the profile bytes from the print shop.

        Returns
        -------
        list of (Element, str, Color)
            The element, the property name and the color, in document order; empty when
            everything prints.

        Raises
        ------
        UnknownNameError
            If *icc* is an unknown profile name.
        ValueError
            If the bytes are not a readable profile.

        See Also
        --------
        proof : Preview the printed page, out-of-gamut areas included.
        Color.in_gamut_of : The same check for colors and palettes.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 20)
        >>> _ = doc.rect(0, 0, 20, 20, fill="gold", stroke="black")
        >>> _ = doc.rect(20, 0, 20, 20, fill="lime", id="vivid")
        >>> [(element.id, name, color.hex) for element, name, color in doc.out_of_gamut("coated-cmyk")]
        [('vivid', 'fill', '#00ff00')]
        """
        from .._internal._color._icc_constants import ICC_PAINTS
        from .._internal._color._icc_output import output_profile
        from .._internal._color._proof import lab_out_of_gamut
        from ..model.color import Color, as_color

        found: list[tuple[Element, str, Color]] = []
        for element in cast("Document", self).root.iter():
            for key, value in element.attributes.items():
                pairs = value.items() if key == "style" and hasattr(value, "items") else ((key, value),)
                for name, paint in pairs:
                    if name not in (*ICC_PAINTS, "color") or not isinstance(paint, (str, Color)):
                        continue
                    try:
                        color = paint if isinstance(paint, Color) else as_color(paint)
                    except (TypeError, ValueError):
                        continue
                    if not color.shape:
                        found.append((element, name, color))
        if not found:
            return []
        lab = np.array([color._in("lab") for _, _, color in found], dtype=float)
        outside = lab_out_of_gamut(lab, output_profile(icc))
        return [entry for entry, out in zip(found, outside.tolist(), strict=True) if out]

    def _png(self, *, scale: float = 1.0, background: ColorLike | None = None) -> bytes:
        """PNG bytes of the drawing, for previews (``export("png")`` is the public way)."""
        from ..ops._render import encode_image

        return encode_image(self.rasterize(scale=scale, background=background, snapshot=True))

    @overload
    def save(self, target: PathLike, *, format: FormatName | None = None, **options: Any) -> FilePath: ...

    @overload
    def save(self, target: TextSink, *, format: FormatName | None = None, **options: Any) -> None: ...

    def save(self, target: PathLike | TextSink, *, format: FormatName | None = None, **options: Any) -> FilePath | None:
        """Write to a path or text stream; the format follows *format* or the file extension.

        ``.svg`` (and text streams) write SVG text with :class:`~vecscript.formats.io.SerializeOptions`;
        other extensions use :mod:`vecscript.formats.export` (``.png``, ``.pdf``, ``.tikz``, ...).
        ``.mp4``, ``.webm``, ``.mov`` and ``.m4v`` render the SMIL animation as video through
        :meth:`to_video`, taking its options (``fps=``, ``duration=``, ...). A multi-page format (``.pdf``,
        ``.pptx``, ``.sprite.svg``) writes this document as its one page; :meth:`save_all` writes several.

        Parameters
        ----------
        target : str, os.PathLike or TextSink
            Destination path or text stream.
        format : str, optional
            Format name or extension. Defaults to None, which follows the
            extension of `target`, or SVG for streams.
        **options
            Serializer or exporter options.

        Returns
        -------
        pathlib.Path or None
            The file written; None for a text stream.

        Raises
        ------
        TypeError
            If the format has no such option; the message lists the format's options.

        See Also
        --------
        export : Return the output instead of writing it.
        save_all : Several documents in one file (PDF pages, slides, a sprite of icons).
        to_string : The SVG text.

        Examples
        --------

        >>> from vecscript import Document, Rect
        >>> doc = Document(10, 10)
        >>> doc.save("figure.pdf")  # doctest: +SKIP
        PosixPath('figure.pdf')
        """
        if format is None and not isinstance(target, (str, os.PathLike)) and _cutter_asked(options):
            target.write(self.to_string(**options))
            return None
        if format is None and (not isinstance(target, (str, os.PathLike)) or _plain_svg(target)) \
                and not _cutter_asked(options):
            with self._prepared():
                self.root.save(target, **options)
            return FilePath(target) if isinstance(target, (str, os.PathLike)) else None
        from ..formats.export._exchange import save

        return save(self, target, format, **options)  # type: ignore[arg-type]

    @overload
    def export(self, format: BinaryFormatName, **options: Any) -> bytes: ...
    @overload
    def export(self, format: TextFormatName, **options: Any) -> str: ...
    @overload
    def export(self, format: FormatName, **options: Any) -> bytes | str: ...
    def export(self, format: FormatName, **options: Any) -> bytes | str:
        """This document in *format* (``"png"``, ``"pdf"``, ``"tikz"``, ... or an extension).

        ``vs.formats.writers()`` lists the formats.

        Parameters
        ----------
        format : str
            Format name or extension.
        **options
            Exporter options.

        Returns
        -------
        bytes or str
            The encoded document; text formats return ``str``.

        See Also
        --------
        save : Write to a file.

        Examples
        --------

        >>> from vecscript import Document, Rect
        >>> Document(10, 10).export("png")[1:4]
        b'PNG'
        """
        from ..formats.export._exchange import export

        return export(cast("Document", self), format, **options)

    @classmethod
    def save_all(cls, documents: Iterable[Document], target: PathLike, *, format: FormatName | None = None,
                 **options: Any) -> FilePath:
        """Write several documents to one file: a PDF page, a PowerPoint slide or a sprite ``<symbol>`` each.

        Parameters
        ----------
        documents : iterable of Document
            The pages, in order.
        target : str or os.PathLike
            Destination path; its extension picks the format unless *format* is given.
        format : str, optional
            Format name or extension. Defaults to None.
        **options
            Exporter options (``seconds=`` saves the animation frame at that time).

        Returns
        -------
        pathlib.Path
            The file written.

        Raises
        ------
        ValueError
            If there are no documents or the format holds only one.

        See Also
        --------
        open_all : Read every page back.
        save : Write one document.

        Examples
        --------
        >>> import tempfile, pathlib
        >>> import vecscript as vs
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = vs.Document.save_all([vs.Document(10, 10), vs.Document(20, 5)], pathlib.Path(folder) / "a.pdf")
        ...     len(vs.Document.open_all(path))
        2
        """
        from ..formats.export._exchange import save

        return save(list(documents), target, format, **options)

    @overload
    @classmethod
    def export_all(cls, documents: Iterable[Document], format: BinaryFormatName, **options: Any) -> bytes: ...
    @overload
    @classmethod
    def export_all(cls, documents: Iterable[Document], format: TextFormatName, **options: Any) -> str: ...
    @overload
    @classmethod
    def export_all(cls, documents: Iterable[Document], format: FormatName, **options: Any) -> bytes | str: ...
    @classmethod
    def export_all(cls, documents: Iterable[Document], format: FormatName, **options: Any) -> bytes | str:
        """Several documents in one multi-page *format* (``"pdf"``, ``"pptx"``, ``"sprite"``, ...).

        Parameters
        ----------
        documents : iterable of Document
            The pages, in order.
        format : str
            Format name or extension.
        **options
            Exporter options.

        Returns
        -------
        bytes or str
            The encoded file; text formats return ``str``.

        Raises
        ------
        ValueError
            If there are no documents or the format holds only one.

        See Also
        --------
        save_all : Write them to a file.
        export : One document.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Document.export_all([vs.Document(4, 4), vs.Document(8, 2)], "pdf")[:5]
        b'%PDF-'
        """
        from ..formats.export._exchange import export

        return export(list(documents), format, **options)

    @overload
    def to_object(self, name: Literal["numpy"], *, scale: float = ..., pixels: tuple[int, int] | int | None = ...,
                  padding: float = ..., background: ColorLike | None = ...) -> np.ndarray: ...
    @overload
    def to_object(self, name: str, **options: Any) -> Any: ...
    def to_object(self, name: str, **options: Any) -> Any:
        """Convert into a Python object with the converter *name* from ``vs.registry.converter``.

        Built in: ``"numpy"`` (a float32 RGBA array; :meth:`rasterize` options), ``"pil"`` (a ``PIL.Image``
        in RGBA; :meth:`rasterize` options; needs pillow), ``"skia"`` (a ``skia.Picture`` recorded at the
        document's size, to replay onto any skia canvas). Live targets such as canvases and matplotlib
        axes are drawn on with :meth:`draw_on`. Files and bytes are formats instead: :meth:`export` and :meth:`save`.

        Parameters
        ----------
        name : str
            A converter that makes objects (``vs.registry.converter.writers()``).
        **options
            The converter's options.

        Returns
        -------
        object
            What the converter makes.

        Raises
        ------
        UnknownNameError
            If no converter has that name; the message suggests the closest names.
        TypeError
            If the converter only reads objects, or an option is unknown.
        ImportError
            If the converter needs a library that is not installed (pillow).

        See Also
        --------
        draw_on : Draw onto a canvas, axes or figure you already have.
        from_object : The other direction: a document from a Python object.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(4, 2)
        >>> _ = doc.rect(0, 0, 4, 2, fill="red")
        >>> doc.to_object("numpy")[0, 0].tolist()
        [1.0, 0.0, 0.0, 1.0]
        >>> doc.to_object("skia").cullRect()
        Rect(0, 0, 4, 2)
        """
        from .._internal._presets import CONVERTERS

        return CONVERTERS.get(name).to(cast("Document", self), **options)

    def draw_on(self, target: Any, **options: Any) -> Any:
        """Draw onto a live *target* you already have: a skia canvas, matplotlib axes or a figure, ...

        The converter in ``vs.registry.converter`` that :meth:`~vecscript.formats.Converter.draws_on` the target
        paints it (yours first, newest first, then the built-in ones), so a plugin adds a target by
        registering a converter. Built in:

        - ``skia.Canvas`` (a raster surface, a PDF page, a picture recorder, ...): the document is drawn at
          its size in user units from the canvas's current origin, with the canvas's current matrix and
          clip, so ``canvas.translate`` or ``canvas.scale`` beforehand places it. Images, text and filters
          draw as in :meth:`rasterize`. No options; returns None.
        - ``matplotlib.axes.Axes``: real matplotlib artists in data coordinates (``PathPatch`` for shapes,
          ``Text`` for text, images for pictures), so saved PDF and SVG figures stay vector.
          ``extent=(left, right, bottom, top)`` in data units places the page (top-left corner at
          ``(left, top)``, as in ``imshow``) and defaults to the axes' current limits;
          ``keep_aspect=True`` keeps the page's proportions on screen, centered in the extent;
          ``zorder=3`` stacks the drawing among the plot's artists; ``fallback="image"`` draws elements with
          filters or masks as a picture at ``dpi=192`` (pixels per inch as drawn), ``"drop"`` keeps them as
          shapes without the effect. Returns the artists in paint order.
        - ``matplotlib.figure.Figure`` (or a subfigure): the same over the whole figure, on a new
          axes-free layer whose coordinates are figure fractions (``extent`` defaults to ``(0, 1, 0, 1)``).

        Parameters
        ----------
        target : object
            Where to draw.
        **options
            The converter's options (see above).

        Returns
        -------
        object
            What the converter returns: None for a skia canvas, the list of artists for matplotlib.

        Raises
        ------
        TypeError
            If no converter draws onto *target* (the message lists the converters that draw), or an
            option is unknown.

        Warns
        -----
        vecscript.errors.ExportLossWarning
            When matplotlib cannot show something (see the Notes).

        See Also
        --------
        to : ``doc.to_object("skia")`` records a ``skia.Picture`` instead.
        Converter.draw_on : Add a target of your own.

        Notes
        -----
        matplotlib gets outlines with their curves, solid fill and stroke colors, opacity, stroke width,
        dashes, caps and joins, transforms flattened, ``<use>`` and markers expanded and clip paths as
        artist clip paths, all in paint order. What matplotlib cannot express is drawn by vecscript's
        renderer as a picture instead of drawn wrong: gradient and pattern fills and strokes become a
        picture of that paint (the rest of the shape stays vector), and with ``fallback="image"`` filters
        and masks become a picture of the element, text under them included. Text is real ``Text`` in
        the font file the renderer picks (registered and project fonts, weights, variable axes and
        per-character fallback), at the renderer's glyph positions, with its stroke as a path effect;
        text matplotlib cannot set (gradient paint, decoration, scripts that need shaping, color emoji)
        is drawn as outlines. matplotlib hints glyphs differently, so text looks slightly crisper than
        :meth:`rasterize`, and clipped text is drawn as paths so the clip applies.

        Examples
        --------
        >>> import skia
        >>> import vecscript as vs
        >>> doc = vs.Document(4, 2)
        >>> _ = doc.rect(0, 0, 4, 2, fill="blue")
        >>> surface = skia.Surface(8, 4)
        >>> canvas = surface.getCanvas()
        >>> canvas.scale(2, 2)
        >>> doc.draw_on(canvas)
        >>> surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[3, 7].tolist()
        [0, 0, 255, 255]

        Onto matplotlib axes, filling the box from 0 to 4 across and 0 to 2 up:

        >>> import matplotlib
        >>> matplotlib.use("Agg")
        >>> import matplotlib.pyplot as plt
        >>> fig, ax = plt.subplots()
        >>> [patch] = doc.draw_on(ax, extent=(0, 4, 0, 2), keep_aspect=False)
        >>> [float(v) for v in patch.get_path().get_extents().bounds]
        [0.0, 0.0, 4.0, 2.0]
        >>> plt.close(fig)
        """
        from .._internal._presets import CONVERTERS

        converter = CONVERTERS.drawer(target)
        if converter is None:
            raise TypeError(f"no converter draws on {type(target).__module__}.{type(target).__qualname__}; "
                            f"converters that draw: {', '.join(CONVERTERS.drawers())} "
                            "(vs.registry.converter adds one)")
        return converter.draw_on(cast("Document", self), target, **options)

    @classmethod
    def open(cls, path: PathLike, *, format: FormatName | None = None, **options: Any) -> Document:
        """Read any registered input format (SVG, SVGZ, PNG, JPEG, ...), chosen by content and extension.

        An SVG path may end in a view fragment, as a link would: ``"map.svg#north"`` shows the ``<view
        id="north">`` and ``"map.svg#svgView(viewBox(0,0,50,50))"`` the given ``viewBox``,
        ``preserveAspectRatio`` and ``transform``.

        Parameters
        ----------
        path : str or os.PathLike
            The file to read, with an optional ``#fragment``.
        format : str, optional
            Format name or extension. Defaults to None, which follows the
            content and the extension of `path`.
        **options
            Loader options.

        Returns
        -------
        Document
            The loaded document.

        Raises
        ------
        ValueError
            If the options ask for every page (``page=None``); use :meth:`open_all`.

        See Also
        --------
        from_string : Parse SVG text.
        open_all : Every page or slide of a file.

        Examples
        --------
        >>> import tempfile, pathlib
        >>> from vecscript import Document
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "a.svg"
        ...     _ = Document(10, 10).save(path)
        ...     print(len(Document.open(path)))
        0
        """
        from .._internal._views import apply_view, split_fragment
        from ..formats.export._exchange import load

        path, fragment = split_fragment(path)
        result = load(path, format, **options)
        if isinstance(result, list):
            raise ValueError("these options read every page; use Document.open_all for a list of documents")
        if fragment:
            apply_view(result, fragment)
        return result

    @classmethod
    def open_all(cls, path: PathLike, *, format: FormatName | None = None, **options: Any) -> list[Document]:
        """Read every page of a PDF, every slide of a PowerPoint deck, or the one drawing of other formats.

        Parameters
        ----------
        path : str or os.PathLike
            The file to read.
        format : str, optional
            Format name or extension. Defaults to None, which follows the
            content and the extension of `path`.
        **options
            Loader options other than the page choice.

        Returns
        -------
        list of Document
            One document per page or slide; a single-page format gives a list of one.

        See Also
        --------
        open : Read one page.
        save_all : Write a list of documents as pages or slides.

        Examples
        --------
        >>> import tempfile, pathlib
        >>> import vecscript as vs
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = vs.Document.save_all([vs.Document(10, 10), vs.Document(20, 5)], pathlib.Path(folder) / "a.pdf")
        ...     [page.root.get("width") for page in vs.Document.open_all(path)]
        [10.0, 20.0]
        """
        from ..formats.export._exchange import read_file, read_path

        importer, data = read_file(path, format)
        if importer.page_option is not None:
            options[importer.page_option] = None
        result = read_path(importer, path, data, **options)
        documents = result if isinstance(result, list) else [result]
        for document in documents:
            document.root._source_path = os.fspath(path)
        return documents

    async def save_async(self, target: PathLike, *, format: FormatName | None = None, **options: Any) -> FilePath:
        """:meth:`save`, without blocking the event loop: the same formats and options.

        Outside the browser the file is written on a worker thread. In the browser, where Python has no threads,
        drawing runs in place: CanvasKit is fetched first when nothing draws yet, and a video (``.mp4``, ``.m4v``,
        ``.mov``, ``.webm``) awaits the page's WebCodecs encoder, which synchronous :meth:`save` can only wait for
        through JavaScript Promise Integration.

        Parameters
        ----------
        target : str or os.PathLike
            Destination file.
        format : str, optional
            Format name or extension. Defaults to None, which follows the extension of `target`.
        **options
            Serializer or exporter options, as for :meth:`save`.

        Returns
        -------
        pathlib.Path
            The file written.

        See Also
        --------
        save : The synchronous version.

        Examples
        --------
        >>> import asyncio, tempfile, pathlib
        >>> from vecscript import Document
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "a.svg"
        ...     asyncio.run(Document(10, 10).save_async(path)).exists()
        True
        """
        import asyncio

        from .._internal._platform import in_browser
        from ..formats import writer
        from ..motion.video._rendering import save_video_async, web_video

        if format is not None or not _plain_svg(target):
            if in_browser():
                from .._internal._backend._canvaskit import load_if_needed

                await load_if_needed()
            exporter = writer(format or target)
            chosen = {**exporter.options_for(format or target), **options}
            if exporter.timed:
                exporter.check_options(options)
                if web_video(chosen.get("container", "mp4"), chosen.get("encoder")):
                    return await save_video_async(cast("Document", self), target, **chosen)
        if in_browser():
            return self.save(target, format=format, **options)  # type: ignore[return-value]
        return await asyncio.to_thread(self.save, target, format=format, **options)  # type: ignore[return-value]

    @renamed_keywords("Document.to_video", FFMPEG_ENCODER)
    def to_video(
        self,
        *,
        fps: float = DEFAULT_FPS,
        duration: float | None = None,
        renderer: Renderer | RendererName = "raster",
        format: str = "mp4",
        encoder: VideoBackendLike | None = None,
        cache: bool = True,
    ) -> Footage:
        """Render the document's SMIL animation frame by frame into a video, kept in the video cache.

        For motion written in Python, use a :class:`~vecscript.video.Scene`, which has the same method.

        Parameters
        ----------
        fps : float, optional
            Frames per second. Defaults to 30.0.
        duration : float, optional
            Seconds to render. Defaults to the end of the document's SMIL animations.
        renderer : callable or str, optional
            ``renderer(document, seconds)`` returning PNG bytes or an RGBA array, a registered name or
            ``"module:function"``. Defaults to ``"raster"``.
        format : str, optional
            ``"mp4"``, ``"webm"``, ``"mov"``, ``"m4v"``, ``"gif"`` or ``"apng"``. Defaults to ``"mp4"``.
        encoder : str or VideoBackend, optional
            The video backend that writes it, by name (``"ffmpeg"``, ``"pyav"``, ``"webcodecs"``,
            ``"builtin"``) or configured (``vs.video.backends.ffmpeg.configure(executable=...)``). Defaults
            to None: the session setting (``vs.video.backends.use``), else the first of those that runs here
            and writes the format.
        cache : bool, optional
            Keep the video in the cache, and reuse it when the document and settings are unchanged.
            Defaults to True.

        Returns
        -------
        Footage
            The video; ``.save(path)`` copies it out.

        Raises
        ------
        FFmpegNotFoundError
            Before rendering anything, when nothing here writes the format (a GIF or APNG is always made, and
            in the browser the page's WebCodecs encoder makes the other formats).
        FFmpegError
            When ffmpeg fails.
        ValueError
            If the format is not a video format, or no duration is given and the document has no SMIL
            animation with a plain ``dur``.

        See Also
        --------
        save : ``doc.save("x.mp4")`` renders and saves in one step.
        vecscript.video.clear_cache : Empty the cache.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> doc.circle(20, 20, 8, fill="tomato").animate.fade_in(duration=1)  # doctest: +ELLIPSIS
        <...>
        >>> doc.to_video(fps=12).save("fade.mp4")  # doctest: +SKIP
        """
        from ..motion.video._rendering import render_video

        return render_video(cast("Document", self), fps=fps, duration=duration, renderer=renderer, format=format,
                            encoder=encoder, cache=cache)


def _plain_svg(target: str | os.PathLike[str]) -> bool:
    """Whether *target* is a plain ``.svg`` path, written without the format registry (``a.sprite.svg`` is not)."""
    path = FilePath(target)
    if path.suffix.lower() != SVG_SUFFIX:
        return False
    if len(path.suffixes) == 1:
        return True
    from ..formats import writer

    return writer(path).name == "svg"


def _cutter_asked(options: dict[str, Any]) -> bool:
    """Whether SVG *options* ask for a cutting machine's file (``cutter=``, or a ready ``options=`` with one)."""
    settings = options.get("options")
    return getattr(settings, "cutter", None) is not None if settings is not None else options.get("cutter") is not None
