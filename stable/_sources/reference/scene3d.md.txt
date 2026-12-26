# 3D

Worlds of meshes seen through a camera, rendered as vector SVG or as one picture (`vs.scene3d`, the `[3d]`
extra); see [3D](../guides/3d.md). New primitives register in `vs.registry.shape3d`, new materials in
`vs.registry.material`, new renderers in `vs.registry.renderer3d` and new model file formats in
`vs.registry.mesh_format` ({doc}`registry`).

The world is right-handed with y up; the flip to the page's y down happens inside the view. Its plain
numbers are in its `unit` (CSS pixels unless `World(unit="mm")` says otherwise), and lengths with units
convert into it, also those given to nodes before they join it. A view draws its world when it is first
written, measured or shown, and again after the world, camera or a material changes; a redraw that replaces
edits made to the face paths warns. Nothing here is imported until first used.

```{eval-rst}
.. autoclass:: vecscript.library.scene3d.World
   :members:
.. autoclass:: vecscript.library.scene3d.Ground
   :members:
.. autoclass:: vecscript.library.scene3d.Group3D
   :members:
.. autoclass:: vecscript.library.scene3d.Node
   :members:
   :inherited-members: object
.. autoclass:: vecscript.library.scene3d.BBox3D
   :members:
.. autoclass:: vecscript.library.scene3d.Point3D
   :members:
.. autofunction:: vecscript.library.scene3d.distribute
.. autoclass:: vecscript.library.scene3d.Mesh
   :members:
.. autoclass:: vecscript.library.scene3d.Stack3D
   :members:
.. autoclass:: vecscript.library.scene3d.Grid3D
   :members:
.. autoclass:: vecscript.library.scene3d.Arc3D
   :members:
.. autoclass:: vecscript.library.scene3d.Layout3D
   :members:
.. autofunction:: vecscript.library.scene3d.box
.. autofunction:: vecscript.library.scene3d.sphere
.. autofunction:: vecscript.library.scene3d.plane
.. autofunction:: vecscript.library.scene3d.surface
.. autofunction:: vecscript.library.scene3d.prism
.. autofunction:: vecscript.library.scene3d.extrude
.. autofunction:: vecscript.library.scene3d.text
.. autofunction:: vecscript.library.scene3d.cylinder
.. autofunction:: vecscript.library.scene3d.cone
.. autofunction:: vecscript.library.scene3d.pyramid
.. autofunction:: vecscript.library.scene3d.torus
.. autofunction:: vecscript.library.scene3d.capsule
.. autofunction:: vecscript.library.scene3d.arrow
.. autoclass:: vecscript.library.scene3d.Label3D
   :members:
.. autoclass:: vecscript.library.scene3d.Camera
   :members:
.. autoclass:: vecscript.library.scene3d.PerspectiveCamera
   :members:
.. autoclass:: vecscript.library.scene3d.OrthographicCamera
   :members:
.. autoclass:: vecscript.library.scene3d.Material
   :members:
.. autoclass:: vecscript.library.scene3d.Flat
   :members:
.. autoclass:: vecscript.library.scene3d.Lambert
   :members:
.. autoclass:: vecscript.library.scene3d.View3D
   :members:
.. autoclass:: vecscript.Model3D
   :members: save
.. autofunction:: vecscript.library.scene3d.load
.. autoclass:: vecscript.library.scene3d.MeshFormat
   :members:
.. autoclass:: vecscript.library.scene3d.MeshSource
   :members:
.. autoclass:: vecscript.library.scene3d.formats.Glb
.. autoclass:: vecscript.library.scene3d.formats.Gltf
.. autoclass:: vecscript.library.scene3d.formats.Obj
.. autoclass:: vecscript.library.scene3d.formats.Stl
.. autoclass:: vecscript.library.scene3d.formats.Ply
.. autoclass:: vecscript.library.scene3d.formats.Off
.. autoclass:: vecscript.library.scene3d.renderers.RenderJob
   :members:
.. autoclass:: vecscript.library.scene3d.renderers.RenderResult
   :members:
```
