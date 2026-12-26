# Maps

`vs.geo.Map` draws geographic data as a map: projected onto the page with north up and true to aspect, each
kind of feature in its own layer, colored by the theme. It takes what map tools hand you: GeoDataFrames
(buildings, water, parks), street networks from [osmnx](https://osmnx.readthedocs.io/), shapely geometries
and GeoJSON. Routes, markers, contour lines, hill shading, a scale bar, a north arrow, a legend and the data's
credits go on top. Everything stays editable SVG, and the layers open as layers in Inkscape and PDF readers.
Maps need `pip install "vecscript[geo]"` for data from OpenStreetMap and for projections other than
vecscript's own ([extras](../start/extras.md)). The data can come from other providers too
([Other map providers](#other-map-providers)).

## A town from OpenStreetMap

`vs.geo.place` looks a place up in OpenStreetMap and fetches its water, green areas, streets and buildings
through osmnx, the square `dist` meters around it:

```python
import vecscript as vs

lawrence = vs.geo.place("Lawrence, Massachusetts", dist=400, network="walk", width=600)
lawrence.scale_bar()
lawrence.north_arrow()
lawrence
```

That is downtown Lawrence, Massachusetts: the North Canal and its mills, Campagnone Common, and the Merrimack
River in the corner. `network="walk"` asks for every street and path a walker can take (`"drive"`, `"bike"`
and `"all"`, the default, are the others). The map credits "© OpenStreetMap contributors" in its bottom right
corner, as OpenStreetMap's license asks; `attribution="..."` adds your own sources after it.

The first time a place is asked for, the data comes from the network; it is kept in vecscript's cache, so the
same call later reads the disk and works offline (`cache=False` fetches it again). vecscript ships this request
of Lawrence in its cache already, so this page draws it without a network.

## Draw the data

`vs.geo.fetch` gives the data `place` draws, without the map: a street graph and GeoDataFrames, with the shapes
osmnx gives (a networkx graph whose nodes have `x` and `y` and whose edges have `highway`, `name`, `length` and
`geometry`; GeoDataFrames whose columns are OpenStreetMap tags). Hand a map the data. Each kind of feature goes
into its own layer, stacked the way maps are (land use, water, roads, buildings) whatever order the data comes
in. Roads are drawn by class, as wide as they are on the ground (or the theme's width, if that is wider), each on
a darker edge:

```python
import vecscript as vs

town = vs.geo.fetch("Lawrence, Massachusetts", dist=400, network="walk")
m = vs.geo.Map(town.buildings, town.streets, town.water, town.green, bounds=town.bounds, width=560)
m
```

`vs.geo.Map(*town)` draws every layer the data has, and `vs.geo.place(...)` is that map in one call. The region
shown is the data's (streets run on past the square asked for), unless you give `bounds=(west, south, east,
north)`, here the square fetched, or `center=(lon, lat)` with `dist=` in meters. `width=` and `height=` set the page size; give one and the other follows the region, give both and the
map fills the page, showing more land on the longer side. `padding=` keeps the region clear of the edges, and
`m.layers` holds the layers by name.

`m.add(data)` draws more data into the map later; `m.add_layer(data, label=, role=, crs=, keep=)` names the
layer, styles every feature with one theme role, says which CRS data without one is in, and chooses the
properties kept as `data-*` attributes (the `name` property also becomes the element's label).

## Routes, places and labels

`m.route(waypoints)` draws a line through longitude and latitude pairs on a light halo. With
`along=True` it follows the streets the map drew instead: each waypoint meets the street nearest it, and the
route takes the shortest way between those points along each street's curve, with a short straight piece from
the street to a waypoint that is off it, so the line reaches every marker (`along=graph` follows another street
graph). `m.marker(point, "name")` puts a dot with its name beside it, and `m.to_page((lon, lat))` gives the
map position of any place, so you can place your own elements relative to the map. `town.find(name)` gives a
point on the feature of that name, as longitude and latitude: inside a building or park, halfway along a canal
or street. A part of a name does when it is a part of no other name, and a misspelled one raises an error
offering the closest names:

```python
church = town.find("Saint Mary of the Assumption Church")
hall = town.find("City Hall")
mill = town.find("Pacific Mills Lofts Building 1")
walk = m.route([church, hall, mill], along=True, label="Walk")
for place, name in ((church, "St. Mary's"), (hall, "City Hall"), (mill, "Pacific Mills")):
    m.marker(place, name)
canal = m.add(vs.text("North Canal", font_size=10, font_style="italic"))
canal.bottom_center = m.to_page(town.find("North Canal"))
m
```

Without `along=` the route would cut straight across the blocks. A waypoint the graph cannot reach from the one
before it (across a one-way street, or on a piece of the graph cut off from the rest) raises an error naming
both. `m.from_page(point)` goes back from the page to longitude and latitude. Both take `crs=` for coordinates in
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
the corner it sits in (`"bottom_left"`, `"top_right"`, ...). The scale bar sits above the credit in the bottom
right here. Given no corner, each piece takes a free one: where it covers the least of the markers and the
other furniture, then of the routes. Between equally free corners the scale bar prefers bottom left, the north
arrow top right and the legend top left, so draw furniture last, after the markers, and it keeps clear of them
(here St. Mary's has the top left, so the legend goes bottom left). They are components too, to build and place
yourself: `vs.geo.ScaleBar(500, "m", size=120)`, `vs.geo.NorthArrow(angle=12)`,
`vs.geo.Legend([("Water", "map.water", "area")])`.

## Terrain

An elevation grid (a 2D array of heights, row 0 along the north edge, and the box it spans) becomes hill
shading and contour lines, reprojected so they line up with every other layer. Here a made-up hill rises over
the town's box:

```python
import numpy as np

rows, columns = np.mgrid[-1:1:80j, -1:1:80j]
heights = 180 + 70 * np.exp(-4 * ((columns + 0.4) ** 2 + (rows - 0.3) ** 2)) + 20 * columns
area = town.bounds
hills = vs.geo.Map(*town, bounds=area, width=560)
hills.hillshade(heights, area, exaggeration=3)
hills.contours(heights, area, levels=12)
hills
```

`hillshade` darkens slopes facing away from the light (`azimuth=315`, the north-west, `altitude=45`) and
leaves flat ground clear; `strength=` sets the darkest shade. On a dark theme the lit slopes are kept faint
(the `map.hillshade.light` role), so the relief reads as shadow. `contours` draws about `levels` lines at a round
interval (or the levels you list), every `major`-th one bolder with its height written along it. Both take
`crs=` for a grid in another system and `origin="lower"` for a grid whose first row is the south edge.

## Projections

A map of longitude and latitude data uses vecscript's local projection, centered on the map: distances from
the middle are true and north is straight up, which suits towns and regions and needs no extra library. Give
`crs="EPSG:32633"` (any CRS pyproj knows) for another projection; a map whose data is already projected, such
as an osmnx graph after `ox.project_graph`, keeps that projection. `m.crs` is the map's CRS as text, so
geopandas reprojects into it:

```python
print(m.crs)
if town.buildings is not None:  # a layer the place has none of is None
    print(town.buildings.to_crs(m.crs).total_bounds.round())
```

Data that names no CRS (shapely geometries, GeoJSON) is taken as longitude and latitude, as GeoJSON is;
`add_layer(data, crs=...)` says otherwise.

## Themes and styles

Every color, width and font comes from theme roles, so a theme restyles the map, and a dark theme draws a dark
map. Colors, fonts and the legend, scale bar and north arrow follow a theme set later; the sizes drawn into the
features (the map's width when it is given no size, road widths and casings, marker dots and the margins of its
furniture) come from the nearest theme when the map is built:

```python
doc = vs.Document.from_object(m)
doc.theme = vs.themes.get("default").dark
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
| `map.hillshade.shadow`, `map.hillshade.light` | the shadowed and the lit slopes of hill shading (their `opacity`) |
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
`crs`) as a map, with the defaults: the same as `doc.add(vs.geo.Map(data))`. Geometries without a CRS keep
their own coordinates, drawn by `vs.geo.draw` ([Python objects](python-objects.md#maps-and-geometry)). A map is
a [layer](documents.md#layers) of its own holding the kinds of features as sublayers, so Inkscape lists them in
its Layers panel, a PDF lists the map as one layer and DXF files keep the nesting in each layer's name.

## Other map providers

`vs.geo.place` and `vs.geo.fetch` get their data from a map provider, `provider="osm"` (OpenStreetMap through
osmnx) unless you name another; `vs.geo.providers` lists them. A provider is a `vs.geo.MapProvider` subclass
with the credit its data needs and a `download` method that turns a place, or a point and a distance, into a
`vs.geo.MapData`: a street graph and GeoDataFrames of water, green areas and buildings, in longitude and
latitude. Register it and maps can use it; vecscript caches what it downloads and credits it on every map:

```python
import geopandas as gpd
from shapely.geometry import box


@vs.registry.map_provider(name="survey")
class Survey(vs.geo.MapProvider):
    attribution = "© City survey"

    def download(self, query, *, dist, layers, network):
        if isinstance(query, str):
            raise ValueError("the survey takes a point, not a place name")
        lon, lat = query
        footprint = box(lon - 0.0004, lat - 0.0003, lon + 0.0004, lat + 0.0003)
        houses = gpd.GeoDataFrame({"building": ["yes"], "name": ["Town hall"]}, geometry=[footprint],
                                  crs="EPSG:4326")
        return vs.geo.MapData(footprint.bounds, center=(lon, lat), dist=dist, buildings=houses)


survey = vs.geo.place(hall, dist=100, provider="survey", cache=False, width=200)
survey
```

The tags are OpenStreetMap's keys and values (`highway=residential`, `building=yes`, `natural=water`,
`leisure=park`, `name`), whichever provider the data comes from: the map's roles read them, so a provider whose
data says things another way translates at the boundary, in `download`. A provider with basemap tiles names
their URL template in `tiles`.
