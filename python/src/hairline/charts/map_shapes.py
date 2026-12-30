"""Boundaries for maps: GeoJSON read from a bundled set, a file, a parsed dict or any object with
`__geo_interface__` (a GeoDataFrame, a shapely shape), each feature reduced to its name and outer rings in longitude
and latitude; polygons clipped to the map's rectangle in pt. Mirrored in R's map_shapes.R."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from hairline.tokens import load_tokens

Ring = list[list[float]]
GEOJSON_SUFFIXES = (".geojson", ".json")


def bundled_regions() -> dict[str, str]:
    """Bundled boundary sets and their attribution: {'germany_states': 'Natural Earth'}."""
    return dict(load_tokens()["map"]["bundled"])


def read_collection(source: object) -> tuple[dict, str | None]:
    """The GeoJSON of `source` and the attribution of a bundled set (None for the user's own data)."""
    if isinstance(source, str) and source in bundled_regions():
        path = resources.files("hairline").joinpath("data", "geodata", f"{source}.geojson")
        return json.loads(path.read_text(encoding="utf-8")), bundled_regions()[source]
    if isinstance(source, (str, Path)):
        return read_file(Path(source)), None
    if hasattr(source, "__geo_interface__"):
        return in_degrees(source).__geo_interface__, None
    if isinstance(source, dict):
        return source, None
    raise TypeError(f"hairline: map: boundaries must be a bundled set ({', '.join(bundled_regions())}), a GeoJSON "
                    f"file, a parsed GeoJSON dict or a GeoDataFrame; got {type(source).__name__}")


def read_file(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"hairline: map: no boundary file at {path}")
    if path.suffix.lower() in GEOJSON_SUFFIXES:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(f"hairline: map: {path} is not valid GeoJSON ({error})") from error
    try:
        import geopandas
    except ImportError as error:
        raise ImportError(f"hairline: map: reading {path.suffix} files ({path.name}) needs geopandas; install it "
                          "or convert the file to GeoJSON") from error
    return in_degrees(geopandas.read_file(path)).__geo_interface__


def in_degrees(frame: object) -> object:
    """A GeoDataFrame in longitude and latitude (EPSG:4326); other objects as they are."""
    crs = getattr(frame, "crs", None)
    if crs is not None and hasattr(frame, "to_crs") and crs.to_epsg() != 4326:
        return frame.to_crs(4326)
    return frame


def features_of(collection: dict) -> list[dict]:
    kind = collection.get("type")
    if kind == "FeatureCollection":
        return list(collection.get("features") or [])
    if kind == "Feature":
        return [collection]
    return [{"type": "Feature", "properties": {}, "geometry": collection}]


def outer_rings(geometry: dict | None) -> list[Ring]:
    """Each polygon's outer ring; holes are left out (a region inside another is drawn over it)."""
    if not geometry:
        return []
    kind = geometry.get("type")
    if kind == "Polygon":
        return [geometry["coordinates"][0]] if geometry["coordinates"] else []
    if kind == "MultiPolygon":
        return [polygon[0] for polygon in geometry["coordinates"] if polygon]
    if kind == "GeometryCollection":
        return [ring for part in geometry.get("geometries", []) for ring in outer_rings(part)]
    return []


def lines_of(geometry: dict | None) -> list[list]:
    """The lines of a LineString or MultiLineString, also inside a collection; none for other geometries."""
    kind = (geometry or {}).get("type")
    if kind == "LineString":
        return [geometry["coordinates"]]
    if kind == "MultiLineString":
        return list(geometry["coordinates"])
    if kind == "GeometryCollection":
        return [line for part in geometry.get("geometries", []) for line in lines_of(part)]
    return []


def line_parts(geometry: dict | None, where: str) -> list[Ring]:
    """A route's lines as checked points; a line needs two."""
    return [checked_ring(line, where) for line in lines_of(geometry) if len(line) > 1]


def checked_ring(ring: list, where: str) -> Ring:
    points = [[float(point[0]), float(point[1])] for point in ring]
    for lon, lat in points:
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError(f"hairline: map: {where} has the coordinate ({lon:g}, {lat:g}), outside longitude and "
                             "latitude; give coordinates in EPSG:4326")
    return points


def regions_from(collection: dict, name_property: str, what: str) -> list[dict]:
    """[{'name', 'properties', 'rings'}] per feature with polygons, in input order."""
    regions = []
    for index, feature in enumerate(features_of(collection)):
        properties = feature.get("properties") or {}
        name = str(properties.get(name_property, f"{what} {index + 1}"))
        rings = [checked_ring(ring, f"{what} '{name}'") for ring in outer_rings(feature.get("geometry"))]
        if rings:
            regions.append({"name": name, "properties": properties, "rings": rings})
    return regions


def contains(ring: Ring, point: list[float]) -> bool:
    """Whether the point lies inside the ring (even-odd ray casting in longitude and latitude)."""
    x, y, found = point[0], point[1], False
    for index, (x1, y1) in enumerate(ring):
        x2, y2 = ring[index - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            found = not found
    return found


def clip_edge(points: Ring, inside, crossing) -> Ring:
    """One step of Sutherland-Hodgman: the polygon on the kept side of one edge."""
    found = []
    for index, current in enumerate(points):
        previous = points[index - 1]
        if inside(current):
            if not inside(previous):
                found.append(crossing(previous, current))
            found.append(current)
        elif inside(previous):
            found.append(crossing(previous, current))
    return found


def clipped(points: Ring, rect: list[float]) -> Ring:
    """The polygon cut to the rectangle [left, top, right, bottom]; empty when it lies outside."""
    left, top, right, bottom = rect

    def at_x(x):
        return lambda a, b: [x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])]

    def at_y(y):
        return lambda a, b: [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), y]
    edges = [(lambda p: p[0] >= left, at_x(left)), (lambda p: p[0] <= right, at_x(right)),
             (lambda p: p[1] >= top, at_y(top)), (lambda p: p[1] <= bottom, at_y(bottom))]
    for inside, crossing in edges:
        if not points:
            return []
        points = clip_edge(points, inside, crossing)
    return points if len(points) >= 3 else []
