"""
Output settings for writing element trees as SVG text.
"""

from __future__ import annotations

from dataclasses import InitVar, dataclass, field
from typing import TYPE_CHECKING, get_args

from ..._internal._constants import CUTTER_DPI, CUTTERS, DEFAULT_INDENT, DEFAULT_PRECISION
from ..._internal._typing import Fallback
from ._constants import DEFAULT_ENCODING
from ._markup import default_namespaces

if TYPE_CHECKING:
    from ...types import Cutter

__all__ = ["SerializeOptions"]


@dataclass(kw_only=True)
class SerializeOptions:
    """Output settings for serialization.

    All fields are keyword-only. They control layout, number formatting and the
    prolog written before the root element.

    Parameters
    ----------
    pretty : bool, optional
        Indent and break lines; ``False`` writes everything on one line.
        Defaults to True.
    indent : str, optional
        One level of indentation when pretty. Defaults to two spaces.
    precision : int, optional
        Maximum decimals for numbers. Defaults to 4.
    xml_declaration : bool, optional
        Emit ``<?xml ...?>``. Defaults to True.
    doctype : bool, optional
        Emit the SVG 1.1 DOCTYPE. Defaults to False.
    encoding : str, optional
        Declared and used when writing files. Defaults to ``"utf-8"``.
    compact_paths : bool, optional
        Write path data in its shortest form. Defaults to False.
    namespaces : dict, optional
        Namespace declarations put on a root ``<svg>``. Defaults to the SVG and
        XLink namespaces. Other prefixes in use (``inkscape:``, ``sodipodi:``,
        prefixes declared by a parsed file) are declared once on the root too.
    plain : bool, optional
        Write plain SVG: every element and attribute outside the standard SVG, XLink and XML namespaces is
        left out, with the namespace declarations. That removes ``inkscape:`` and ``sodipodi:`` data (layers
        stay as ``<g>`` groups, ``<sodipodi:namedview>`` goes) and any other foreign namespace, such as
        metadata vecscript may add; components are written as the elements they draw, without the
        ``vecscript:`` data that rebuilds them on opening. Defaults to False.
    reopen : bool, optional
        Write the ``vecscript:`` data that rebuilds components as objects when the file is opened. False
        leaves only that data out (``str(element)`` does, to keep the markup readable); other namespaces
        stay. Defaults to True.
    cutter : {"print-then-cut", "cut-only"}, optional
        Write the file a cutting machine's app imports (Cricut Design Space, Silhouette Studio, Brother
        CanvasWorkspace) instead of the drawing as it is: sized in millimeters or inches, plain filled paths
        only (text outlined, strokes outlined, gradients as their average color). ``"print-then-cut"`` groups
        each piece's art with its cut path, the lines on layers with ``operation="cut"``; ``"cut-only"`` keeps
        the cut and draw lines alone. Only a whole document can be written so (``doc.save``,
        ``doc.to_string``). Defaults to None (the drawing as it is).
    fallback : {"image", "drop"}, optional
        With ``cutter="print-then-cut"``: draw art with a filter or mask as a picture of it, or as its shapes
        without the effect. Defaults to "image".
    dpi : float, optional
        With ``cutter="print-then-cut"``: the resolution of those pictures. Defaults to 300.

    See Also
    --------
    Writer : Applies these options.
    to_string : Serialize with options in one call.

    Examples
    --------
    >>> from vecscript.formats.io import SerializeOptions
    >>> options = SerializeOptions(pretty=False, precision=2)
    >>> options.indent, options.precision
    ('', 2)
    >>> SerializeOptions(cutter="print_then_cut").cutter
    'print-then-cut'
    """

    pretty: InitVar[bool] = True
    indent: str = DEFAULT_INDENT
    precision: int = DEFAULT_PRECISION
    xml_declaration: bool = True
    doctype: bool = False
    encoding: str = DEFAULT_ENCODING
    compact_paths: bool = False
    namespaces: dict[str, str] = field(default_factory=default_namespaces)
    plain: bool = False
    reopen: bool = True
    cutter: Cutter | None = None
    fallback: Fallback = "image"
    dpi: float = CUTTER_DPI
    newline: str = field(init=False, default="\n")

    def __post_init__(self, pretty: bool) -> None:
        if not pretty:
            self.indent = ""
            self.newline = ""
        if self.cutter is not None:
            spelled = str(self.cutter).replace("_", "-")
            if spelled not in CUTTERS:
                raise ValueError(f"cutter must be one of {', '.join(map(repr, CUTTERS))} or None, not {self.cutter!r}")
            self.cutter = spelled  # type: ignore[assignment]
        if self.fallback not in get_args(Fallback):
            raise ValueError(f"fallback must be 'image' or 'drop', not {self.fallback!r}")
        if not self.dpi > 0:
            raise ValueError(f"dpi must be positive, not {self.dpi!r}")
