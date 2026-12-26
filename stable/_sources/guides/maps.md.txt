# Maps

`svg.geo.Map` draws geographic data as a map: projected onto the page with north up and true to aspect, each
kind of feature in its own layer, colored by the theme. It takes what map tools hand you: GeoDataFrames
(buildings, water, parks), street networks from [osmnx](https://osmnx.readthedocs.io/), shapely geometries
and GeoJSON. Routes, markers, contour lines, hill shading, a scale bar, a north arrow, a legend and the data's
credits go on top. Everything stays editable SVG, and the layers open as layers in Inkscape and PDF readers.
Maps need `pip install "pysvgwriter[geo]"` for data from OpenStreetMap and for projections other than
svgwriter's own ([extras](../start/extras.md)).

## A town from OpenStreetMap

`svg.geo.place` looks a place up in OpenStreetMap and fetches its water, green areas, streets and buildings
through osmnx, the square `dist` meters around it:

```py
import svgwriter as svg

town = svg.geo.place("Heidelberg, Germany", dist=900, width=600)
town.scale_bar()
town.north_arrow()
town
```

The map credits "© OpenStreetMap contributors" in its bottom right corner, as OpenStreetMap's license asks;
`attribution="..."` adds your own sources after it. That example reads from the network, so the rest of this
page draws a made-up town instead. Its data has the shapes osmnx gives: a networkx street graph whose nodes
have `x` and `y`, and GeoDataFrames whose columns are OpenStreetMap tags.

```python
import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString, Polygon, box

import svgwriter as svg

LON, LAT = 8.69, 49.41


def spot(east, north):
    """The place `east` and `north` meters from the town's middle, as longitude and latitude."""
    return LON + east / 72_430, LAT + north / 111_320


blocks = range(-450, 451, 150)
streets = nx.MultiDiGraph(crs="EPSG:4326")
for east in blocks:
    for north in blocks:
        streets.add_node((east, north), x=spot(east, north)[0], y=spot(east, north)[1])
for east, north in list(streets.nodes):
    for step in ((150, 0), (0, 150)):
        end = (east + step[0], north + step[1])
        if end in streets:
            kind = "primary" if north == 0 == step[1] else "secondary" if east == 0 == step[0] else "residential"
            streets.add_edge((east, north), end, highway=kind)

houses = gpd.GeoDataFrame(
    crs="EPSG:4326",
    geometry=[box(*spot(east + 20 + 60 * i, north + 20 + 60 * j), *spot(east + 60 + 60 * i, north + 65 + 60 * j))
              for east in blocks[:-1] for north in blocks[:-1] if (east, north) != (150, 150)
              for i in range(2) for j in range(2)]).assign(building="yes")
nature = gpd.GeoDataFrame(
    {"natural": ["water", None, None], "waterway": [None, "river", None], "leisure": [None, None, "park"],
     "name": ["Mill Pond", "Mill Brook", "Town Park"]}, crs="EPSG:4326",
    geometry=[Polygon([spot(190, 190), spot(280, 180), spot(270, 270), spot(180, 260)]),
              LineString([spot(-600, 380), spot(-200, 330), spot(100, 400), spot(600, 340)]),
              box(*spot(150, 150), *spot(300, 300))])
```

## Draw the data

Hand the map the data. Each kind of feature goes into its own layer, stacked the way maps are (land use,
water, roads, buildings) whatever order the data comes in. Roads are drawn by class, as wide as they are on the
ground (or the theme's width, if that is wider), each on a darker edge:

```python
m = svg.geo.Map(nature, streets, houses, width=560)
m
```

The region shown is the data's, unless you give `bounds=(west, south, east, north)` or `center=(lon, lat)`
with `dist=` in meters. `width=` and `height=` set the page size; give one and the other follows the region,
give both and the map fills the page, showing more land on the longer side. `padding=` keeps the region clear of
the edges, and `m.layers` holds the layers by name.

`m.add(data)` draws more data into the map later; `m.add_layer(data, label=, role=, crs=, keep=)` names the
layer, styles every feature with one theme role, says which CRS data without one is in, and chooses the
properties kept as `data-*` attributes (the `name` property also becomes the element's label).

## Routes, places and labels

`m.route(waypoints)` draws a line through longitude and latitude pairs on a light halo; `m.marker(point,
"name")` puts a dot with its name beside it. `m.to_page((lon, lat))` gives the map position of any place, so
you can place your own elements relative to the map:

```python
walk = m.route([spot(-400, -400), spot(-450, 0), spot(0, 0), spot(150, 150)], label="Walk")
station = m.marker(spot(-400, -400), "Station")
note = m.add(svg.text("fish here", font_size=10, font_style="italic"))
note.top_center = m.to_page(spot(230, 175))
m
```

`m.from_page(point)` goes back from the page to longitude and latitude. Both take `crs=` for coordinates in
another system, and arrays of shape `(N, 2)` for many points at once.

## Scale bar, north arrow, legend

```python
m.scale_bar(at="bottom_right")
m.north_arrow()
m.legend()
m
```

The scale bar is a round distance near a quarter of the map's width, measured at the map's middle
(`length=` in meters to choose, `units="imperial"` for feet and miles). The north arrow turns when north is not
straight up in the map's projection. The legend lists each kind of feature drawn and each named route;
`names={"map.building": "Houses", "map.road.minor": None}` renames or leaves out entries. Each one takes `at=`,
the corner it sits in (`"bottom_left"`, `"top_right"`, ...); here the scale bar leaves its usual bottom left
corner to the station. They are components too, to build and place
yourself: `svg.geo.ScaleBar(500, "m", size=120)`, `svg.geo.NorthArrow(angle=12)`,
`svg.geo.Legend([("Water", "map.water", "area")])`.

## Terrain

An elevation grid (a 2D array of heights, row 0 along the north edge, and the box it spans) becomes hill
shading and contour lines, reprojected so they line up with every other layer:

```python
import numpy as np

rows, columns = np.mgrid[-1:1:80j, -1:1:80j]
heights = 180 + 70 * np.exp(-4 * ((columns + 0.4) ** 2 + (rows - 0.3) ** 2)) + 20 * columns
area = (*spot(-600, -600), *spot(600, 600))
hills = svg.geo.Map(nature, streets, houses, width=560)
hills.hillshade(heights, area, exaggeration=3)
hills.contours(heights, area, levels=12)
hills
```

`hillshade` darkens slopes facing away from the light (`azimuth=315`, the north-west, `altitude=45`) and
leaves flat ground clear; `strength=` sets the darkest shade. `contours` draws about `levels` lines at a round
interval (or the levels you list), every `major`-th one bolder with its height written along it. Both take
`crs=` for a grid in another system and `origin="lower"` for a grid whose first row is the south edge.

## Projections

A map of longitude and latitude data uses svgwriter's local projection, centered on the map: distances from
the middle are true and north is straight up, which suits towns and regions and needs no extra library. Give
`crs="EPSG:32633"` (any CRS pyproj knows) for another projection; a map whose data is already projected, such
as an osmnx graph after `ox.project_graph`, keeps that projection. `m.crs` is the map's CRS as text, so
geopandas reprojects into it:

```python
print(m.crs)
print(houses.to_crs(m.crs).total_bounds.round())
```

Data that names no CRS (shapely geometries, GeoJSON) is taken as longitude and latitude, as GeoJSON is;
`add_layer(data, crs=...)` says otherwise.

## Themes and styles

Every color, width and font comes from theme roles, so a theme restyles the map, and a dark theme draws a dark
map. Colors, fonts and the legend, scale bar and north arrow follow a theme set later; the sizes drawn into the
features (the map's width when it is given no size, road widths and casings, marker dots and the margins of its
furniture) come from the nearest theme when the map is built:

```python
doc = svg.Document.from_object(m)
doc.theme = svg.themes.get("default").dark
doc
```

| role | draws |
|---|---|
| `map.background` | the land under everything |
| `map.water`, `map.waterway` | lakes and seas; rivers and canals |
| `map.park`, `map.forest`, `map.sand`, `map.landuse` | parks and meadows; woods; beaches; other land use |
| `map.road.major`, `map.road.secondary`, `map.road.minor`, `map.road.path`, `map.road.casing` | roads by class (motorway to primary, secondary and tertiary, streets, paths) and their darker edges |
| `map.railway`, `map.building` | railways; buildings |
| `map.contour`, `map.contour.major`, `map.contour.label` | contour lines and their heights |
| `map.route`, `map.route.halo`, `map.marker`, `map.label` | routes and their halos; markers and their names |
| `map.text`, `map.attribution`, `map.furniture`, `map.furniture.light`, `map.panel` | scale bar, legend and credit text; the dark and light blocks of the scale bar and north arrow; the legend's panel |

Map text keeps the contrast of body text against the theme's background and sits on a thin halo of that
background, so it stays readable over water, parks and relief. Untagged data takes the `geo.area`, `geo.line`
and `geo.point` roles. A theme file changes any of them
([Custom themes](custom-themes.md)), and so does `role=` on `add_layer`:

```toml
[roles."map.water"]
fill = "#7fb3d5"

[dimensions.map]
width = 640
```

## Adding data to a document

`doc.add(data)` draws data that knows where on Earth it is (an osmnx street graph, a GeoDataFrame with a
`crs`) as a map, with the defaults: the same as `doc.add(svg.geo.Map(data))`. Geometries without a CRS keep
their own coordinates, drawn by `svg.geo.draw` ([Python objects](python-objects.md#maps-and-geometry)). A map is
a [layer](documents.md#layers) of its own holding the kinds of features as sublayers, so Inkscape lists them in
its Layers panel, a PDF lists the map as one layer and DXF files keep the nesting in each layer's name.
