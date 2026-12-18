"""
Ready-made content: composite shapes, graph diagrams, paints, filters, markers, named colors, effects, interactions, registries and fonts.

Sub-packages
------------
paths
    Composite shapes (star, gear, arrow) and the ``drawing`` decorator.
geo
    Maps and geometry: GeoJSON and shapely geometries in and out (``svg.geo.draw``).
math
    Equations from LaTeX and MathML, as outlines or embedded-font text (``svg.math.latex``).
scene3d
    3D worlds of meshes seen through a camera, drawn as vector paths (``svg.scene3d.View3D``).
graphs
    Node-link diagrams from networkx, igraph and rustworkx graphs (``svg.graphs.draw``).
patterns, gradients, filters, markers, effects
    Ready-made paints, filters, line markers and effects for any element.
components
    Browse components (``list``, ``get``, ``swatches``) and make them (``@svg.component``).
colors
    Every CSS named color as a ``Color`` (``svg.colors.tomato``).
interactions
    Ready-made hover and click responses (``el.interact.button()``).
interpolators
    How two values blend when tweening and morphing (``svg.ops.interpolate``).
registry
    Registries of your own presets by kind (animation, shape, pattern and more).
fonts
    Fonts from drawings: glyphs, icons and kerning written as OTF, TTF, WOFF and WOFF2.

Notes
-----
The top-level package re-exports these, so ``svg.patterns.stripes()`` and
``svg.FontBuilder`` work without this path. The group itself imports nothing.

Examples
--------
>>> from svgwriter.library import patterns
>>> patterns.stripes().tag
'pattern'
"""
