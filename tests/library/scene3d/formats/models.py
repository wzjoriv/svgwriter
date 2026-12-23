"""Narrowing helpers for the nodes ``scene3d.load`` returns, so tests read loaded models by their kind."""

from __future__ import annotations

import numpy as np

from svgwriter import scene3d
from svgwriter.library.scene3d.formats import MeshSource


def mesh(node: scene3d.Node) -> scene3d.Mesh:
    """Return *node*, checked to be a mesh."""
    assert isinstance(node, scene3d.Mesh), type(node).__name__
    return node


def parts(node: scene3d.Node) -> list[scene3d.Mesh]:
    """Return the children of *node*, each checked to be a mesh."""
    return [mesh(child) for child in node.children]


def colors(node: scene3d.Node) -> np.ndarray:
    """Return the face colors of the mesh *node*, checked to be there."""
    painted = mesh(node).face_colors
    assert painted is not None
    return painted


def normals(node: scene3d.Node) -> np.ndarray:
    """Return the vertex normals of the mesh *node*, checked to be there."""
    given = mesh(node).vertex_normals
    assert given is not None
    return given


def kept(node: scene3d.Node) -> MeshSource:
    """Return the source *node* keeps, checked to be there."""
    assert node.source is not None
    return node.source


def bounds(node: scene3d.Node) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Return the low and high corners of *node* in world space, checked to be there."""
    box = node.world_bounds
    assert box is not None
    return box
