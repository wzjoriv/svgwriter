"""
Serialization and display shared by every element: text, files, notebook output and repr.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, cast

from ...._internal._pictured import inline_html, notebook_markup
from ...attributes.protocols import TextSink
from ...attributes.values import format_value
from ._constants import PREVIEW_MIN_PIXELS, PREVIEW_PADDING, PREVIEW_SCALE, REPR_WIDTH

if TYPE_CHECKING:
    from ....types import PathLike
    from ._element import Element
    pass


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class Displayable(_Host):
    """Text and notebook output; mixed into :class:`~svgwriter.model.elements.Element`."""

    __slots__ = ()

    def to_string(self, **options: Any) -> str:
        """Serialize to an SVG string; see :class:`svgwriter.formats.io.SerializeOptions`.

        Parameters
        ----------
        **options
            Serialization options such as ``pretty`` or ``xml_declaration``.

        Returns
        -------
        str
            The SVG markup.

        See Also
        --------
        save : Write to a file or stream.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(0, 0, 1).to_string(xml_declaration=False, pretty=False)
        '<circle cx="0" cy="0" r="1"/>'
        """
        from ....formats.io.writer import to_string
        from ...layout import settled

        element = cast("Element", self)
        with settled(element):
            return to_string(element, **options)

    def save(self, target: PathLike | TextSink, **options: Any) -> None:
        """Write to a path or text stream.

        Parameters
        ----------
        target : path or text stream
            Where to write the SVG markup.
        **options
            Serialization options, as for :meth:`to_string`.

        See Also
        --------
        to_string : Serialize to a string.

        Examples
        --------
        >>> import io
        >>> import svgwriter as svg
        >>> buffer = io.StringIO()
        >>> svg.circle(0, 0, 1).save(buffer, xml_declaration=False, pretty=False)
        >>> buffer.getvalue()
        '<circle cx="0" cy="0" r="1"/>'
        """
        from ....formats.io.writer import write
        from ...layout import settled

        element = cast("Element", self)
        with settled(element):
            write(element, target, **options)

    def show(self, *, seconds: float | None = None, window: bool = False,
             viewer: Callable[[Any], Any] | None = None) -> None:
        """Show the element now, alone in a fitted page: inline in a notebook, else in the live browser tab.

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
        svgwriter.show : Several drawings side by side.
        explore : Controls that edit the element.
        svgwriter.model.elements.Motion.show : Makes an element appear during an animation instead.

        Examples
        --------
        >>> import svgwriter as svg
        >>> shown = []
        >>> svg.circle(0, 0, 10, fill="tomato").show(viewer=shown.append)
        >>> shown[0].root[0].get("fill")
        'tomato'
        """
        from ....tools.show import show

        show(self, seconds=seconds, window=window, viewer=viewer)

    def explore(self, *, backend: Any = None, **controls: Any) -> Any:
        """Controls that edit this element, beside its picture: in a notebook panel, else in the live browser tab.

        Numbers get sliders around their current values, opacities sliders from 0 to 1, fill and stroke
        color pickers, and text the element holds a text box; a component gets one control per parameter
        instead. Every change is applied to this element.

        Parameters
        ----------
        backend : Backend, optional
            What shows the panel (see :func:`svgwriter.explore`). Defaults to None.
        **controls : object
            Further controls or shorthands (see :func:`svgwriter.control`) by keyword name, such as
            ``width=(0, 400)``; they win over inferred ones.

        Returns
        -------
        Interactive
            ``.values``, ``.document`` and ``.code()`` for the current state.

        See Also
        --------
        svgwriter.explore : Controls for a drawing function's parameters.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(20, 20, 10, fill="tomato")
        >>> view = dot.explore(r=(1, 30), backend=svg.widgets.Recorder())
        >>> view.update(r=25).code()
        "Circle(fill='#ff6347', cx=20, cy=20, r=25)"
        >>> dot.get("r")
        25
        """
        from ....tools.widgets._element import explore_element

        return explore_element(cast("Element", self), backend=backend, **controls)

    def _preview(self) -> Any:
        """A copy of this element alone in a fitted document, enlarged to at least 200 px on its longer side."""
        from ....document import Document

        doc = Document()
        doc.add(cast("Element", self).clone())
        doc.fit_to_content(padding=PREVIEW_PADDING)
        box = doc.root.view_box
        longest = max(box.width, box.height) if box is not None else 0.0
        if box is not None and 0 < longest < PREVIEW_MIN_PIXELS:
            zoom = PREVIEW_MIN_PIXELS / longest
            doc.root.set("width", box.width * zoom)
            doc.root.set("height", box.height * zoom)
        return doc

    def _repr_svg_(self) -> str | None:
        """Jupyter display: the element alone in a fitted ``<svg>``; None (text repr) when nothing is drawn."""
        if self.tag == "svg":
            return notebook_markup(self.to_string(xml_declaration=False))
        if not self._draws_something():
            return None  # type: ignore[return-value]
        return notebook_markup(self._preview().to_string(xml_declaration=False))

    def _repr_html_(self) -> str | None:
        """Jupyter display as inline SVG in the page, so text stays selectable and copyable."""
        markup = self._repr_svg_()
        return inline_html(markup) if markup else None

    def _draws_something(self) -> bool:
        """Whether the element has any visible extent (a zero-radius circle has none)."""
        if hasattr(type(self), "__svgwriter__"):
            return True  # a definition that previews as a sample using it
        box = self.visual_bbox if hasattr(type(self), "visual_bbox") else None
        return box is not None and (box.width > 0 or box.height > 0)

    def _repr_png_(self) -> bytes | None:
        """Jupyter display as PNG, for front ends that do not show SVG; None when there is nothing to draw."""
        if not self._draws_something():
            return None
        try:
            return self._preview()._png(scale=PREVIEW_SCALE)
        except (TypeError, ValueError):
            return None

    def __str__(self) -> str:
        return self.to_string(xml_declaration=False, pretty=False, reopen=False)

    def __repr__(self) -> str:
        shown = " ".join(f"{k}={format_value(v)!r}" for k, v in self.attributes.items())
        if len(shown) > REPR_WIDTH:
            shown = shown[:REPR_WIDTH].rsplit(" ", 1)[0] + " ..."
        return f"<{type(self).__name__} {self.tag}{' ' + shown if shown else ''}>"
