"""
A document rebuilt as a cutting-machine file: print-then-cut (art with its cut lines) or cut-only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...._internal._constants import (
    CUT_BACKING,
    CUT_ID,
    CUT_INK,
    CUT_LINE_MM,
    CUTTER_DPI,
    DRAW_ID,
    METRIC_UNITS,
    MM_PER_INCH,
    PIECE_ID,
    PRINT_THEN_CUT_INCHES,
    PX_PER_INCH,
)
from ...._internal._losses import count_animations, count_hovers, count_links, lost, reporting
from ._art import filled, painted, picture
from ._pieces import Piece, art_box, pieces, place

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Scene
    from ...._internal._typing import Fallback
    from ....document import Document
    from ....model.elements.structure import Svg
    from ....model.transform.matrix import Matrix
    from ._lines import MachineLines

__all__ = ["cutter_root"]


def cutter_root(document: Document, cutter: str, *, fallback: Fallback = "image", dpi: float = CUTTER_DPI) -> Svg:
    """*document* rebuilt as the file a cutting machine's app imports.

    The new document is sized in millimeters (a metric document) or inches, so Cricut Design Space and
    Silhouette Studio import it at its real size, and holds only plain filled paths: text is outlined,
    strokes become outlines, gradients their average color and patterns their tiles.

    Parameters
    ----------
    document : Document
        The drawing, its cut lines on layers with ``operation="cut"`` (and pen lines on ``"draw"`` layers).
    cutter : {"print-then-cut", "cut-only"}
        ``"print-then-cut"``: one group per piece, a white-filled cut path (the piece's outline) under the
        art printed on it; art on no piece is left out. ``"cut-only"``: the cut lines alone, closed ones
        filled and open ones stroked, then the draw lines; a document without cut layers cuts every shape.
    fallback : {"image", "drop"}, optional
        Print-then-cut art with a filter or mask: a picture of it, or the shapes without the effect.
        Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 300.

    Returns
    -------
    Svg
        The root of the cutter file.

    Raises
    ------
    ValueError
        If a print-then-cut document has no cut layer.

    Warns
    -----
    svgwriter.errors.ExportLossWarning
        For everything the file leaves out or changes: art on no piece, art trimmed to its cut line,
        gradients, pictures (Cricut Design Space takes none in SVG), pieces larger than Cricut prints,
        animation, hovers and links.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter._build import cutter_root
    >>> doc = svg.Document(96, 96)
    >>> _ = doc.circle(48, 48, 30, fill="tomato")
    >>> _ = doc.layer("Cut", operation="cut").circle(48, 48, 40, fill="none", stroke="magenta")
    >>> root = cutter_root(doc, "print-then-cut")
    >>> str(root.get("width")), [child.get("id") for child in root]
    ('1in', ['piece-1'])
    """
    from ...._internal._flat._flatten import flatten
    from ....model.elements.structure import Svg
    from ....model.transform.matrix import Matrix
    from ....model.units.lengths import Length
    from ._lines import lines_only, machine_lines

    print_art = cutter == "print-then-cut"
    if not dpi > 0:
        raise ValueError(f"dpi must be positive, not {dpi!r}")
    with reporting("svg"):
        _note_motion(document)
        source = document if print_art else lines_only(document)
        scale = dpi / PX_PER_INCH if print_art and fallback == "image" else None
        scene = flatten(source, handled=frozenset({"image"}), effect_scale=scale)
        lines = machine_lines(scene)
        if print_art and not lines.marked:
            raise ValueError("a print-then-cut file needs its cut lines on a cut layer: "
                             "svg.Layer(..., operation='cut') or doc.layer(name, operation='cut')")
        unit, per_pixel, scale = _units(document)
        out = Svg(width=Length(scene.width * per_pixel, unit), height=Length(scene.height * per_pixel, unit),
                  view_box=(0, 0, scene.width * scale, scene.height * scale))
        to_user = Matrix.scale(scale)
        if print_art:
            _print_then_cut(out, scene, lines, to_user)
        else:
            _cut_only(out, lines, to_user, CUT_LINE_MM * scale * PX_PER_INCH / MM_PER_INCH)
    return out


def _print_then_cut(out: Svg, scene: Scene, lines: MachineLines, to_user: Matrix) -> None:
    """One group per piece: its cut path filled white, then the art on it (draw lines too), strokes outlined."""
    found = pieces(lines.cuts)
    ids = {id(item) for item in (*lines.art, *lines.draws)}
    left = 0
    for entry in scene.painted():
        if isinstance(entry, tuple) or id(entry) in ids:
            left += not place(found, art_box(entry), entry)
    lost("art element on no cut piece left out", "art elements on no cut piece left out", left)
    lost("art element trimmed to its cut line", "art elements trimmed to their cut lines",
         sum(sum(piece.trimmed) for piece in found))
    lost("gradient printed as its average color (cutter apps take no gradients)",
         "gradients printed as their average colors (cutter apps take no gradients)",
         sum(1 for piece in found for entry in piece.art if not isinstance(entry, tuple) and entry.shading))
    lost("picture in the print art (Cricut Design Space takes no pictures in SVG; fallback='drop' draws effects "
         "as shapes)", "pictures in the print art (Cricut Design Space takes no pictures in SVG; fallback='drop' "
         "draws effects as shapes)", sum(1 for piece in found for entry in piece.art if isinstance(entry, tuple)))
    large = [PIECE_ID.format(number) for number, piece in enumerate(found, 1) if _too_large(piece)]
    lost(f"piece larger than Cricut prints then cuts ({PRINT_THEN_CUT_INCHES[0]} x {PRINT_THEN_CUT_INCHES[1]} in)",
         f"pieces larger than Cricut prints then cuts ({PRINT_THEN_CUT_INCHES[0]} x {PRINT_THEN_CUT_INCHES[1]} in)",
         len(large), large)
    from ....model.elements.structure import Group

    for number, piece in enumerate(found, 1):
        group = out.add(Group(id=PIECE_ID.format(number)))
        group.add(filled(piece.outline.transformed(to_user), CUT_BACKING, evenodd=True, id=CUT_ID.format(number)))
        trim = piece.cuts[0]
        for entry, trimmed in zip(piece.art, piece.trimmed, strict=True):
            if isinstance(entry, tuple):
                group.add(picture(entry[0], entry[1], to_user))
            else:
                group.add(*painted(entry, to_user, trim if trimmed else None))


def _cut_only(out: Svg, lines: MachineLines, to_user: Matrix, width: float) -> None:
    """The cut lines, a path per piece (closed lines filled even-odd, open ones stroked), then the draw lines."""
    from ....model.elements import Path
    from ....model.elements.structure import Group
    from ....model.pathdata.data import PathData
    from ._lines import is_closed

    for number, piece in enumerate(pieces(lines.cuts), 1):
        runs = piece.outline.transformed(to_user).subpaths()
        closed = PathData([command for run in runs if is_closed(run) for command in run])
        opened = PathData([command for run in runs if not is_closed(run) for command in run])
        if len(closed):
            out.add(filled(closed, CUT_INK, evenodd=True, id=CUT_ID.format(number)))
        if len(opened):
            out.add(Path(d=opened, fill="none", stroke=CUT_INK, stroke_width=width,
                         id=CUT_ID.format(number) if not len(closed) else None))
    if lines.draws:
        out.add(Group(*(Path(d=item.data.transformed(to_user), fill="none", stroke=CUT_INK, stroke_width=width)
                        for item in lines.draws), id=DRAW_ID))


def _units(document: Document) -> tuple[str, float, float]:
    """The unit of the cutter file's size, that unit per CSS pixel, and the file's user units per CSS pixel.

    A metric document is written in millimeters, one user unit per millimeter; any other in inches, its user
    units CSS pixels (96 per inch) as drawn.
    """
    unit = getattr(document.root.get("width"), "unit", None)
    if unit in METRIC_UNITS:
        return "mm", MM_PER_INCH / PX_PER_INCH, MM_PER_INCH / PX_PER_INCH
    return "in", 1 / PX_PER_INCH, 1.0


def _too_large(piece: Piece) -> bool:
    """Whether *piece* is larger than Cricut Design Space's print-then-cut area, either way round."""
    sides = sorted((piece.box.width / PX_PER_INCH, piece.box.height / PX_PER_INCH), reverse=True)
    return sides[0] > PRINT_THEN_CUT_INCHES[0] or sides[1] > PRINT_THEN_CUT_INCHES[1]


def _note_motion(document: Document) -> None:
    """Report the animation, hovers and links a cutter file, a still drawing, leaves out."""
    lost("animation dropped (the drawing as written)", "animations dropped (the drawing as written)",
         count_animations(document))
    lost("hover interaction dropped (resting state)", "hover interactions dropped (resting state)",
         count_hovers(document))
    lost("link dropped", "links dropped", count_links(document))
