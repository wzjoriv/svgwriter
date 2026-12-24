"""
Several runs of a text's characters picked together: ``text[[0, 3, 5]]``, a mask or ``text[::2]``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator, Sequence
from typing import TYPE_CHECKING, Any

from ...._internal._pictured import Pictured
from ._character import CharacterRange

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....types import FontKerning, FontVariantLigatures, LengthLike, PaintLike
    from ...pathdata.data import BBox
    from .._accessors import PathEffects, SelectionEffects, SelectionInteractions
    from .._motion import Motion
    from ..shapes import Path
    from ._text import Text

__all__ = ["CharacterSelection", "SelectionMotion", "runs_of"]


def runs_of(positions: Sequence[int]) -> list[tuple[int, int]]:
    """Sorted, merged ``[first, last + 1)`` runs of character positions."""
    runs: list[tuple[int, int]] = []
    for position in sorted(set(positions)):
        if runs and runs[-1][1] == position:
            runs[-1] = (runs[-1][0], position + 1)
        else:
            runs.append((position, position + 1))
    return runs


class SelectionMotion:
    """``selection.animate``: each animation runs on the layer of every run of the selection.

    Every :attr:`Element.animate <svgwriter.model.elements.Element.animate>` preset is here with its own
    arguments; each call returns this object to chain.

    Parameters
    ----------
    motions : sequence of Motion
        The presets of each run's layer.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 40)
    >>> line = doc.text("Hello world", x=0, y=30)
    >>> _ = line[[0, 6]].animate.fade_in(1).spin(2)
    >>> [[child.tag for child in layer.children if not isinstance(child, str) and child.tag.startswith("anim")]
    ...  for layer in (line[0:1].isolate(), line[6:7].isolate())]
    [['animate', 'animateTransform'], ['animate', 'animateTransform']]
    """

    __slots__ = ("motions",)

    def __init__(self, motions: Sequence[Motion]) -> None:
        self.motions: tuple[Motion, ...] = tuple(motions)

    def __call__(self, name: str, /, *args: Any, **options: Any) -> SelectionMotion:
        """Run the animation registered as *name* on every run: ``sel.animate("fade_in", 1)``."""
        for motion in self.motions:
            motion(name, *args, **options)
        return self

    def __getattr__(self, name: str) -> Callable[..., SelectionMotion]:
        if name.startswith("_"):
            raise AttributeError(name)
        methods = [getattr(motion, name) for motion in self.motions]

        @functools.wraps(methods[0] if methods else self.__call__)
        def run(*args: Any, **options: Any) -> SelectionMotion:
            for method in methods:
                method(*args, **options)
            return self

        return run

    def __dir__(self) -> list[str]:
        from .._motion import Motion

        return sorted(name for name in dir(Motion) if not name.startswith("_"))

    def __repr__(self) -> str:
        return f"SelectionMotion(runs={len(self.motions)})"


class CharacterSelection:
    """Characters picked by a list, a mask or a stepped slice, as contiguous :class:`CharacterRange` runs.

    Setting a presentation attribute sets it on every run, so each run becomes a styled ``<tspan>``.

    Parameters
    ----------
    ranges : sequence of CharacterRange
        The runs, in text order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> t = svg.text("Hello", x=0, y=20)
    >>> t[[0, 1, 4]].fill = "red"
    >>> str(t)
    '<text x="0" y="20"><tspan fill="red">He</tspan>ll<tspan fill="red">o</tspan></text>'
    >>> t[[True, False, True, False, True]].chars
    'Hlo'
    """

    __slots__ = ("ranges",)

    fill: PaintLike
    stroke: PaintLike
    stroke_width: LengthLike
    opacity: float
    fill_opacity: float
    stroke_opacity: float
    font_family: str
    font_size: LengthLike
    font_weight: str | int
    font_style: str
    font_kerning: FontKerning
    font_variant_ligatures: FontVariantLigatures
    text_decoration: str
    letter_spacing: LengthLike
    baseline_shift: LengthLike | str

    def __svgwriter__(self) -> Any:
        """The owning text with the selected characters highlighted (``doc.add(text[[0, 2]])``, notebook display)."""
        from ...._internal._handle_previews import characters_picture

        if not self.ranges:
            from ...._internal._previews import _group

            return _group()
        return characters_picture(self.ranges[0].text, [(run.start, run.stop) for run in self.ranges], repr(self))

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    def __init__(self, ranges: Sequence[CharacterRange]) -> None:
        object.__setattr__(self, "ranges", tuple(ranges))

    @classmethod
    def of(cls, text: Text, positions: Sequence[int], bounds: Sequence[int]) -> CharacterSelection:
        """The selection of character *positions* (cluster indices) of *text*."""
        return cls([CharacterRange(text, bounds[start], bounds[stop]) for start, stop in runs_of(positions)])

    @property
    def chars(self) -> str:
        """The selected characters, in text order."""
        return "".join(run.chars for run in self.ranges)

    def __len__(self) -> int:
        return sum(len(run) for run in self.ranges)

    def __iter__(self) -> Iterator[CharacterRange]:
        return iter(self.ranges)

    def __setattr__(self, name: str, value: Any) -> None:
        for run in self.ranges:
            setattr(run, name, value)

    @property
    def effect(self) -> SelectionEffects:
        """Effects on every run: ``sel.effect.neon()`` or ``sel.effect("neon")``; each returns the selection.

        Returns
        -------
        SelectionEffects
            The effects, bound to these runs.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> picked = line[[0, 6]]
        >>> picked.effect.neon(animate=False) is picked.effect("ice", animate=False) is picked
        True
        """
        from .._accessors import SelectionEffects

        return SelectionEffects(self)

    @property
    def animate(self) -> SelectionMotion:
        """Animation presets on every run: ``sel.animate.fade_in(1)``; each run moves onto a layer of its own.

        Returns
        -------
        SelectionMotion
            The presets, run on the layer of every run.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> _ = line[[0, 6]].animate.fade_in(1)
        >>> [layer.children[-1].tag for layer in (line[0:1].isolate(), line[6:7].isolate())]
        ['animate', 'animate']
        """
        return SelectionMotion([run.animate for run in self.ranges])

    @property
    def interact(self) -> SelectionInteractions:
        """Interaction presets on every run: ``sel.interact.hover(fill="tomato")``; each returns the selection.

        Returns
        -------
        SelectionInteractions
            The presets, applied to the layer of every run.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> picked = line[[0, 6]]
        >>> picked.interact.hover(fill="tomato") is picked
        True
        """
        from .._accessors import SelectionInteractions

        return SelectionInteractions(self)

    @property
    def path_effect(self) -> PathEffects:
        """Path effects on the outline of every selected character (:meth:`to_path`); each returns a new path.

        Returns
        -------
        PathEffects
            The path effects, bound to the selection's outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.text("Hello world", x=0, y=30, font_size=20)
        >>> line[[0, 6]].path_effect.roughen(seed=1).tag
        'path'
        """
        return self.to_path().path_effect

    def to_path(self, **kwargs: Any) -> Path:
        """The outlines of every selected character as one ``<path>``, styled like the first run.

        Parameters
        ----------
        **kwargs
            Attributes set on the path.

        Returns
        -------
        Path
            The outline path, with the text's transform baked in.

        Raises
        ------
        ValueError
            If the selection is empty.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.text("Hello", x=0, y=20, fill="red")[[0, 4]].to_path().get("fill")
        'red'
        """
        from ...pathdata.data import PathData

        if not self.ranges:
            raise ValueError("the selection is empty, so it has no outline")
        text = self.ranges[0].text
        boxes = [box for run in self.ranges for box in run._boxes()]
        data = sum((box.placed(color_glyphs=True) for box in boxes), PathData()).transformed(text.matrix)
        path = text._styled_path(data, boxes[0].source if boxes else None, authored=True)
        path.update(**kwargs)
        return path

    @property
    def bbox(self) -> BBox:
        """Tight box around every selected character, in the text's parent coordinates.

        Returns
        -------
        BBox
            The box; :attr:`BBox.empty` when no selected character has an outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.text("Hello", x=0, y=20, font_size=20)
        >>> line[[0, 4]].bbox.width > line[0].bbox.width
        True
        """
        from ...pathdata.data import BBox

        boxes = [run.bbox for run in self.ranges]
        return functools.reduce(lambda total, box: total.union(box), boxes) if boxes else BBox.empty_at()

    def translate(self, dx: float, dy: float = 0.0) -> Self:
        """Move only the selected characters, as :meth:`CharacterRange.translate` does for each run.

        Parameters
        ----------
        dx : float
            Horizontal shift in user units.
        dy : float, optional
            Vertical shift in user units. Defaults to 0.

        Returns
        -------
        CharacterSelection
            This selection, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("abc", x=0, y=10)
        >>> _ = t[[0, 2]].translate(0, -4)
        >>> t.dy
        (-4.0, 4.0, -4.0)
        """
        for run in self.ranges:
            run.translate(dx, dy)
        return self

    def rotate(self, degrees: float) -> Self:
        """Rotate each selected character about its own baseline origin.

        Parameters
        ----------
        degrees : float
            Rotation to add, clockwise in degrees.

        Returns
        -------
        CharacterSelection
            This selection, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> t = svg.text("abc", x=0, y=10)
        >>> _ = t[[0, 2]].rotate(20)
        >>> t.rotate_
        (20.0, 0.0, 20.0)
        """
        for run in self.ranges:
            run.rotate(degrees)
        return self

    def isolate(self) -> list[Text]:
        """Move each run onto its own copy of the text, as :meth:`CharacterRange.isolate` does, and return the copies.

        Returns
        -------
        list of Text
            One copy per run, in text order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> [layer.tag for layer in line[[0, 6]].isolate()]
        ['text', 'text']
        """
        return [run.isolate() for run in self.ranges]

    def __repr__(self) -> str:
        return f"CharacterSelection({self.chars!r}, runs={len(self.ranges)})"
