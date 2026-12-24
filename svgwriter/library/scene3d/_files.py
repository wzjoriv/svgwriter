"""
Reading and writing 3D model files for nodes through ``svg.registry.mesh_format``: finding the format, the
files beside a model, and telling whether a node read from a file is still as read.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._presets import MESH_FORMATS

if TYPE_CHECKING:
    from ...types import PathLike
    from .formats import MeshFormat, MeshSource
    from .world import Node

__all__ = ["by_suffix", "detect", "export_node", "fingerprint", "inside", "made", "save_node", "source_of"]


def save_node(node: Node, path: PathLike, format: str | None = None, **options: Any) -> Path:
    """Write *node* to *path* and any files it names beside it; ``Node.save`` calls it.

    Examples
    --------
    >>> import os, tempfile
    >>> from svgwriter import scene3d
    >>> folder = tempfile.mkdtemp()
    >>> from svgwriter.library.scene3d._files import save_node
    >>> save_node(scene3d.box(), os.path.join(folder, "box.ply")).name
    'box.ply'
    """
    target = Path(os.fspath(path))
    chosen = format or by_suffix(target.suffix.lower(), "write") or by_suffix(target.suffix.lower(), "read")
    if chosen is None:
        raise ValueError(f"can't tell the 3D format of {target.name!r} from its extension; pass format= "
                         f"(one of {', '.join(map(repr, _names('write')))})")
    writer = _writer(chosen)
    source = node.source
    if source is not None and source.format == chosen and not options:
        written = {target.name: source.data, **source.files}
    else:
        written = {target.name: writer.write(node, name=target.stem, **options),
                   **writer.companions(node, name=target.stem, **options)}
    for name, content in written.items():
        place = inside(target.parent, name)
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_bytes(content)
    return target


def export_node(node: Node, format: str, **options: Any) -> bytes:
    """*node* as the contents of a model file; ``Node.export`` calls it.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d._files import export_node
    >>> export_node(scene3d.box(), "stl", ascii=True)[:5]
    b'solid'
    """
    source = node.source
    if source is not None and source.format == format and not options:
        return source.data
    return _writer(format).write(node, **options)


def source_of(node: Node) -> MeshSource | None:
    """The file *node* was read from while it is as read, else None; ``Node.source`` calls it."""
    kept = node._source
    if kept is None:
        return None
    source, printed = kept
    return source if fingerprint(node) == printed else None


def made(name: str) -> MeshFormat:
    """A new instance of the format registered as *name*.

    Raises
    ------
    UnknownNameError
        If no format has the name.
    TypeError
        If the entry is not a :class:`~svgwriter.scene3d.MeshFormat` subclass.

    Examples
    --------
    >>> made("stl").extensions
    ('.stl',)
    """
    from .formats import MeshFormat

    kind = MESH_FORMATS.get(name)
    if not (isinstance(kind, type) and issubclass(kind, MeshFormat)):
        raise TypeError(f"mesh format {name!r} is {kind!r}, not a MeshFormat subclass")
    return kind()


def by_suffix(suffix: str, way: str) -> str | None:
    """The name of the first format that reads (*way* ``"read"``) or writes files ending in *suffix*, else None.

    Examples
    --------
    >>> by_suffix(".glb", "write"), by_suffix(".off", "write"), by_suffix(".off", "read")
    ('glb', None, 'off')
    """
    if not suffix:
        return None
    return next((name for name in _names(way) if suffix in made(name).extensions), None)


def detect(data: bytes, label: str | None) -> str:
    """The name of the readable format that recognizes *data*, highest priority first.

    Raises
    ------
    ValueError
        If none does; the message names *label* (the file name) when given.

    Examples
    --------
    >>> detect(b"ply\\nformat ascii 1.0\\n", None)
    'ply'
    """
    readers = sorted(((name, made(name)) for name in _names("read")), key=lambda pair: -pair[1].priority)
    found = next((name for name, reader in readers if reader.recognizes(data)), None)
    if found is None:
        what = repr(label) if label else "these bytes"
        raise ValueError(f"can't tell the 3D format of {what}; pass format= (one of {', '.join(map(repr, _names('read')))})")
    return found


def inside(folder: Path, name: str) -> Path:
    """*name*, a relative path a model file gives, resolved under *folder*.

    Raises
    ------
    ValueError
        If the path is absolute, a URL, or reaches outside *folder*.

    Examples
    --------
    >>> from pathlib import Path
    >>> inside(Path("models"), "parts/wheel.bin").parts[-2:]
    ('parts', 'wheel.bin')
    """
    from urllib.parse import unquote

    relative = unquote(name)
    if ":" in relative or relative.startswith(("/", "\\")):
        raise ValueError(f"model files name files beside them by relative paths only, got {name!r}")
    base = folder.resolve()
    place = (base / relative).resolve()
    if not place.is_relative_to(base):
        raise ValueError(f"{name!r} reaches outside the model's folder")
    return place


def fingerprint(node: Node) -> tuple[Any, ...]:
    """What *node* and everything below it are now, compared to tell whether they changed since reading.

    Arrays count by identity (mesh arrays are read-only, so a change makes a new one), materials by their
    settings, everything else by value; links and caches are left out.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> cube = scene3d.box()
    >>> before = fingerprint(cube)
    >>> fingerprint(cube) == before, fingerprint(cube.translate(1, 0, 0)) == before
    (True, False)
    """
    from .materials import Material

    def plain(value: Any) -> Any:
        if isinstance(value, Material):
            return (id(value), type(value), tuple(sorted((key, repr(item)) for key, item in vars(value).items())))
        if hasattr(value, "__array__") and not hasattr(value, "values"):
            return id(value)
        return repr(value)

    return tuple((type(item), tuple(sorted((key, plain(value)) for key, value in vars(item).items()
                                           if key not in _UNTRACKED)), len(item.children)) for item in node.walk())


def _writer(name: str) -> MeshFormat:
    writer = made(name)
    if not writer.writable:
        raise ValueError(f"{name} files can't be written; the format only reads them "
                         f"(written: {', '.join(map(repr, _names('write')))})")
    return writer


def _names(way: str) -> list[str]:
    return [name for name in MESH_FORMATS.list() if getattr(made(name), "readable" if way == "read" else "writable")]


_UNTRACKED = frozenset({"parent", "children", "_source", "_pieces"})
"""Node attributes that are links or caches, not what the node is."""


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
