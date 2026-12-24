"""
Isolating characters of a ``<text>`` on a layer of their own, and the effects, animations, interactions and
path effects of a character range.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import FOLLOWERS, ISOLATED_LAYERS, ISOLATION_HIDE
from ._textlayout import collect

if TYPE_CHECKING:
    from ...pathdata.data import BBox
    from .._accessors import Interactions, PathEffects, TextEffects
    from .._motion import Motion
    from ..shapes import Path
    from ._text import Text

__all__ = ["RangeEffects", "hidden", "hide", "isolate", "visible_bbox"]

HIDDEN = "hidden"


def hidden(char: Any) -> bool:
    """Whether *char* (from ``collect``) sits in a ``visibility="hidden"`` element."""
    return any(str(element.get("visibility", "")) == HIDDEN for element in char.chain)


def hide(text: Text, start: int, stop: int) -> None:
    """Wrap characters ``[start, stop)`` of *text* in ``visibility="hidden"`` spans, one per run they cross.

    Hidden characters keep their advance, so the rest of the line does not move. Characters that are
    already hidden are left alone.
    """
    from ._character import CharacterRange

    chars = collect(text)
    runs: list[tuple[int, int]] = []
    for index in range(start, stop):
        if hidden(chars[index]):
            continue
        key = (id(chars[index].chain[0]), chars[index].child)
        if runs and index == runs[-1][1] and (id(chars[runs[-1][0]].chain[0]), chars[runs[-1][0]].child) == key:
            runs[-1] = (runs[-1][0], index + 1)
        else:
            runs.append((index, index + 1))
    for first, last in reversed(runs):
        CharacterRange(text, first, last).wrap(visibility=HIDDEN).__dict__[ISOLATION_HIDE] = True


def _unhide(layer: Text) -> None:
    """Remove the hiding spans an earlier isolation put on *layer*, a copy of the text; user spans stay."""
    for element in list(layer.iter()):
        if element.__dict__.get(ISOLATION_HIDE) and element.parent is not None:
            owner = element.parent
            at = owner.children.index(element)
            for child in element.children:
                if not isinstance(child, str):
                    child.parent = owner
            owner.children[at:at + 1] = element.children
            merged: list[Any] = []
            for child in owner.children:
                if merged and isinstance(child, str) and isinstance(merged[-1], str):
                    merged[-1] += child
                else:
                    merged.append(child)
            owner.children[:] = merged


def visible_bbox(text: Text) -> BBox | None:
    """Tight local box of the characters of *text* that are not in a ``visibility="hidden"`` span."""
    from ...pathdata.data import PathData

    shown = [not any(str(element.get("visibility", "")) == HIDDEN for element in char.chain) for char in collect(text)]
    data = sum((box.placed() for box, keep in zip(text.glyph_boxes(), shown, strict=False) if keep), PathData())
    return data.bbox if len(data) else None


def isolate(text: Text, start: int, stop: int) -> Text:
    """Move characters ``[start, stop)`` of *text* onto a copy placed just above it, and return the copy.

    The same range isolated again gives the same layer. A text without a parent keeps the layer and places it
    right after itself when it joins one.
    """
    parent = text.parent
    pending = text.__dict__.setdefault(FOLLOWERS, []) if parent is None else None
    layers = text.__dict__.setdefault(ISOLATED_LAYERS, {})
    layer = layers.get((start, stop))
    if layer is not None and (any(item is layer for item in pending) if pending is not None
                              else layer.parent is parent):
        return layer  # type: ignore[no-any-return]
    layer = text.clone()
    for element in layer.iter():
        element.attributes.pop("id", None)
    _unhide(layer)  # the copy shows its own range, not what other layers took
    for (first, last), earlier in layers.items():  # a later range wins where ranges overlap
        if max(first, start) < min(last, stop):
            hide(earlier, max(first, start), min(last, stop))
    count = len(collect(text))
    hide(layer, stop, count)
    hide(layer, 0, start)
    hide(text, start, stop)
    if pending is not None:
        pending.append(layer)
    else:
        parent.insert(parent.children.index(text) + 1, layer)  # type: ignore[union-attr]
    layers[(start, stop)] = layer
    return layer


class RangeEffects:
    """``isolate``, ``effect``, ``animate``, ``interact`` and ``path_effect`` for character handles; mixed into
    :class:`~svgwriter.CharacterRange`."""

    __slots__ = ()

    text: Text
    start: int
    stop: int

    if TYPE_CHECKING:
        def to_path(self, **kwargs: Any) -> Path: ...

    def isolate(self) -> Text:
        """Move these characters onto a copy of the text placed just above it, and return the copy.

        The copy shows only these characters and the original hides them, both with
        ``visibility="hidden"`` so every character keeps its place. Filters, paint and animations set
        on the copy then reach exactly these characters, and everything stays live text.

        Isolating the same characters again returns the same copy. On a text that has no parent yet, the
        copy waits and joins the parent right after the text.

        Returns
        -------
        Text
            The copy, placed right after the text in its parent.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> layer = line[6:11].isolate()
        >>> layer.filter = svg.filters.blur(1)
        >>> str(line)
        '<text x="0" y="30">Hello <tspan visibility="hidden">world</tspan></text>'
        >>> layer.children[0].get("visibility")
        'hidden'
        """
        return isolate(self.text, self.start, self.stop)

    @property
    def effect(self) -> TextEffects:
        """Effects on these characters only: ``text[a:b].effect.ice()`` or ``text[a:b].effect("ice")``.

        The characters move onto a layer of their own (see :meth:`isolate`) and the effect styles that
        layer, which each preset returns. The built-in effects are ``fire``, ``ice``, ``smoke``, ``metal``,
        ``wind``, ``snow``, ``neon``, ``glass``, ``embossed_metal``, ``sticker``, ``retro_print`` and ``spotlight_sweep``;
        every filter preset and the ones registered with :data:`svgwriter.registry.effect` appear too.

        Returns
        -------
        TextEffects
            The effects, bound to these characters.

        Raises
        ------
        UnknownNameError
            From the call form, if no effect has that name; the message suggests the closest names.

        See Also
        --------
        svgwriter.library.effects : The built-in effects.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(240, 50)
        >>> line = doc.text("into the cold night", x=0, y=36, font_size=24)
        >>> layer = line[9:13].effect("ice", animate=False)
        >>> layer.get("filter") is not None
        True
        >>> line[14:19].effect.fire(animate=False).tag
        'text'
        """
        from .._accessors import TextEffects

        return TextEffects(self)

    @property
    def animate(self) -> Motion:
        """Animation presets for these characters only: ``text[a:b].animate.fade_in(1).spin(2)``.

        The characters move onto a layer of their own (see :meth:`isolate`) and the presets animate that layer,
        so the rest of the text stays still. The layer's anchor is the middle of the characters it shows, so
        ``spin``, ``grow``, ``pulse`` and the wipes work about the range itself. Per-frame animations (``text[a:b].animate.bob()``) attach the layer to the
        scene owning the text.

        Returns
        -------
        Motion
            The presets of the layer; each returns it to chain.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> motion = line[6:11].animate.fade_in(1)
        >>> motion.element.children[-1].tag, motion.element is line[6:11].isolate()
        ('animate', True)
        """
        return self.isolate().animate  # type: ignore[no-any-return]

    @property
    def interact(self) -> Interactions[Text]:
        """Interaction presets for these characters only: ``text[a:b].interact.hover(fill="tomato")``.

        The characters move onto a layer of their own (see :meth:`isolate`), which the pointer reaches; each
        preset returns that layer.

        Returns
        -------
        Interactions
            The presets, bound to the layer.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> line = doc.text("Hello world", x=0, y=30)
        >>> layer = line[6:11].interact.hover(fill="tomato")
        >>> ":hover { fill:tomato !important }" in doc.to_string()
        True
        """
        return self.isolate().interact  # type: ignore[no-any-return]

    @property
    def path_effect(self) -> PathEffects:
        """Path effects on these characters' outlines: ``text[a:b].path_effect.roughen(seed=1)``.

        Each effect returns a new ``<path>`` made from :meth:`to_path`; the text is not changed.

        Returns
        -------
        PathEffects
            The path effects, bound to the outline of these characters.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.text("Hello world", x=0, y=30, font_size=20)
        >>> line[0:5].path_effect.roughen(seed=1).tag
        'path'
        """
        return self.to_path().path_effect
