"""
A world and its camera as plain data, so a saved :class:`~vecscript.scene3d.View3D` opens as a live view.

The data is JSON-ready: nodes nest as dicts (kind, name, transform, children), meshes keep their vertices
and faces as flat lists, or as compressed base64 bytes once they are large (smooth shading worked out from the
faces is saved as its crease angle and worked out again on opening), and materials are listed once
and named by the registry name of their class. A camera inside the world is saved as the path to it.
"""

from __future__ import annotations

import base64
import zlib
from typing import TYPE_CHECKING, Any

import numpy as np

from ...model.color import Color
from ...model.transform.matrix3d import Matrix3D
from ._constants import CREASE_ANGLE, DEFAULT_UNIT, SAVED_COMPRESSION_LEVEL, SAVED_INLINE_VALUES
from ._units import unit_name

if TYPE_CHECKING:
    from .camera import Camera
    from .materials import Material
    from .world import Node

__all__ = ["camera_data", "material_data", "node_data", "read_camera", "read_material", "read_node", "read_value",
           "value_data"]

_IDENTITY: tuple[float, ...] = Matrix3D().values
_FLOAT: str = "<f8"
_INDEX_TYPES: tuple[str, ...] = ("<u1", "<u2", "<u4", "<u8")
_RENAMED_STATE: dict[str, str] = {"priority": "render_order"}
"""Material state names of older files, read under their current names."""


def _kinds() -> dict[str, type]:
    from .camera import OrthographicCamera, PerspectiveCamera
    from .label import Label3D
    from .layout import Arc3D, Grid3D, Stack3D
    from .mesh import Mesh
    from .world import Group3D, Node, World

    return {"node": Node, "group": Group3D, "world": World, "mesh": Mesh, "perspective": PerspectiveCamera,
            "orthographic": OrthographicCamera, "stack": Stack3D, "grid": Grid3D, "arc": Arc3D,
            "label": Label3D}


