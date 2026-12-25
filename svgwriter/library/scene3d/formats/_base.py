"""
:class:`MeshFormat`, the base of every 3D model file format, the file a node was read from, and
:func:`load`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar

from .._files import by_suffix, detect, fingerprint, inside, made
from .._units import unit_name

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from ....types import PathLike
    from ..materials import Material
    from ..world import Node

__all__ = ["MeshFormat", "MeshSource", "load"]


class MeshFormat:
    """A 3D model file format: how to tell its files, read them into nodes and write nodes out.

    Subclass it, define :meth:`read`, :meth:`write` or both, and register the class with
    ``@svg.registry.mesh_format(name=...)``; :func:`~svgwriter.scene3d.load`, ``node.save`` and
    ``node.export`` find it by name, by file extension or, for reading, from the content (:meth:`recognizes`).

    Attributes
    ----------
    extensions : tuple of str
        File extensions that pick the format, lower case with the dot (``(".stl",)``).
    mime : str or None
        The files' MIME type (``"model/stl"``), None when the format has none.
    binary : bool
        Whether the files are binary (otherwise text in UTF-8).
    priority : int
        Where :meth:`recognizes` comes when the content picks the format: higher is asked first, so a magic
        number wins over a guess from the line shapes.

    See Also
    --------
    load : Read a model file.

    Examples
    --------
    A format of one triangle per line, nine numbers each:

    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> @svg.registry.mesh_format(name="tri")
    ... class Triangles(scene3d.MeshFormat):
    ...     extensions = (".tri",)
    ...     binary = False
    ...     def read(self, data, *, files=None):
    ...         corners = np.array(data.split(), dtype=float).reshape(-1, 3)
    ...         return scene3d.Mesh(corners, np.arange(len(corners)).reshape(-1, 3))
    ...     def write(self, node, *, name=None, **options):
    ...         return "".join(" ".join(map(str, row)) + "\\n" for row in node.vertices[node.faces].reshape(-1, 9)).encode()
    >>> scene3d.load(b"0 0 0 1 0 0 0 1 0", format="tri").vertices.shape
    (3, 3)
    >>> scene3d.Mesh(np.eye(3), [[0, 1, 2]]).export("tri")
    b'1.0 0.0 0.0 0.0 1.0 0.0 0.0 0.0 1.0\\n'
    >>> _ = svg.registry.mesh_format.unregister("tri")
    """

    extensions: ClassVar[tuple[str, ...]] = ()
    mime: ClassVar[str | None] = None
    binary: ClassVar[bool] = True
    priority: ClassVar[int] = 0

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {', '.join(self.extensions) or 'format'}>"

    @property
    def readable(self) -> bool:
        """Whether the format defines :meth:`read`."""
        return type(self).read is not MeshFormat.read

    @property
    def writable(self) -> bool:
        """Whether the format defines :meth:`write`."""
        return type(self).write is not MeshFormat.write

    def recognizes(self, data: bytes) -> bool:
        """Whether *data* looks like this format, from its magic number or header; False unless overridden.

        Look at the head only and stay conservative: a false positive hides the right format.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.formats.get("glb")().recognizes(b"glTF\\x02\\x00\\x00\\x00"), scene3d.formats.get("glb")().recognizes(b"solid")
        (True, False)
        """
        return False

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        """The nodes a file holds: a :class:`~svgwriter.scene3d.Mesh`, or a group of them.

        Parameters
        ----------
        data : bytes
            The file contents.
        files : callable, optional
            Reads a file the model names beside it (a material library, a buffer) from its relative name;
            raises ``FileNotFoundError`` when there is none, as when the model was given as bytes.
            Defaults to None, no such files.

        Returns
        -------
        Node
            The model.

        Raises
        ------
        ValueError
            If the data is not a valid file of the format.
        """
        raise TypeError(f"{type(self).__name__} files can't be read; the format only writes them")

    def write(self, node: Node, *, name: str | None = None, **options: Any) -> bytes:
        """The file holding *node* and everything below it, as seen from *node*'s parent.

        Parameters
        ----------
        node : Node
            What to write; hidden nodes are left out.
        name : str, optional
            The stem the main file is saved under: formats that put parts in files beside it (an OBJ's
            material library) name them from it and :meth:`companions` returns them. Defaults to None, one
            file on its own.
        **options
            The format's own options (``ascii=True``).

        Returns
        -------
        bytes
            The file contents.
        """
        raise TypeError(f"{type(self).__name__} files can't be written; the format only reads them")

    def companions(self, node: Node, *, name: str, **options: Any) -> dict[str, bytes]:
        """The files :meth:`write` names beside the main one, by relative name; none unless overridden.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.formats.get("stl")().companions(scene3d.box(), name="part")
        {}
        """
        return {}


@dataclass(frozen=True)
class MeshSource:
    """The file a node was read from, kept so it can be written back unchanged.

    Attributes
    ----------
    data : bytes
        The file contents.
    format : str
        The registered name of its format (``"glb"``).
    files : Mapping of str to bytes
        Files beside it that the model named and that were read, by their relative names.
    name : str or None
        The file's name, or None when the model was read from bytes.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> part = scene3d.load(scene3d.box().export("stl"))
    >>> part.source.format, len(part.source.data)
    ('stl', 684)
    """

    data: bytes = field(repr=False)
    format: str
    files: Mapping[str, bytes] = field(default_factory=lambda: MappingProxyType({}), repr=False)
    name: str | None = None


def load(source: PathLike | bytes, format: str | None = None, *, material: Material | str | None = None,
         unit: str | None = None) -> Node:
    """Read a 3D model file: a :class:`~svgwriter.scene3d.Mesh` when it holds one, else a
    :class:`~svgwriter.scene3d.Group3D` of its parts with their names and transforms.

    Parameters
    ----------
    source : path or bytes
        The file, or its contents.
    format : str, optional
        A name of ``svg.registry.mesh_format`` (``"glb"``, ``"gltf"``, ``"obj"``, ``"stl"``, ``"ply"``,
        ``"off"``). Defaults to None: the file extension, else the content, picks it.
    material : Material or str, optional
        Paint every mesh with this material instead of the file's colors. Defaults to None, the file's.
    unit : str, optional
        The unit of the file's numbers, made the model's own :attr:`~svgwriter.scene3d.Node.unit` so it keeps
        its real size in a world of any unit: ``"m"`` for glTF files (the format's unit), most often ``"mm"``
        for STL, OBJ, PLY and OFF files, which say none. Defaults to None: the numbers are plain numbers in the
        unit of the world the model joins.

    Returns
    -------
    Node
        The model. Its :attr:`~svgwriter.scene3d.Node.source` keeps the file, so saving it unchanged in
        the same format writes the same bytes.

    Raises
    ------
    ValueError
        If the format can't be told from the extension or the content, the file is damaged, or *unit* names no
        world unit.
    UnknownNameError
        If *format* is not a registered name.
    FileNotFoundError
        If the file, or a file it names beside it, is missing.

    See Also
    --------
    Node.save : Write a model file.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> part = scene3d.load(scene3d.box().export("glb"))
    >>> type(part).__name__, part.vertices.shape, len(part.faces)
    ('Mesh', (8, 3), 12)
    >>> part.export("glb") == part.source.data
    True

    A glTF model in metres, placed in a world in millimetres at its real size:

    >>> part = scene3d.load(scene3d.box(0.2, 0.1, 0.1).export("glb"), unit="m")
    >>> round(scene3d.World(unit="mm").add(part).bbox.width, 3)   # glTF keeps 32-bit numbers
    200.0
    """
    if unit is not None:
        unit = unit_name(unit)
    from ..materials import as_material
    from ..mesh import Mesh

    folder: Path | None = None
    label: str | None = None
    if isinstance(source, (bytes, bytearray, memoryview)):
        data = bytes(source)
        suffix = ""
    else:
        path = Path(os.fspath(source))
        data = path.read_bytes()
        folder, label, suffix = path.parent, path.name, path.suffix.lower()
    chosen = format or by_suffix(suffix, "read") or detect(data, label)
    reader = made(chosen)
    if not reader.readable:
        raise ValueError(f"{chosen} files can't be read; the format only writes them")
    seen: dict[str, bytes] = {}

    def files(name: str) -> bytes:
        if folder is None:
            raise FileNotFoundError(f"the model names {name!r} beside it; load it from its path to read that file")
        found = inside(folder, name).read_bytes()
        seen[name] = found
        return found

    node = reader.read(data, files=files)
    if unit is not None:
        node._unit = unit
    if material is not None:
        paint = as_material(material)
        for item in node.walk():
            if isinstance(item, Mesh):
                item.material = paint
    node._source = (MeshSource(data, chosen, MappingProxyType(seen), label), fingerprint(node))
    return node


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
