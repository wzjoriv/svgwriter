# Maps

You will build: a map of a small made-up island, drawn from GeoJSON map data, with a lake, a river and
three towns, then saved as GeoJSON and read back.

Run it from this folder with ``python maps.py``, or open ``maps.ipynb``. Nothing extra to install: GeoJSON
is plain data. Shapely and geopandas shapes work the same way when you have them.

```python
import svgwriter as svg
```

GeoJSON describes places with coordinates: a `Polygon` is an area (its second ring is a hole), a
`LineString` a line and a `Point` a spot. Here the island is a polygon with a lake cut out of it.
Coordinates are longitude and latitude, in degrees.

```python
ISLAND = [[0, 0], [3, -0.4], [5.5, 0.6], [6, 2.6], [4.4, 4.2], [1.6, 3.8], [-0.3, 2.2], [0, 0]]
LAKE = [[2.2, 1.6], [3.2, 1.4], [3.5, 2.2], [2.6, 2.6], [2.2, 1.6]]
island = {"type": "Feature", "id": "island", "properties": {"name": "Pebble Island"},
          "geometry": {"type": "Polygon", "coordinates": [ISLAND, LAKE]}}
shape = svg.geo.draw(island, scale=60)
shape.update(fill="#bbf7d0", stroke="#15803d", stroke_width=2)
svg.Document.from_object(shape)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Maps" width="380"></p>

Maps point north up, but SVG's y grows downwards, so `draw` flips y for you. `scale=60` makes one degree
60 units wide, since a map in degrees would be tiny.

```python
river = {"type": "Feature", "properties": {"name": "Reed River"},
         "geometry": {"type": "LineString", "coordinates": [[3.5, 2.2], [4.2, 2.0], [4.6, 1.2], [5.8, 1.4]]}}
towns = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"name": name}, "geometry": {"type": "Point", "coordinates": spot}}
    for name, spot in (("Northport", [2.0, 3.5]), ("Mill End", [4.9, 0.9]), ("Saltby", [1.0, 0.6]))]}
print([feature["properties"]["name"] for feature in towns["features"]])
```

```text
['Northport', 'Mill End', 'Saltby']
```

Put everything on one map: sea, island, river and towns. Each drawn feature keeps its `name` as a label
you can read back with `element.label`. `fit` sizes the page to the map, and the sea, a rect as big as
the page, goes behind everything with `to_back`.

```python
FONT = "Arial, Helvetica, sans-serif"
world = svg.Document()
world.add(shape)
world.add(svg.geo.draw(river, scale=60)).update(fill="none", stroke="#0284c7", stroke_width=3,
                                                 stroke_linecap="round")
places = world.add(svg.geo.draw(towns, scale=60, radius=5))
for town in places:
    town.update(fill="#b91c1c", stroke="white", stroke_width=1.5)
    name = world.text(town.label, font_size=12, fill="#1f2937", font_family=FONT)
    name.center_left = town.center_right + (4, 0)
world.fit_to_content(padding=30)
box = world.view_box
world.rect(box.min_x, box.min_y, box.width, box.height, fill="#e0f2fe").to_back()
world
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Maps" width="440"></p>

Save the map as an SVG, and the towns as GeoJSON that other map tools open. Each top-level shape becomes
one feature, named by its label, and `scale=60` turns units back into degrees. Reading the file draws
the towns again.

```python
world.save("03_map.svg")
town_map = svg.Document()
for feature in towns["features"]:
    town_map.add(svg.geo.draw(feature, scale=60))
town_map.save("03_towns.geojson", scale=60)
back = svg.Document.open("03_towns.geojson")
print([town.label for town in back])
print(svg.geo.features(town_map, scale=60)["features"][0]["geometry"])
```

```text
['Northport', 'Mill End', 'Saltby']
{'type': 'Point', 'coordinates': [2.0, 3.5]}
```

`draw` keeps the coordinates as they are. `svg.geo.Map` projects longitude and latitude onto the page
instead, so distances come out true, and stacks land, water and places in layers styled by the theme.
`add_layer(..., role=)` picks the look of data that has no map tags (the first layer also sets the region
shown), `marker` puts a named dot on a place, and the scale bar measures the real distance. The Maps guide
draws real towns from OpenStreetMap the same way.

```python
atlas = svg.geo.Map(width=420, padding=24)
atlas.add_layer(island, role="map.park")
atlas.add_layer(river, role="map.waterway")
for town in towns["features"]:
    atlas.marker(town["geometry"]["coordinates"], town["properties"]["name"])
atlas.scale_bar()
atlas.north_arrow()
atlas
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 3 of Maps" width="436"></p>

Next: [12.1 Project files](../../12_capstone/01_project_files/) starts a whole design project
from the command line.
