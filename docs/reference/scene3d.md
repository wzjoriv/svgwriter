# 3D

Worlds of meshes seen through a camera, rendered as vector SVG (`svg.scene3d`, the `[3d]` extra); see
[3D](../guides/3d.md). New primitives register in `svg.registry.shape_3d` and new materials in
`svg.registry.material` ({doc}`registry`).

The world is right-handed with y up; the flip to the page's y down happens inside the view. Nothing here
is imported until first used.

```{eval-rst}
.. autoclass:: svgwriter.library.scene3d.World
   :members:
.. autoclass:: svgwriter.library.scene3d.Group3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Node
   :members:
.. autoclass:: svgwriter.library.scene3d.Mesh
   :members:
.. autofunction:: svgwriter.library.scene3d.box
.. autofunction:: svgwriter.library.scene3d.sphere
.. autofunction:: svgwriter.library.scene3d.plane
.. autoclass:: svgwriter.library.scene3d.Camera
   :members:
.. autoclass:: svgwriter.library.scene3d.PerspectiveCamera
   :members:
.. autoclass:: svgwriter.library.scene3d.OrthographicCamera
   :members:
.. autoclass:: svgwriter.library.scene3d.Material
   :members:
.. autoclass:: svgwriter.library.scene3d.Flat
   :members:
.. autoclass:: svgwriter.library.scene3d.Lambert
   :members:
.. autoclass:: svgwriter.library.scene3d.View3D
   :members:
```
