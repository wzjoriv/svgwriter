"""
``svg.show``: look at drawings now, inline in a notebook or in one live browser tab from a script.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from typing import Any

from ..._internal import _platform
from ..._internal._pictured import REDIRECT, VIEWERS
from ...document import Document
from ._constants import TITLE, TK_HINT
from ._pictures import document_of, side_by_side

__all__ = ["show"]


def _inline(document: Document) -> None:
    from IPython.display import display  # type: ignore[import-not-found]

    display(document)


def _window(document: Document) -> None:
    try:
        import tkinter
    except ImportError:
        raise ImportError(TK_HINT) from None
    png = document._png()
    try:
        window = tkinter.Tk()
    except tkinter.TclError:
        from ._tab import save_temporary

        save_temporary(document)
        return
    window.title(TITLE)
    picture = tkinter.PhotoImage(master=window, data=base64.b64encode(png))
    tkinter.Label(window, image=picture).pack()
    window.mainloop()


def _live(document: Document) -> None:
    from ._tab import save_temporary, tab

    if not _platform.has_display():
        save_temporary(document)
        return
    try:
        tab().show(document)
    except OSError:
        save_temporary(document)


def show(*items: Any, columns: int | None = None, seconds: float | None = None, window: bool = False,
         viewer: Callable[[Document], Any] | None = None) -> None:
    """Show drawings now: inline in a notebook, or in one live browser tab when run as a script.

    Several items share one picture, side by side; a row that would grow wider than 960 user units wraps
    into a grid, and `columns` sets the number of pictures per row instead.

    In a notebook (Jupyter, VS Code, Colab) the picture appears in the cell's output, also from the
    middle of a cell or a loop. A script opens one browser tab on the first call and updates it in place
    on later ones, keeping earlier pictures in a strip to step back through; running the script again
    reuses the tab, which keeps its last picture after the script ends. Without a browser or display the
    picture's address, or a temporary file holding it, is printed instead.

    Parameters
    ----------
    *items : object
        What to show, side by side: documents, elements, components, charts, presets, scenes, or anything
        a document can add (figures, images, colors).
    columns : int, optional
        Pictures per row; the rest wrap into more rows, each column as wide as its widest picture.
        Defaults to None, as many as fit in 960 user units.
    seconds : float, optional
        Show this moment of the animation as a still. Defaults to None, the drawing as it is.
    window : bool, optional
        Open a desktop window with the picture as PNG instead (needs Tk and a PNG renderer); it blocks
        until closed. Defaults to False.
    viewer : callable, optional
        Takes the document to show instead of the notebook, window or tab. Defaults to None.

    Raises
    ------
    TypeError
        If nothing is given, or an item has no picture.
    ValueError
        If `columns` is below 1.
    ImportError
        With ``window=True`` when Python has no Tk, saying what to install.

    See Also
    --------
    explore : The drawing beside controls that redraw it.
    svgwriter.Element.show : The same, as a method.

    Examples
    --------
    >>> import svgwriter as svg
    >>> shown = []
    >>> svg.show(svg.circle(10, 10, 8), svg.rect(0, 0, 20, 10), viewer=shown.append)
    >>> len(shown[0].root[0])
    2

    Six pictures in rows of three:

    >>> dots = [svg.circle(0, 0, 10 + 2 * n, fill="teal") for n in range(6)]
    >>> svg.show(*dots, columns=3, viewer=shown.append)
    >>> len({picture.get("y") for picture in shown[1].root[0]})
    2
    """
    if not items:
        raise TypeError("show() needs something to show, such as show(doc) or show(shape, other_shape)")
    document = side_by_side([document_of(item, seconds) for item in items], columns)
    viewer = viewer if viewer is not None else REDIRECT.get()
    if viewer is not None:
        viewer(document)
    elif window:
        _window(document)
    elif _platform.in_notebook():
        _inline(document)
    else:
        _live(document)


VIEWERS["show"] = show
