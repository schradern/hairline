# Maps

`hl.map()` (Python) and `hl_map()` (R) draw regional maps for medical questions: where patients come from, how far
a base reaches, which sites grew. Both packages draw the same map from the same data, to the point.

| Question | Arguments | What it draws |
| --- | --- | --- |
| **How many, where?** | `points`, `value` | A circle by value at each place, with name and number; `previous` adds the change |
| ... split by group | `group`, `kind` | A stacked column, small bars or a donut instead of a circle |
| **How far is each place?** | `center`, `routes` | Straight lines, or your own road lines, labelled with distance and time |
| **What lies within reach?** | `center`, `rings`, `speed` | Circles at the given km as outlines, or as coloured areas with `fill_rings` |
| ... by road | `isochrones` | Driving-time areas you supply, shaded light to dark |
| **Who serves where?** | `bases`, `reach`, `by` | Where any base reaches (one colour), or a colour per base or group |
| ... from your analysis | `region_group` | Boundaries coloured by a property, such as each district's hospital |
| Orientation | `cities`, `regions` | Towns in grey where there is room; bundled German states or your own boundaries |
| Sources | `credit` | Who made the lines, areas and boundaries you supply, in the caption |

The layers combine: give the arguments of each. One thing leads, though: with numbers on the map the lines turn pale
and distances move to the tooltips. Only one layer at a time can colour the land (`fill_rings`, `isochrones` or
`bases`).

Drawing never needs the network.

## Reach of a base

```python
hospitals = pd.DataFrame({"name": ["Göttingen", "Fulda", "Marburg"],
                          "lon": [9.916, 9.678, 8.770], "lat": [51.541, 50.556, 50.802]})
figure = hl.map(routes=hospitals, center=(9.480, 51.313), center_name="Air rescue base",
                rings=[25, 50, 100], speed=220, title="Reach of an air rescue base",
                subtitle="Straight-line distance and flight time at 220 km/h")
```

```r
hl_map(routes = hospitals, center = c(9.480, 51.313), center_name = "Air rescue base",
       rings = c(25, 50, 100), speed = 220, title = "Reach of an air rescue base")
```

Rings are geodesic: every point lies the given distance from the base along the earth's surface. With `speed`
(km/h) rings and routes add the straight-line flight time, rounded to whole minutes ("50 km · 14 min"). Real
missions add start-up, climb and landing time; say so in the subtitle when it matters.

## Numbers per place

```python
figure = hl.map(points=places, value="patients", center=(9.480, 51.313), center_name="Hospital",
                title="Where transferred patients come from")
```

```r
hl_map(points = places, value = "patients", center = c(9.480, 51.313), center_name = "Hospital",
       title = "Where transferred patients come from")
```

* Circle area is in proportion to the value; the number stands beside the name. Several rows of one place add up.
* A place with 0 is a small grey dot, which the caption explains ("Grey dots: 0."). On a map with `cities`, whose dots
  are grey too, the 0 is written instead. A place without a value is left out and named in the caption.
* To show which places belong to the centre, add lines for all of them or only some, and say which in the subtitle:
  `routes=places[places["patients"] >= 50]` (R: `routes = places[places$patients >= 50, ]`).
* `show_distances=True` (`TRUE`) writes the distances below the numbers instead of only in the tooltips.
* The map widens to hold every place given. Leave far places out yourself, and say in the caption how many patients
  that concerns.

hairline shows the numbers it is given. Whether small counts may be published is your decision, before drawing.

## Distances by road

`routes=` also takes lines (LineString or MultiLineString) as GeoJSON, a GeoDataFrame or an sf object, one feature
per place, and draws them instead of the straight ones. Each needs its place's `name` and, where known, its length in
`km` and its travel time in `minutes` ("82 km · 55 min"); without `km` the line is measured. It must start or end at
the base (within 10 km), in either direction. The line is drawn smoothed, as a road has more bends than a map can
show; its length is that of the line you gave.

hairline does not route. Ask an engine once and keep the answer as a file, so the figure stays the same:

```python
import json
import requests  # your dependency, not hairline's

def road(place, base, server="http://localhost:5000"):
    reply = requests.get(f"{server}/route/v1/driving/{place.lon},{place.lat};{base[0]},{base[1]}",
                         params={"overview": "full", "geometries": "geojson"}, timeout=30)
    reply.raise_for_status()
    route = reply.json()["routes"][0]
    return {"type": "Feature", "geometry": route["geometry"],
            "properties": {"name": place.name, "km": route["distance"] / 1000, "minutes": route["duration"] / 60}}

base = (9.480, 51.313)
roads = [road(place, base) for place in places.itertuples(index=False)]
with open("roads.geojson", "w", encoding="utf-8") as file:
    json.dump({"type": "FeatureCollection", "features": roads}, file)

figure = hl.map(routes="roads.geojson", center=base, center_name="Hospital", credit="osm",
                title="Distance to the hospital by road", caption="Fastest roads: OSRM, data of 2025-11.")
```

