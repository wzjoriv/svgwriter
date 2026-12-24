"""
Baking 3D transforms that SVG cannot express: perspective projection and hidden backfaces.

An element with a perspective :class:`~svgwriter.Matrix3D` is replaced on output by what it looks
like: shapes, paths and text become a ``<path>`` whose points are projected, images are resampled
into a new picture, and groups pass the projection on to their children. Elements with only an
orthographic 3D transform need nothing (their flattened map is an ordinary affine ``transform``),
except that one with ``backface_visible = False`` whose back faces the viewer is left out.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from .._boxes import measured_box
from .._constants import (
    BACKFACE,
    MATRIX_3D,
    MOTION_3D,
    PROJECTED_CONTAINERS,
    PROJECTED_IMAGE_DROPS,
    PROJECTED_SHAPE_DROPS,
    TRANSFORM_3D_DATA,
    TRANSFORM_ANIMATIONS,
)

if TYPE_CHECKING:
    import numpy as np

    from ...model.elements.core import Element
else:
    np = lazy_numpy(globals())

__all__ = ["bake", "bake_tree", "baked_stand_in", "drawn_flat", "needs_baking", "warp_image"]

def needs_baking(element: Any) -> bool:
    """Whether *element* must be replaced on output: it has perspective, a hidden backface or 3D motion.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import needs_baking
    >>> needs_baking(svg.rect(0, 0, 4, 4).rotate_y(20)), needs_baking(svg.rect(0, 0, 4, 4).rotate_y(20).perspective(50))
    (False, True)
    """
    from .._space3d import has_perspective
    fields = getattr(element, "__dict__", None)
    if not fields:
        return False
    return BACKFACE in fields or MOTION_3D in fields or has_perspective(element)


def drawn_flat(element: Any) -> bool:
    """Whether *element* is drawn as it is: no ancestor (or itself) is in perspective or hides its back.

    Formats that keep text as text use it to leave such text to the projected outlines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import drawn_flat
    >>> label = svg.text("hi", x=0, y=0)
    >>> group = svg.group(label)
    >>> drawn_flat(label), drawn_flat(group.rotate_y(30).perspective(80) and label)
    (True, False)
    """
    node = element
    while node is not None:
        if needs_baking(node):
            return False
        node = node.parent
    return True


def _stretch(h: np.ndarray, x: float, y: float) -> float:
    """The average linear stretch of the projective map *h* at ``(x, y)``."""
    w = h[2, 0] * x + h[2, 1] * y + h[2, 2]
    if abs(w) < 1e-12:
        return 1.0
    px, py = (h[0, 0] * x + h[0, 1] * y + h[0, 2]) / w, (h[1, 0] * x + h[1, 1] * y + h[1, 2]) / w
    a, c = (h[0, 0] - px * h[2, 0]) / w, (h[0, 1] - px * h[2, 1]) / w
    b, d = (h[1, 0] - py * h[2, 0]) / w, (h[1, 1] - py * h[2, 1]) / w
    return math.sqrt(abs(a * d - b * c)) or 1.0


def _local_data(element: Any) -> Any:
    """The element's outline in its own coordinates, its clip applied."""
    from .._tree import clip_outline, settle_parent

    settle_parent(element)
    data = element.local_outline()
    clip = clip_outline(element)
    if clip is not None:
        from ...ops.boolean import BooleanOperation, combine

        data = combine(data, clip, BooleanOperation.INTERSECTION)
    return data


def _carry_animations(source: Element, target: Element) -> None:
    """Copy the SMIL children of *source* that still mean the same on the projected copy."""
    from ...model.elements.animation import AnimationElement
    from .._losses import lost

    for child in source.children:
        if isinstance(child, AnimationElement):
            if child.tag in TRANSFORM_ANIMATIONS or child.get("attributeName") in ("d", "x", "y", "width", "height"):
                lost("geometry animation dropped under perspective")
                continue
            target.append(child.clone())


