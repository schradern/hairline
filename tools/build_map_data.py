"""Build the bundled map boundaries from a Natural Earth download (public domain, naturalearthdata.com).

    python tools/build_map_data.py --source ne_10m_admin_1_states_provinces.geojson

writes tokens/geodata/germany_states.geojson: the 16 German states, each ring simplified (Douglas-Peucker, about
400 m) and its coordinates rounded to 3 decimals (about 100 m), with the properties `name` and `iso`. Run
tools/sync_tokens.py afterwards to copy it into both packages. Drawing a map never needs the network; only this
tool reads the (large) source file.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TARGET = REPO / "tokens" / "geodata" / "germany_states.geojson"
COUNTRY = "DEU"
# Tolerance in degrees of latitude (about 400 m); longitude is scaled by the cosine of the country's mean latitude.
TOLERANCE_DEGREES = 0.004
MEAN_LATITUDE = 51.0
DIGITS = 3
SMALLEST_RING = 4


def distance_to_segment(point: list[float], start: list[float], end: list[float]) -> float:
    scale = math.cos(math.radians(MEAN_LATITUDE))
    px, py = point[0] * scale, point[1]
    ax, ay, bx, by = start[0] * scale, start[1], end[0] * scale, end[1]
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def simplified(points: list[list[float]]) -> list[list[float]]:
    """Douglas-Peucker without recursion, keeping the first and last point."""
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        far, index = 0.0, first
        for position in range(first + 1, last):
            gap = distance_to_segment(points[position], points[first], points[last])
            if gap > far:
                far, index = gap, position
        if far > TOLERANCE_DEGREES:
            keep[index] = True
            stack += [(first, index), (index, last)]
    return [[round(x, DIGITS), round(y, DIGITS)] for (x, y), kept in zip(points, keep, strict=True) if kept]


def simplified_polygons(geometry: dict) -> list[list[list[list[float]]]]:
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    found = []
    for polygon in polygons:
        rings = [simplified(ring) for ring in polygon]
        rings = [ring for ring in rings if len(ring) >= SMALLEST_RING]
        if rings:
            found.append(rings)
    return found


def build(source: Path) -> dict:
    collection = json.loads(source.read_text(encoding="utf-8"))
    features = []
    for feature in collection["features"]:
        properties = feature["properties"]
        if properties.get("adm0_a3") != COUNTRY:
            continue
        polygons = simplified_polygons(feature["geometry"])
        features.append({"type": "Feature", "properties": {"name": properties["name"],
                                                           "iso": properties["iso_3166_2"]},
                         "geometry": {"type": "MultiPolygon", "coordinates": polygons}})
    if not features:
        raise ValueError(f"build_map_data: no features of {COUNTRY} in {source}; is it the admin-1 file?")
    features.sort(key=lambda feature: feature["properties"]["name"])
    return {"type": "FeatureCollection", "name": "germany_states",
            "attribution": "Natural Earth", "features": features}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True,
                        help="ne_10m_admin_1_states_provinces.geojson from Natural Earth")
    arguments = parser.parse_args()
    collection = build(arguments.source)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(collection, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
