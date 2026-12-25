"""
Ready-made content: composite shapes, graph diagrams, paints, filters, markers, named colors, effects, interactions, registries and fonts.

Sub-packages
------------
paths
    Composite shapes (star, gear, arrow) and the ``drawing`` decorator.
geo
    Maps and geometry: GeoJSON and shapely geometries in and out (``vs.geo.draw``).
math
    Equations from LaTeX and MathML, as outlines or embedded-font text (``vs.math.latex``).
scene3d
    3D worlds of meshes seen through a camera, drawn as vector paths (``vs.scene3d.View3D``).
graphs
    Node-link diagrams from networkx, igraph and rustworkx graphs (``vs.graphs.draw``).
patterns, gradients, filters, markers, effects
    Ready-made paints, filters, line markers and effects for any element.
components
    Browse components (``list``, ``get``, ``swatches``) and make them (``@vs.component``).
colors
    Every CSS named color as a ``Color`` (``vs.colors.tomato``).
interactions
    Ready-made hover and click responses (``el.interact.button()``).
interpolators
    How two values blend when tweening and morphing (``vs.ops.interpolate``).
registry
    Registries of your own presets by kind (animation, shape, pattern and more).
fonts
    Fonts from drawings: glyphs, icons and kerning written as OTF, TTF, WOFF and WOFF2.

Notes
-----
The top-level package re-exports these, so ``vs.patterns.stripes()`` and
``vs.FontBuilder`` work without this path. The group itself imports nothing.

Examples
--------
>>> from vecscript.library import patterns
>>> patterns.stripes().tag
'pattern'
"""