def _bake_shape(element: Any, full: np.ndarray, splits: dict[int, list[int]] | None, keep_id: bool,
                record: dict[int, list[int]] | None) -> Element:
    from ...model.attributes.cascade import computed
    from ...model.elements.shapes import Path
    from .._projection import needed_splits, project_data

    data = _local_data(element)
    if record is not None:
        counts = needed_splits(data, full)
        known = record.get(id(element))
        record[id(element)] = counts if known is None else [max(a, b) for a, b in zip(known, counts, strict=True)]
        return Path()
    path = Path(project_data(data, full, None if splits is None else splits.get(id(element))))
    path.attributes.update((k, v) for k, v in element.attributes.items()
                           if k not in PROJECTED_SHAPE_DROPS and k not in element.geometry_attributes)
    if keep_id and "id" in element.attributes:
        path.attributes["id"] = element.attributes["id"]
    stroke = computed(element, "stroke", "none")
    if stroke is not None and str(stroke) != "none":
        box = measured_box(element.local_bbox)
        cx, cy = (box.x + box.width / 2, box.y + box.height / 2) if box is not None else (0.0, 0.0)
        width = computed(element, "stroke-width", 1.0)
        try:
            path.attributes["stroke-width"] = float(str(width).removesuffix("px")) * _stretch(full, cx, cy)
        except ValueError:
            pass
    _carry_animations(element, path)
    return path


def warp_image(element: Any, full: np.ndarray, keep_id: bool = True) -> Element | None:
    """*element* (an embedded ``<image>``) resampled through the projective map *full*.

    The picture keeps at least the source's pixel density everywhere (up to
    4096 pixels a side) and is
    sampled bilinearly, so the only error is the resampling's.

    Parameters
    ----------
    element : Image
        The image, with pixels.
    full : numpy.ndarray
        The ``(3, 3)`` map from the image's own coordinates to the output.
    keep_id : bool, optional
        Keep the image's id on the copy. Defaults to True.

    Returns
    -------
    Image or None
        A new image placed in output coordinates, or None when it projects to nothing.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import warp_image
    >>> warp_image(svg.Image(np.ones((4, 4, 3))), np.diag([2.0, 2.0, 1.0])).shape  # twice the size, same pixels
    (4, 4)
    """
    from ...model.elements import Image
    from .._constants import EYE_MARGIN, PROJECTED_IMAGE_SIDE
    from ._layers import image_matrix

    rows, columns = element.shape
    p = image_matrix(element)
    h = full @ np.array([[p.a, p.c, p.e], [p.b, p.d, p.f], [0.0, 0.0, 1.0]])
    corners = np.array([[0.0, 0.0], [columns, 0.0], [0.0, rows], [columns, rows]])
    w = np.maximum(corners @ h[2, :2] + h[2, 2], EYE_MARGIN)
    mapped = (corners @ h[:2, :2].T + h[:2, 2]) / w[:, None]
    low, high = mapped.min(axis=0), mapped.max(axis=0)
    size = high - low
    if size[0] <= 0 or size[1] <= 0:
        return None
    density = max(1.0 / _stretch(h, x, y) for x, y in corners)
    scale = min(density, PROJECTED_IMAGE_SIDE / max(size))
    out_w, out_h = max(1, math.ceil(size[0] * scale)), max(1, math.ceil(size[1] * scale))
    inverse = np.linalg.inv(h)
    xs = low[0] + (np.arange(out_w) + 0.5) * size[0] / out_w
    ys = low[1] + (np.arange(out_h) + 0.5) * size[1] / out_h
    gx, gy = np.meshgrid(xs, ys)
    sx = inverse[0, 0] * gx + inverse[0, 1] * gy + inverse[0, 2]
    sy = inverse[1, 0] * gx + inverse[1, 1] * gy + inverse[1, 2]
    sw = inverse[2, 0] * gx + inverse[2, 1] * gy + inverse[2, 2]
    u, v = sx / sw - 0.5, sy / sw - 0.5
    rgba = np.asarray(element.to_array(mode="rgba"), dtype=np.float32)
    padded = np.zeros((rows + 2, columns + 2, 4), dtype=np.float32)
    padded[1:-1, 1:-1, :3] = rgba[..., :3] * rgba[..., 3:]
    padded[1:-1, 1:-1, 3] = rgba[..., 3]
    u0, v0 = np.floor(u), np.floor(v)
    fu, fv = (u - u0)[..., None], (v - v0)[..., None]
    i0 = np.clip(u0.astype(int) + 1, 0, columns + 1)
    j0 = np.clip(v0.astype(int) + 1, 0, rows + 1)
    i1, j1 = np.clip(i0 + 1, 0, columns + 1), np.clip(j0 + 1, 0, rows + 1)
    sample = (padded[j0, i0] * (1 - fu) * (1 - fv) + padded[j0, i1] * fu * (1 - fv)
              + padded[j1, i0] * (1 - fu) * fv + padded[j1, i1] * fu * fv)
    outside = (u < -1) | (v < -1) | (u > columns) | (v > rows) | (sw <= 0)
    sample[outside] = 0.0
    alpha = sample[..., 3]
    color = np.where(alpha[..., None] > 0, sample[..., :3] / np.maximum(alpha, 1e-12)[..., None], 0.0)
    picture = Image(np.dstack([color, alpha]).astype(np.float32), float(low[0]), float(low[1]),
                    float(size[0]), float(size[1]))
    picture.attributes.update((k, v) for k, v in element.attributes.items() if k not in PROJECTED_IMAGE_DROPS)
    if keep_id and "id" in element.attributes:
        picture.attributes["id"] = element.attributes["id"]
    _carry_animations(element, picture)
    return picture


