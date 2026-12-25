"""
The unit side of a 3D node (:class:`NodeUnits`): which unit its numbers are in, its transform with any length
still kept, and settling into a world's unit when it joins one.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._kept import length_fields, settle
from ._units import into, kept, noted, pixels_in, reading_unit, scale_between

if TYPE_CHECKING:
    from .world import Node

__all__ = ["NodeUnits"]


class NodeUnits:
    """The unit side of a 3D node: which unit its numbers are in, its transform with any length still kept, and
    settling into a world's unit.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> post = scene3d.Node().translate("1cm", 0, 0)
    >>> _ = scene3d.World(unit="mm").add(post)
    >>> post.position.x
    10.0
    """

    _unit: str | None = None
    _t_split: np.ndarray | None = None
    _remake: Callable[[], Any] | None = None
    _REMADE: ClassVar[tuple[str, ...]] = ()
    """The fields a node made again in another unit takes from the new one."""
    _KEPT: ClassVar[tuple[tuple[str, str], ...]] = (("_t", "_t_split"),)
    """Each moved field (a matrix or a point) with the field keeping how much of its translation came from lengths."""
    _MOVED: ClassVar[tuple[str, ...]] = ()
    """Other fields a move may set, taken from its pixel run when the move is worked out twice."""

    if TYPE_CHECKING:
        parent: Node | None
        children: list[Node]
        _t: Matrix3D

    @property
    def unit(self) -> str | None:
        """The unit of this node's plain numbers when it sets one, else None: it uses its parent's.

        A :class:`~vecscript.scene3d.World` always sets one (``"px"`` unless given). A
        :class:`~vecscript.scene3d.Group3D` can set one (``Group3D(unit="mm")``), a model read with
        ``load(unit=)`` sets the file's, and a node moved from a world into one of another unit keeps its old
        unit, so it keeps its size: a view scales it into the world's unit.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> plate = scene3d.World(unit="mm").add(scene3d.box(80, 2, 50))
        >>> plate.unit is None, plate.parent.unit
        (True, 'mm')
        >>> scene3d.World().add(plate).unit, round(plate.bbox.width, 2)   # 80 mm in a world of pixels
        ('mm', 302.36)
        """
        return self._unit

    @property
    def t(self) -> Matrix3D:
        """The transform from this node's coordinates into its parent's, a :class:`~vecscript.Matrix3D`.

        Its numbers are in the unit of the parent's space; moves by lengths (``translate("2cm")``) made before the
        node is in a world read in pixels until it joins one.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Node().translate(1, 2, 3).t.values[3]
        1.0
        """
        split = self._t_split
        return self._t if split is None else kept(self._t, split)

    @t.setter
    def t(self, value: Matrix3D) -> None:
        self._t = value
        vars(self).pop("_t_split", None)

    def _space(self) -> str | None:
        """The unit of this node's own numbers: the nearest unit set at or above it, None outside any world."""
        node: Any = self
        while node is not None:
            if node._unit is not None:
                return node._unit
            node = vars(node).get("parent")
        return None

    def _outer_space(self) -> str | None:
        """The unit of the parent's numbers, which the node's transform is in (None when not known)."""
        parent = vars(self).get("parent")
        return None if parent is None else parent._space()

    def _map(self) -> Matrix3D:
        """The map into the parent: :attr:`t`, after the scale from this node's unit to the parent's when it sets
        another."""
        matrix = self.t
        own = self._unit
        parent = vars(self).get("parent")
        if own is None or parent is None:
            return matrix
        outer = parent._space() or reading_unit()
        if outer == own:
            return matrix
        scale = scale_between(own, outer)
        return matrix @ Matrix3D.scale(scale, scale, scale)

    def _to_parent(self) -> np.ndarray:
        """:meth:`_map` as a ``(4, 4)`` array."""
        return np.asarray(self._map())

    def _current(self) -> Any:
        """This node, or when its geometry came from lengths not settled yet, the same node made in the unit read now."""
        remake = self._remake
        if remake is None:
            return self
        noted()
        unit = reading_unit()
        fields = vars(self)
        if unit == fields["_made_in"]:
            return self
        made = fields.setdefault("_remade", {})
        twin = made.get(unit)
        if twin is None:
            with into(unit):
                twin = made[unit] = remake()
        return twin

    def _settle(self, own: str, outer: str) -> None:
        """Convert what this node kept: its transform into *outer* (its parent's unit), the rest into *own*."""
        fields = vars(self)
        for value_field, split_field in self._KEPT:
            split = fields.get(split_field)
            if split is not None:
                with into(outer):
                    value = kept(fields[value_field], split)
                del fields[split_field]
                setattr(self, value_field, value)
        for field in length_fields(type(self)):
            field.settle(self, own)
        remake = fields.get("_remake")
        if remake is not None:
            with into(own):
                twin = fields.get("_remade", {}).get(own) or remake()
            for name in type(self)._REMADE:
                setattr(self, name, vars(twin)[name])
            for name in ("_remake", "_remade", "_made_in", "_topology"):
                fields.pop(name, None)
        fields["_settled_in"] = (own, outer)

    def _joined(self, outer: str | None) -> None:
        """Take a new parent whose space is in *outer* (None outside any world), keeping this node's size and place
        when its numbers settled in another unit before, and settle it there."""
        fields = vars(self)
        was = fields.get("_settled_in")
        if was is not None:
            own, before = was
            if before != outer:
                self._keep_position(before)
            if self._unit is None and own != outer:
                self._unit = own
                fields["_pinned"] = True
            elif fields.get("_pinned") and self._unit == outer:
                self._unit = None
                del fields["_pinned"]
        if outer is not None:
            settle(self, outer)  # type: ignore[arg-type]

    def _keep_position(self, unit: str) -> None:
        """Turn the translation, whose plain numbers are in *unit*, into lengths, to settle in the new parent's unit."""
        matrix = np.array(self._t.values, dtype=float).reshape(4, 4)
        split = self._t_split
        lengths = (matrix[:3, 3] - (0.0 if split is None else split)) * pixels_in(unit)
        if split is not None:
            lengths = lengths + split
        matrix[:3, 3] = lengths
        self._t = Matrix3D.from_array(matrix)
        vars(self)["_t_split"] = lengths


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
