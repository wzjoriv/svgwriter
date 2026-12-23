"""
The ``"opengl"`` renderer: the raster renderer with the depth buffer on the graphics card (the ``[opengl]`` extra).

An offscreen OpenGL 3.3 context draws every opaque triangle into an integer buffer of triangle numbers and a
buffer of corner weights, with the card's depth test; the samples come back to numpy, which lights them with
the materials, blends see-through faces and adds shadows exactly as the raster renderer does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from . import RenderJob, RenderResult
    from ._raster._shade import SampleGrid

__all__ = ["opengl_nearest", "render_opengl"]

_VERTEX = """
#version 330
in vec3 position;
flat out int number;
out vec2 weights;
void main() {
    int corner = gl_VertexID % 3;
    number = gl_VertexID / 3 + 1;
    weights = vec2(corner == 1 ? 1.0 : 0.0, corner == 2 ? 1.0 : 0.0);
    gl_Position = vec4(position, 1.0);
}
"""

_FRAGMENT = """
#version 330
flat in int number;
in vec2 weights;
layout(location = 0) out int found;
layout(location = 1) out vec2 share;
void main() {
    found = number;
    share = weights;
}
"""

_CONTEXT: list[Any] = []
_REACH = 0.999
"""The depths go from -_REACH (nearest) to _REACH (farthest), inside the depth range, so the farthest face still
passes the depth test against the cleared buffer."""


def render_opengl(job: RenderJob) -> RenderResult:
    """The world of *job* as the raster renderer draws it, the depth buffer on the graphics card.

    Raises
    ------
    RuntimeError
        If no OpenGL 3.3 context can be made (no graphics driver, or a headless machine without EGL).
    """
    from ._raster import render_raster

    return render_raster(job, opengl_nearest)


def opengl_nearest(grid: SampleGrid, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The nearest of the triangles *rows* at every sample of *grid*, found with OpenGL's depth test.

    Returns the same as :func:`~svgwriter.library.scene3d.renderers._raster._shade.nearest`.
    """
    context = _context()
    count = grid.count
    if not len(rows):
        return np.full(count, -np.inf), np.full(count, -1, dtype=np.intp), np.zeros((count, 2))
    limit = int(context.info["GL_MAX_TEXTURE_SIZE"])
    if max(grid.across, grid.down) > limit:
        raise RuntimeError(f"the opengl renderer draws at most {limit} samples a side; lower dpi=")
    screen, near = grid.screen[rows], grid.near[rows]
    low, high = float(near.min()), float(near.max())
    spread = high - low if high > low else 1.0
    corners = np.empty((len(rows), 3, 3), dtype=np.float32)
    corners[..., 0] = screen[..., 0] / grid.across * 2 - 1
    corners[..., 1] = 1 - screen[..., 1] / grid.down * 2
    corners[..., 2] = _REACH - (near - low) / spread * 2 * _REACH
    found, weights, window = _draw(context, corners, grid.across, grid.down)
    winner = found.astype(np.intp) - 1
    depth = np.where(winner >= 0, low + (_REACH - (2 * window - 1)) / (2 * _REACH) * spread, -np.inf)
    return depth, winner, weights


def _context() -> Any:
    """The offscreen OpenGL context and its program, made on first use and kept for the process."""
    if _CONTEXT:
        return _CONTEXT[0]
    import moderngl  # pyright: ignore[reportMissingImports]

    try:
        context = _standalone(moderngl)
    except Exception as error:
        raise RuntimeError(f"the opengl renderer needs an OpenGL 3.3 context and could not make one: {error}; "
                           'renderer="raster" draws the same picture without the graphics card') from error
    context.extra = {"program": context.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)}
    _CONTEXT.append(context)
    return context


def _standalone(moderngl: Any) -> Any:
    """An OpenGL 3.3 context without a window: the platform's own, or EGL on a Linux machine without a display."""
    import sys

    try:
        return moderngl.create_standalone_context(require=330)
    except Exception:
        if not sys.platform.startswith("linux"):
            raise
        return moderngl.create_standalone_context(require=330, backend="egl")


def _draw(context: Any, corners: np.ndarray, across: int, down: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Draw the triangles ``(T, 3, 3)`` (clip coordinates, z the depth) and read back the triangle number (0 for
    none), the corner weights and the window depth (0 near to 1 far) of every sample, rows top first."""
    program = context.extra["program"]
    found = context.texture((across, down), 1, dtype="i4")
    share = context.texture((across, down), 2, dtype="f4")
    depth = context.depth_texture((across, down))
    frame = context.framebuffer(color_attachments=[found, share], depth_attachment=depth)
    points = context.buffer(corners.tobytes())
    shape = context.vertex_array(program, [(points, "3f", "position")])
    try:
        frame.use()
        frame.viewport = (0, 0, across, down)
        frame.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
        context.enable(context.DEPTH_TEST)
        context.disable(context.CULL_FACE)
        shape.render(mode=context.TRIANGLES, vertices=len(corners) * 3)
        numbers = np.frombuffer(frame.read(attachment=0, components=1, dtype="i4"), dtype=np.int32)
        weights = np.frombuffer(frame.read(attachment=1, components=2, dtype="f4"), dtype=np.float32)
        window = np.frombuffer(depth.read(), dtype=np.float32)
    finally:
        for item in (shape, points, frame, depth, share, found):
            item.release()
    numbers = numbers.reshape(down, across)[::-1].reshape(-1)
    weights = weights.reshape(down, across, 2)[::-1].reshape(-1, 2)
    window = window.reshape(down, across)[::-1].reshape(-1).astype(np.float64)
    return numbers, weights, window