def bake(element: Any, outer: np.ndarray | None = None, *, keep_id: bool = True,
         splits: dict[int, list[int]] | None = None, record: dict[int, list[int]] | None = None,
         backfaces: bool = True, pairs: list[tuple[Any, Any]] | None = None) -> Element | None:
    """What *element* looks like with its 3D transform (and *outer*, the parent's projective map) applied.

    Parameters
    ----------
    element : Element
        The element; it is not changed.
    outer : numpy.ndarray, optional
        The ``(3, 3)`` map from the element's parent coordinates to the output. Defaults to the identity.
    keep_id : bool, optional
        Keep the element's id on the result. Defaults to True.
    splits : dict, optional
        Pieces per curve for each leaf (by ``id()``), so animation frames share one path structure.
    record : dict, optional
        Instead of projecting, raise the pieces each leaf needs into this dict (for *splits*).
    backfaces : bool, optional
        Leave out hidden backfaces that face the viewer; False keeps them (animations hide them
        over time instead). Defaults to True.
    pairs : list, optional
        Receives ``(source, projected)`` for every leaf, in drawing order.

    Returns
    -------
    Element or None
        The replacement, free of 3D transforms, or None when its back faces the viewer and is hidden.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import bake
    >>> bake(svg.rect(0, 0, 10, 10).rotate_y(30).perspective(100)).tag
    'path'
    """
    from ...model.elements import Image, PathOperand
    from .._losses import lost
    from .._space3d import faces_away, own_homography

    if backfaces and faces_away(element):
        return None
    full = (np.eye(3) if outer is None else outer) @ own_homography(element)
    if element.tag in PROJECTED_CONTAINERS:
        copy = element.clone()
        for child in list(copy.children):
            copy.remove(child)
        copy.matrix = None
        copy.__dict__.pop(BACKFACE, None)
        if not keep_id:
            copy.attributes.pop("id", None)
        if "clip-path" in copy.attributes:
            lost("clip of a group in perspective dropped")
            copy.attributes.pop("clip-path")
        for child in element.children:
            if isinstance(child, str):
                copy.append(child)
            elif hasattr(child, "matrix") or child.tag in PROJECTED_CONTAINERS:
                baked = bake(child, full, splits=splits, record=record, backfaces=backfaces, pairs=pairs)
                if baked is not None:
                    copy.add(baked)
            elif child.tag not in TRANSFORM_ANIMATIONS:
                copy.append(child.clone())
        return copy
    if isinstance(element, Image) and element.has_pixels:
        picture = None if record is not None else warp_image(element, full, keep_id)
        if pairs is not None and picture is not None:
            pairs.append((element, picture))
        return picture
    if isinstance(element, PathOperand):
        try:
            shape = _bake_shape(element, full, splits, keep_id, record)
        except TypeError:
            pass
        else:
            if pairs is not None:
                pairs.append((element, shape))
            return shape
    lost(f"<{element.tag}> drawn without perspective", f"<{element.tag}> elements drawn without perspective")
    copy = element.clone()
    copy.__dict__.pop(MATRIX_3D, None)
    copy.__dict__.pop(BACKFACE, None)
    box = measured_box(getattr(element, "local_bbox", None))
    cx, cy = (box.x + box.width / 2, box.y + box.height / 2) if box is not None else (0.0, 0.0)
    w = full[2, 0] * cx + full[2, 1] * cy + full[2, 2]
    px, py = (full[0, 0] * cx + full[0, 1] * cy + full[0, 2]) / w, (full[1, 0] * cx + full[1, 1] * cy + full[1, 2]) / w
    a, c = (full[0, 0] - px * full[2, 0]) / w, (full[0, 1] - px * full[2, 1]) / w
    b, d = (full[1, 0] - py * full[2, 0]) / w, (full[1, 1] - py * full[2, 1]) / w
    from ...model.transform.matrix import Matrix

    copy.matrix = Matrix(a, b, c, d, px - a * cx - c * cy, py - b * cx - d * cy)
    if pairs is not None:
        pairs.append((element, copy))
    return copy