def value_data(value: Any) -> Any:
    """A color or plain attribute value as JSON data (colors as ``{"rgba": [...]}``, tuples as lists).

    Raises
    ------
    TypeError
        If the value is not a number, text, boolean, None, color or tuple of numbers.

    Examples
    --------
    >>> from vecscript.model.color import Color
    >>> value_data(Color(1, 0, 0)), value_data("accent"), value_data((1, 2))
    ({'rgba': [1.0, 0.0, 0.0, 1.0]}, 'accent', {'tuple': [1, 2]})
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Color):
        if value._icc is not None:
            raise TypeError("ICC colors can't be saved in a 3D view")
        return {"rgba": [float(value.r), float(value.g), float(value.b), float(value.a)]}
    if isinstance(value, tuple) and all(isinstance(item, (int, float)) for item in value):
        return {"tuple": list(value)}
    raise TypeError(f"{type(value).__name__} values can't be saved in a 3D view")


def read_value(data: Any) -> Any:
    """The value :func:`value_data` saved.

    Examples
    --------
    >>> read_value({"rgba": [1, 0, 0, 1]}).rgb, read_value({"tuple": [1, 2]})
    ((1.0, 0.0, 0.0), (1, 2))
    """
    if isinstance(data, dict):
        if "rgba" in data:
            return Color(*(float(channel) for channel in data["rgba"]))
        if "tuple" in data:
            return tuple(data["tuple"])
        raise ValueError("unknown saved value")
    return data


def _array_data(array: np.ndarray, dtype: str) -> dict[str, Any]:
    """*array* as a flat list when small, else zlib bytes (byte planes first when that packs smaller)."""
    typed = np.ascontiguousarray(array, dtype=dtype)
    if typed.size <= SAVED_INLINE_VALUES:
        return {"shape": list(typed.shape), "values": typed.ravel().tolist()}
    flat = typed.tobytes()
    planes = typed.view(np.uint8).reshape(typed.size, typed.itemsize).T.tobytes()
    packed, shuffled = min((zlib.compress(flat, SAVED_COMPRESSION_LEVEL), False),
                           (zlib.compress(planes, SAVED_COMPRESSION_LEVEL), True), key=lambda pair: len(pair[0]))
    data = {"shape": list(typed.shape), "dtype": dtype, "zlib": base64.b64encode(packed).decode("ascii")}
    if shuffled:
        data["planes"] = True
    return data


def _read_array(data: dict[str, Any], dtype: str) -> np.ndarray:
    shape = tuple(int(size) for size in data["shape"])
    if "values" in data:
        return np.array(data["values"], dtype=dtype).reshape(shape)
    kind = np.dtype(str(data["dtype"]))
    if kind.kind not in "fu":
        raise ValueError("saved arrays hold numbers")
    raw = np.frombuffer(zlib.decompress(base64.b64decode(data["zlib"])), dtype=np.uint8)
    if data.get("planes"):
        raw = raw.reshape(kind.itemsize, -1).T.copy()
    return raw.view(kind).reshape(shape).astype(dtype)


def _index_type(faces: np.ndarray) -> str:
    top = int(faces.max()) if faces.size else 0
    return next(kind for kind in _INDEX_TYPES if top <= np.iinfo(np.dtype(kind)).max)


def _material_name(material: Material) -> str:
    from ..._internal._presets import MATERIALS

    for name in MATERIALS.list():
        if MATERIALS.get(name) is type(material):
            return name
    raise TypeError(f"{type(material).__name__} is not a registered material class; register it with "
                    "@vs.registry.material to save views that use it")


def material_data(material: Material) -> dict[str, Any]:
    """*material* as JSON data: the registry name of its class and its attributes.

    Raises
    ------
    TypeError
        If its class is not registered as a material or an attribute is not plain data.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> material_data(scene3d.Flat("teal"))
    {'kind': 'flat', 'state': {'color': 'teal', 'opacity': 1.0, 'double_sided': False, 'render_order': 0}}
    """
    return {"kind": _material_name(material),
            "state": {key: value_data(value) for key, value in vars(material).items()}}


def read_material(data: dict[str, Any]) -> Material:
    """The material :func:`material_data` saved (made without calling its constructor).

    Examples
    --------
    >>> from vecscript import scene3d
    >>> read_material(material_data(scene3d.Lambert("tomato", ambient=0.5))).ambient
    0.5
    """
    from ..._internal._presets import MATERIALS
    from .materials import Material

    cls = MATERIALS.get(str(data["kind"]))
    if not (isinstance(cls, type) and issubclass(cls, Material)):
        raise ValueError(f"material {data['kind']!r} is not a material class")
    material = cls.__new__(cls)
    material.__dict__.update({_RENAMED_STATE.get(str(key), str(key)): read_value(value)
                              for key, value in data["state"].items()})
    return material


def node_data(node: Node, materials: list[Material]) -> dict[str, Any]:
    """*node* and everything below it as JSON data; each new material is appended to *materials*.

    Parameters
    ----------
    node : Node
        The root to save.
    materials : list of Material
        Materials seen so far; meshes refer to them by position.

    Returns
    -------
    dict
        The node's kind, name, visibility, transform (left out when it is the identity), its unit (when it sets
        one other than a world's default, pixels), its anchor when set, its own settings (a camera's lens, a layout's options) and its
        children.

    Raises
    ------
    TypeError
        If a node is not one of the built-in node classes, or a material's class is not registered.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> group = scene3d.Group3D(name="pair")
    >>> _ = group.add(scene3d.Node()).translate(1, 0, 0)
    >>> data = node_data(group, [])
    >>> data["kind"], data["name"], data["children"][0]["t"][3]
    ('group', 'pair', 1.0)
    """
    kinds = {cls: name for name, cls in _kinds().items()}
    kind = kinds.get(type(node))
    if kind is None:
        raise TypeError(f"{type(node).__name__} nodes can't be saved in a 3D view")
    data: dict[str, Any] = {"kind": kind}
    if node.name is not None:
        data["name"] = node.name
    if not node.visible:
        data["visible"] = False
    if node.t.values != _IDENTITY:
        data["t"] = list(node.t.values)
    if node.unit is not None and not (kind == "world" and node.unit == DEFAULT_UNIT):
        data["unit"] = node.unit
    if node._anchor is not None:
        data["anchor"] = node._anchor if isinstance(node._anchor, str) else list(node._anchor)
    if kind == "world" and node.background is not None:  # type: ignore[attr-defined]
        data["background"] = value_data(node.background)  # type: ignore[attr-defined]
    if kind == "world" and node.ground is not None:  # type: ignore[attr-defined]
        data["ground"] = {key: value_data(value) for key, value in vars(node.ground).items()}  # type: ignore[attr-defined]
    if kind == "label":
        data["label"] = {"text": node.text, "size": node.size, "color": value_data(node.color),  # type: ignore[attr-defined]
                         "face_camera": node.face_camera, "on_top": node.on_top,  # type: ignore[attr-defined]
                         "font": {key: value_data(value) for key, value in node.font.items()},  # type: ignore[attr-defined]
                         **node.curves}  # type: ignore[attr-defined]
    if kind == "mesh":
        material = node.material  # type: ignore[attr-defined]
        index = next((i for i, seen in enumerate(materials) if seen is material), None)
        if index is None:
            index = len(materials)
            materials.append(material)
        faces = node.faces  # type: ignore[attr-defined]
        data.update(vertices=_array_data(node.vertices, _FLOAT),  # type: ignore[attr-defined]
                    faces=_array_data(faces, _index_type(faces)), material=index)
        sizes = node.face_sizes  # type: ignore[attr-defined]
        if len(sizes) and (sizes != faces.shape[1]).any():
            data["face_sizes"] = _array_data(sizes, _index_type(sizes))
        if node.face_colors is not None:  # type: ignore[attr-defined]
            data["face_colors"] = _array_data(node.face_colors, _FLOAT)  # type: ignore[attr-defined]
        if node._derived:  # type: ignore[attr-defined]
            data["shading"] = {"crease": node.crease}  # type: ignore[attr-defined]
        elif node.vertex_normals is not None:  # type: ignore[attr-defined]
            data["vertex_normals"] = _array_data(node.vertex_normals, _FLOAT)  # type: ignore[attr-defined]
        if node.render_order:  # type: ignore[attr-defined]
            data["render_order"] = node.render_order  # type: ignore[attr-defined]
    if kind in ("perspective", "orthographic"):
        data.update(_camera_settings(node))  # type: ignore[arg-type]
    if kind in ("stack", "grid", "arc"):
        data["layout"] = {key: list(value) if isinstance(value, tuple) else value
                          for key, value in node.settings().items()}  # type: ignore[attr-defined]
    if node.children:
        data["children"] = [node_data(child, materials) for child in node.children]
    return data


def _camera_settings(camera: Camera) -> dict[str, Any]:
    lens = {"fov": camera.fov} if hasattr(camera, "fov") else {"height": camera.height}  # type: ignore[attr-defined]
    return {**lens, "near": camera.near, "far": camera.far, "up": list(camera.up), "target": list(camera.target)}


def read_node(data: dict[str, Any], materials: list[Material]) -> Node:
    """The node :func:`node_data` saved, with its children.

    Parameters
    ----------
    data : dict
        The saved node.
    materials : list of Material
        The saved materials, already read.

    Returns
    -------
    Node
        A new node.

    Raises
    ------
    ValueError, KeyError, TypeError
        If the data is damaged.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> ball = scene3d.sphere(name="ball")
    >>> found = []
    >>> copy = read_node(node_data(ball, found), found)
    >>> copy.name, (copy.vertices == ball.vertices).all()
    ('ball', np.True_)
    """
    cls = _kinds()[str(data["kind"])]
    name = data.get("name")
    visible = bool(data.get("visible", True))
    node: Any
    if cls.__name__ == "World":
        from .ground import Ground

        ground = data.get("ground")
        node = cls(unit=str(data.get("unit", DEFAULT_UNIT)), background=read_value(data.get("background")), name=name,
                   ground=None if ground is None else Ground(**{key: read_value(value) for key, value in ground.items()}))
    elif "label" in data:
        settings = dict(data["label"])
        font = {key: read_value(value) for key, value in settings.pop("font", {}).items()}
        node = cls(settings.pop("text"), **{key: read_value(value) for key, value in settings.items()}, **font,
                   name=name, visible=visible)
    elif cls.__name__ == "Mesh":
        vertices = _read_array(data["vertices"], _FLOAT)
        faces: Any = _read_array(data["faces"], "<i8")
        if "face_sizes" in data:
            sizes = _read_array(data["face_sizes"], "<i8")
            faces = [row[:size] for row, size in zip(faces, sizes.tolist(), strict=True)]
        tint = data.get("face_colors")
        normals = data.get("vertex_normals")
        smooth = data.get("shading")
        node = cls(vertices, faces, material=materials[int(data["material"])], name=name, visible=visible,
                   face_colors=None if tint is None else _read_array(tint, _FLOAT),
                   render_order=int(data.get("render_order", 0)),
                   vertex_normals=None if normals is None else _read_array(normals, _FLOAT),
                   shading="smooth" if smooth is not None else None,
                   crease=float(smooth["crease"]) if smooth is not None else CREASE_ANGLE)
    elif "near" in data:
        lens = {"fov": float(data["fov"])} if "fov" in data else {"height": float(data["height"])}
        node = cls(**lens, near=float(data["near"]), far=float(data["far"]), up=tuple(data["up"]), name=name)
        node._target = tuple(float(value) for value in data["target"])
    elif "layout" in data:
        settings = {key: tuple(value) if isinstance(value, list) else value for key, value in data["layout"].items()}
        node = cls(**settings, name=name, visible=visible)
    else:
        node = cls(name=name, visible=visible)
    node.visible = visible
    node.t = Matrix3D(tuple(data.get("t", _IDENTITY)))
    if "unit" in data and cls.__name__ != "World":
        node._unit = unit_name(data["unit"])
    if "anchor" in data:
        node.anchor = data["anchor"]
    for child in data.get("children", ()):
        node.add(read_node(child, materials))
    return node


def _path_to(root: Node, target: Node) -> list[int] | None:
    if root is target:
        return []
    for index, child in enumerate(root.children):
        found = _path_to(child, target)
        if found is not None:
            return [index, *found]
    return None


def camera_data(camera: Camera, world: Node, materials: list[Material]) -> dict[str, Any]:
    """*camera* as JSON data: the path to it when it is inside *world*, else the camera itself.

    A camera outside the world keeps where it stands in the world (its parents' transforms are folded in).

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> camera = world.add(scene3d.PerspectiveCamera())
    >>> camera_data(camera, world, [])
    {'path': [0]}
    """
    path = _path_to(world, camera)
    if path is not None:
        return {"path": path}
    data = node_data(camera, materials)
    if camera.parent is not None:
        data["t"] = list(camera.world_matrix.values)
    return data


def read_camera(data: dict[str, Any], world: Node, materials: list[Material]) -> Camera:
    """The camera :func:`camera_data` saved, found in *world* when it was saved as a path.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> camera = scene3d.OrthographicCamera(height=6).orbit(azimuth=30, distance=8)
    >>> copy = read_camera(camera_data(camera, scene3d.World(), []), scene3d.World(), [])
    >>> copy.height, copy.t == camera.t, copy.target
    (6.0, True, (0.0, 0.0, 0.0))
    """
    from .camera import Camera

    if "path" in data:
        node = world
        for index in data["path"]:
            node = node.children[int(index)]
    else:
        node = read_node(data, materials)
    if not isinstance(node, Camera):
        raise ValueError("the saved camera is not a camera")
    return node