Such a line is the fastest road, not the one driven; say so in the caption. Where only origin and number matter, the
straight lines read more easily. Send a public server the coordinates of towns or hospitals, never of patients.

## Distances as coloured areas

```python
figure = hl.map(center=(9.480, 51.313), center_name="Hospital", rings=[25, 50, 100], fill_rings=True, cities=towns,
                title="Distance to the hospital", subtitle="Straight-line distance")
```

```r
hl_map(center = c(9.480, 51.313), center_name = "Hospital", rings = c(25, 50, 100), fill_rings = TRUE, cities = towns,
       title = "Distance to the hospital", subtitle = "Straight-line distance")
```

The nearer, the darker; the legend names the distances (with `speed=`, also the flight time). For driving times see
[below](#driving-times).

`cities=` is a table of towns (`name`, `lon`, `lat`) for orientation. They give way to everything else: a town without
room, outside the map or already named on it is left out, so the table can be generous. The most important come first.

## Numbers by year or group

```python
figure = hl.map(points=by_year, value="patients", group="year", kind="stacked", colors="blues",
                title="Where transferred patients come from", subtitle="Patients per place and year")
```

```r
hl_map(points = by_year, value = "patients", group = "year", kind = "stacked", colors = "blues",
       title = "Where transferred patients come from", subtitle = "Patients per place and year")
```

`points=` then has one row per place and group; rows of the same group add up. Three kinds show the split:

| `kind` | Reads best | Width on the map |
| --- | --- | --- |
| `"stacked"` | Totals between places, and the rough make-up of each; the choice for many places or many groups | One column |
| `"bars"` | One group against another at a place | A bar per group, so for two to four groups |
| `"donut"` | Shares at a few places | A ring, its area by the total |

* Columns and bars stand on their place and share one scale over the whole map. The number beside the name is the
  total; in HTML every step shows its own.
* Steps follow the order of the legend: that of a categorical (R: a factor), otherwise that in the data. Sort the rows
  by year, or a place without the first year can put it last.
* Years and other ordered groups read best light to dark (`colors="blues"`); without `colors=` groups get distinct
  colours.
* Two places in one town can cover each other. Move one a little in the data, and say so in the caption.

## Changes over time

```python
figure = hl.map(points=centres, value="cases", previous="previous", period="2024",
                title="Stroke unit admissions by centre")
```

* `kind="circle"` (default): circle area by `value`, the largest about 2 base sizes across.
* `previous=` adds the change below the number ("+11%") and, with `period=`, to the tooltip
  ("+11% vs 2024").
* Without `value=` each location is a dot with its name.

Labels never overlap one another or the marks. Each tries eight places around its mark (right, left, above, below,
then the corners), first where it also crosses no ring or route, then further out on a leader line. The largest
location is placed first, so it gets the closest place.

## Driving times

Driving durations need a road network, which hairline does not hold. Supply isochrones as GeoJSON features (or a
GeoDataFrame / sf object), one per time, each with its minutes in a property (`minutes` by default,
`isochrone_minutes=` names another):

```python
figure = hl.map(isochrones="isochrones.geojson", center=(11.08, 49.45), center_name="Hospital", credit="osm",
                title="Driving times to the hospital")
```

The longest time is drawn first and lightest; each shorter time lies on top, darker. The legend reads from the
shortest.

## Several bases: coverage and catchment areas

`bases=` takes a table of locations (the same `lon`, `lat` and `name` columns). Every place on the land goes to its
nearest base; what the colours say depends on the question:

* **Where can it be provided?** (ECMO, a stroke unit, air rescue within 60 km): give `reach=` in km and no `by`. The
  land within reach of any base is one colour, the gaps stay grey, and the legend reads "Within 60 km of a base"
  (with `speed=`, "Within 60 km · 16 min of a base").
* **Who serves where?** (competition, catchment areas, Einzugsbereiche): give `by=` a column naming each base's
  group, such as its operator, or `by="name"` for a colour per base. With `reach=` the areas end at the reach;
  without it they cover the regions that hold a base, so a map of two states ends at their border.

```python
hl.map(bases=stations, reach=60, speed=220, title="Air rescue coverage")
hl.map(bases=hospitals, by="name", title="Nearest university hospital")
hl.map(bases=units, by="operator", reach=50, title="Stroke units by operator")
```

The areas are opaque tints of the group colours, so neighbouring areas never mix and the legend squares match what
the map shows; the boundaries run over them as white hairlines. "Nearest" is the straight-line distance: the
border between two areas is the line halfway between their bases, measured in the map's projection (within a few
hundred metres of the true one on a regional map).