def bake_tree(root: Element) -> None:
    """Replace, in place, every element of *root* whose 3D transform SVG cannot express (see :func:`bake`).

    Elements with only an orthographic 3D transform stay as they are (their 2D ``transform`` is
    exact); a hidden backface facing the viewer is removed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import bake_tree
    >>> group = svg.group(svg.rect(0, 0, 10, 10).rotate_y(30).perspective(100))
    >>> bake_tree(group)
    >>> group.children[0].tag
    'path'
    """
    from .._space3d import faces_away, has_perspective

    pending = [root]
    while pending:
        node = pending.pop()
        for child in list(node.children):
            if isinstance(child, str):
                continue
            if needs_baking(child):
                if faces_away(child):
                    node.remove(child)
                    continue
                if has_perspective(child):
                    replacement = bake(child)
                    if replacement is not None:
                        index = node.children.index(child)
                        node.remove(child)
                        node.insert(index, replacement)
                    continue
            pending.append(child)


def baked_stand_in(element: Any) -> tuple[frozenset[str], dict[str, str], list[Element]] | None:
    """How the SVG writer writes *element*: a ``<g>`` (its id kept) holding what it looks like.

    None when the element is written as it is (an orthographic 3D transform is an exact 2D one).

    The group carries the 3D transform as CSS ``matrix3d`` text in a ``data-transform-3d``
    attribute (plain SVG 2), so the intent survives in the file for tools that read it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._perspective import baked_stand_in
    >>> omit, data, children = baked_stand_in(svg.rect(0, 0, 10, 10, id="card").rotate_y(30).perspective(100))
    >>> "id" in omit, sorted(data), [child.tag for child in children]
    (False, ['data-transform-3d'], ['path'])
    """
    from .._animation._space import projected_frames, sampled_animations, sampled_states
    from .._space3d import faces_away, has_perspective, matrix_3d_of

    omit = frozenset(key for key in element.attributes if key != "id")
    matrix = matrix_3d_of(element)
    data = {TRANSFORM_3D_DATA: str(matrix)} if matrix is not None else {}
    if MOTION_3D in element.__dict__:
        if not has_perspective(element) and all(state.is_affine for state in sampled_states(element)):
            copy = element.clone()
            copy.__dict__.pop(MOTION_3D, None)
            copy.__dict__.pop(BACKFACE, None)
            copy.attributes.pop("id", None)
            if faces_away(element):
                copy.attributes["visibility"] = "hidden"
            for animation in sampled_animations(element):
                copy.add(animation)
            return omit, data, [copy]
        baked = projected_frames(element)
    elif faces_away(element):
        return omit, data, []
    elif not has_perspective(element):
        return None
    else:
        baked = bake(element, keep_id=False)
    if baked is None:
        return omit, data, []
    if element.tag == "g" and baked.tag == "g":
        return frozenset({element._transform_attribute}), data, [c for c in baked.children if not isinstance(c, str)]
    return omit, data, [baked]
