# Maps

`hl.map()` (Python) and `hl_map()` (R) draw regional maps for medical questions: where patients come from, how far
a base reaches, which sites grew. Both packages draw the same map from the same data, to the point.

| Layer | Argument | What it draws |
| --- | --- | --- |
| Boundaries | `regions` | Bundled German states, or your own GeoJSON / GeoDataFrame / sf object |
| Reach rings | `center`, `rings`, `speed` | Geodesic circles at the given km, labelled with distance (and flight time) |
| Flight routes | `routes` | Great-circle lines from the base, labelled with distance (and flight time) |
| Driving times | `isochrones` | Polygons you supply, one per time, nested and shaded light to dark |
| Several bases | `bases`, `reach`, `by` | Where any base reaches (one colour), or who serves where (a colour per base or group) |
| Grouped regions | `region_group` | Boundaries coloured by a property, such as each district's hospital |
| Charts on locations | `points`, `value`, `previous`, `group`, `kind` | Circles, small bars or small donuts with name, count and change |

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

## Charts on locations

```python
figure = hl.map(points=centres, value="cases", previous="previous", period="2024",
                title="Stroke unit admissions by centre")
```

* `kind="circle"` (default): circle area by `value`, the largest 2 base sizes across.
* `kind="bars"` or `"donut"`: one row per location and group (`group=`), bars on one scale for the whole map, donut
  area by the location's total. The groups get their colours as in every chart and a key in the legend row.
* `previous=` adds the change to the label ("1,890 · +11%") and, with `period=`, to the tooltip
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
figure = hl.map(isochrones="isochrones.geojson", center=(11.08, 49.45), center_name="Hospital",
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
OpenStreetMap data of 2025-11"), and credit OpenStreetMap.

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
region inside another (Berlin in Brandenburg) is drawn over it. Credit your source in `caption=`.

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

Put the minutes in your points table (`value="minutes"`), or in the subtitle of a route map. A `null` duration
means no route was found.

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
2025-11"), and credit OpenStreetMap.

## Interactive export

In HTML, rings, routes, driving-time areas and every mark show a tooltip (a donut's or bar chart's groups highlight
together across the map). The alt text names the largest location and the rings.