### Road-based catchment areas

The nearest hospital by road is often not the nearest in a straight line: rivers, mountains and motorways move the
borders. hairline draws the result of such an analysis; it does not route. Two ways in:

* **Districts assigned to hospitals.** Compute, for each district (or postcode area), the hospital with the
  shortest driving time, with OSRM's table service (one request: districts' centroids as sources, hospitals as
  destinations, the smallest duration per row). Put the hospital's name in a property of each district feature and
  name that property: `hl.map(districts, region_group="hospital", points=hospitals)`. The same works for observed
  catchment areas from admission data (each district's most frequent hospital).
* **Drive-time polygons per hospital.** Ask openrouteservice or Valhalla for each hospital's isochrone, give each
  polygon a `hospital` property, and pass the collection the same way: `hl.map(polygons, region_group="hospital")`.
  Where polygons overlap, the later feature is drawn over the earlier.

```python
import geopandas  # your dependency, not hairline's

districts = geopandas.read_file("districts.gpkg").to_crs(4326)
centroids = districts.representative_point()
coordinates = [(point.x, point.y) for point in centroids] + list(zip(hospitals.lon, hospitals.lat))
reply = requests.get("http://localhost:5000/table/v1/driving/" + ";".join(f"{x},{y}" for x, y in coordinates),
                     params={"sources": ";".join(map(str, range(len(districts)))),
                             "destinations": ";".join(str(len(districts) + index) for index in range(len(hospitals))),
                             "annotations": "duration"}, timeout=60)
reply.raise_for_status()
durations = reply.json()["durations"]  # seconds; None where no road connects
districts["hospital"] = [hospitals["name"].iloc[min(range(len(row)), key=lambda index: row[index] or float("inf"))]
                         for row in durations]
figure = hl.map(districts, region_group="hospital", points=hospitals, title="Nearest hospital by road")
```

Say in the caption which engine, profile and data date the times come from ("Driving times: OSRM car profile,
OpenStreetMap data of 2025-11"), and add `credit="osm"`.

## Colours and brand

A map takes the active brand (`hl.use(brand=...)`, `hl_use(brand = ...)`; see the [colour guide](colours.md)) in
every layer: routes, circles and coverage its first colour, groups its palette, distances and driving times its
sequential ramp, texts and the base its foreground, and the land a light tint of its first colour. A brand file that
sets `band` under `defaults: hairline:` gives the land that colour instead.

`colors=` overrides it for one map: a single colour (`"#7a1f3d"`) for routes, circles or coverage, a mapping of names
to colours for groups, or a ramp's name (`"teals"`) for distances, driving times or ordered groups.

## Sources and licences

Maps are made of other people's data, and most licences ask for their name. hairline puts credits in the caption, so
they travel with the figure:

* **Bundled boundaries** are credited by themselves ("Boundaries: Natural Earth.").
* **`credit="osm"`** adds "© OpenStreetMap contributors (openstreetmap.org/copyright)", in the figure's language. Use it
  for boundaries, roads and driving times from OpenStreetMap, also by way of OSRM, Valhalla or openrouteservice. The
  address is written out because a printed figure has no link.
* **Any other source** goes in as text, and several as a list: `credit=["© GeoBasis-DE / BKG (2025)", "osm"]`.
* **An attribution in the GeoJSON** (`attribution`, at the top or under `metadata`, as openrouteservice writes it) is
  used without your doing anything.
* **When nobody is named** for boundaries, lines or areas you supply, a warning says so. `credit=False` (`FALSE`)
  says none is due, for data of your own. A caption with a © or OpenStreetMap in it also counts.

What hairline cannot check: whether the credit is the right one, and what else a licence asks. OpenStreetMap's
[attribution guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines) cover maps in print and on
screen, but not driving-time areas by name; crediting them too is the safe reading. Passing on the data itself, rather
than a figure, has further conditions (ODbL). This is not legal advice.

## Boundaries

`regions="germany_states"` (the default) is the 16 German states from Natural Earth 1:10m, simplified to about
400 m and 70 KB. Natural Earth is in the public domain; hairline still credits it in the caption ("Boundaries:
Natural Earth."), as good practice. `regions=None` draws no boundaries.

Your own boundaries can be:

* a GeoJSON file (`.geojson`, `.json`) or the parsed GeoJSON (a dict in Python, a list from `jsonlite` in R),
* a GeoDataFrame or any object with `__geo_interface__` (Python), an sf object (R),
* any other file geopandas or sf can read (shapefile, GeoPackage), when that package is installed
  (`pip install hairline[maps]`, `install.packages("sf")`).

Coordinates must be longitude and latitude (EPSG:4326); GeoDataFrames and sf objects are transformed for you. Each
feature's name comes from its `name` property (`region_name=` names another). Holes in polygons are not cut out: a
region inside another (Berlin in Brandenburg) is drawn over it. Name your source with `credit=`.

### More detailed boundaries

| Need | Source | Licence | Notes |
| --- | --- | --- | --- |
| German districts (Kreise) | BKG VG250 or VG2500 (gdz.bkg.bund.de) | dl-de/by-2-0: credit "© GeoBasis-DE / BKG (year)" | Shapefile or GeoPackage in UTM; geopandas / sf read and transform it |
| Municipalities, postcodes | BKG VG250; OpenStreetMap | dl-de/by-2-0; ODbL: credit "© OpenStreetMap contributors" | ODbL applies share-alike to derived databases |
| Other countries | Natural Earth admin-1 / admin-0 | Public domain | 1:10m is plenty for regional maps |

Simplify large files before drawing: a printed map cannot show detail finer than about 0.1 mm, which is a few
hundred metres on a state map. `mapshaper -simplify 5% keep-shapes` or `geopandas.GeoSeries.simplify(0.003)` /
`sf::st_simplify(dTolerance = 300)` keep shapes recognisable at a fraction of the size. `tools/build_map_data.py`
shows how the bundled states were made.

## Projection

The map uses an azimuthal equidistant projection centred on the base (`center`), or on the middle of what the map
shows when there is none. Distances and bearings from the centre are true, so rings are exact circles and routes
from the base straight lines. Around the edge of a regional map (a few hundred km), areas and shapes stretch by
well under 1 %. The earth is a sphere of the mean radius (6371.0088 km): over these distances it differs from the
WGS84 ellipsoid by under 0.5 %, far less than the line widths. North is up. The map fills the panel's width and the
figure takes the height the map needs (at most 1.4 times its width); a scale bar appears when no ring shows the
distances.

## Going further: routing engines

hairline never calls a routing service: a figure must draw the same tomorrow, offline, and patient locations should
not leave your network by accident. Compute driving times with an engine you choose, then pass the result in.

**Self-hosted OSRM** (open source, OpenStreetMap data, runs in Docker on a laptop for one country). The table
service gives driving durations in seconds between sources and destinations:

```python
import requests  # your dependency, not hairline's

coordinates = ";".join(f"{lon},{lat}" for lon, lat in [base, *sites])
reply = requests.get(f"http://localhost:5000/table/v1/driving/{coordinates}",
                     params={"sources": "0", "annotations": "duration"}, timeout=30)
reply.raise_for_status()
minutes = [seconds / 60 for seconds in reply.json()["durations"][0][1:]]
```

Put the minutes in your points table (`value="minutes"`), or draw the roads themselves (see
"Distances by road"). A `null` duration means no route was found.

**openrouteservice** (self-hosted or the hosted API with a key) returns isochrones as GeoJSON. A POST to
`/v2/isochrones/driving-car` with `{"locations": [[lon, lat]], "range": [900, 1800, 2700], "range_type": "time"}`
asks for 15, 30 and 45 minutes (ranges in seconds). Each returned feature carries its range in its properties
(`value`, in seconds, at the time of writing; check your server's response). Convert to minutes and pass the
collection:

```python
collection = reply.json()
for feature in collection["features"]:
    feature["properties"]["minutes"] = feature["properties"]["value"] / 60
figure = hl.map(isochrones=collection, center=base, center_name="Hospital")
```

The hosted API limits driving isochrones to one hour and a few locations per request; a self-hosted instance has no
such limits. Valhalla offers the same isochrones and is a good alternative.

Whichever engine you use, state it and its data date in the caption ("Driving times: OSRM, OpenStreetMap data of
2025-11"), and add `credit="osm"`.

## Interactive export

In HTML, rings, routes, driving-time areas and every mark show a tooltip (a donut's or bar chart's groups highlight
together across the map). The alt text names the largest location and the rings.
