# 3D

Worlds of meshes seen through a camera, rendered as vector SVG or as one picture (`svg.scene3d`, the `[3d]`
extra); see [3D](../guides/3d.md). New primitives register in `svg.registry.shape3d`, new materials in
`svg.registry.material`, new renderers in `svg.registry.renderer3d` and new model file formats in
`svg.registry.mesh_format` ({doc}`registry`).

The world is right-handed with y up; the flip to the page's y down happens inside the view. Its plain
numbers are in its `unit` (CSS pixels unless `World(unit="mm")` says otherwise), and lengths with units
convert into it, also those given to nodes before they join it. A view draws its world when it is first
written, measured or shown, and again after the world, camera or a material changes; a redraw that replaces
edits made to the face paths warns. Nothing here is imported until first used.

```{eval-rst}
.. autoclass:: svgwriter.library.scene3d.World
   :members:
.. autoclass:: svgwriter.library.scene3d.Ground
   :members:
.. autoclass:: svgwriter.library.scene3d.Group3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Node
   :members:
   :inherited-members: object
.. autoclass:: svgwriter.library.scene3d.BBox3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Point3D
   :members:
.. autofunction:: svgwriter.library.scene3d.distribute
.. autoclass:: svgwriter.library.scene3d.Mesh
   :members:
.. autoclass:: svgwriter.library.scene3d.Stack3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Grid3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Arc3D
   :members:
.. autoclass:: svgwriter.library.scene3d.Layout3D
   :members:
.. autofunction:: svgwriter.library.scene3d.box
.. autofunction:: svgwriter.library.scene3d.sphere
.. autofunction:: svgwriter.library.scene3d.plane
.. autofunction:: svgwriter.library.scene3d.surface
.. autofunction:: svgwriter.library.scene3d.prism
.. autofunction:: svgwriter.library.scene3d.extrude
.. autofunction:: svgwriter.library.scene3d.text
.. autofunction:: svgwriter.library.scene3d.cylinder
.. autofunction:: svgwriter.library.scene3d.cone
.. autofunction:: svgwriter.library.scene3d.pyramid
.. autofunction:: svgwriter.library.scene3d.torus
.. autofunction:: svgwriter.library.scene3d.capsule
.. autofunction:: svgwriter.library.scene3d.arrow
.. autoclass:: svgwriter.library.scene3d.Label3D
   :members:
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
.. autoclass:: svgwriter.Model3D
   :members: save
.. autofunction:: svgwriter.library.scene3d.load
.. autoclass:: svgwriter.library.scene3d.MeshFormat
   :members:
.. autoclass:: svgwriter.library.scene3d.MeshSource
   :members:
.. autoclass:: svgwriter.library.scene3d.formats.Glb
.. autoclass:: svgwriter.library.scene3d.formats.Gltf
.. autoclass:: svgwriter.library.scene3d.formats.Obj
.. autoclass:: svgwriter.library.scene3d.formats.Stl
.. autoclass:: svgwriter.library.scene3d.formats.Ply
.. autoclass:: svgwriter.library.scene3d.formats.Off
.. autoclass:: svgwriter.library.scene3d.renderers.RenderJob
   :members:
.. autoclass:: svgwriter.library.scene3d.renderers.RenderResult
   :members:
```
