"""Routes between a map's base and its places, in longitude and latitude: a table of places, each on a great circle,
or lines the user supplies (roads from a routing engine). They show distances; numbers belong to `points`. Texts are
settled here, so the geometry only places them. Mirrored in R's map_routes.R."""

from __future__ import annotations

from collections.abc import Sequence
from numbers import Real

import pandas as pd

from hairline.charts.common import check_columns
from hairline.charts.map_projection import distance_km
from hairline.charts.map_shapes import features_of, line_parts, lines_of, read_collection
from hairline.charts.map_spec import distance_text, place_point
from hairline.numbers import auto_digits, format_number, word
from hairline.settings import current_settings
from hairline.tokens import load_tokens

# Properties of a supplied line: its length in km and its travel time in minutes.
LENGTH, MINUTES = "km", "minutes"


def supplied_lines(routes: object) -> dict | None:
    """The GeoJSON of `routes` when it holds lines; None for a table of places (also one with point geometries)."""
    is_table = isinstance(routes, pd.DataFrame)
    if is_table and not hasattr(routes, "__geo_interface__"):
        return None
    collection, _ = read_collection(routes)
    has_lines = any(lines_of(feature.get("geometry")) for feature in features_of(collection))
    return None if is_table and not has_lines else collection


def table_routes(routes: pd.DataFrame, columns: dict, center: list[float]) -> list[dict]:
    """One route per row, along the great circle."""
    check_columns(routes, [columns["lon"], columns["lat"], columns["name"]])
    found = []
    for _, row in routes.iterrows():
        name = str(row[columns["name"]])
        point = place_point(row, columns, name)
        found.append({"name": name, "point": point, "paths": None, "minutes": None,
                      "distance": distance_km(center, point)})
    return found


def property_number(properties: dict, key: str, name: str) -> float | None:
    """A line's number under `key`; None where it has none."""
    given = properties.get(key)
    if given is None or pd.isna(given):
        return None
    if isinstance(given, bool) or not isinstance(given, Real):
        raise ValueError(f"hairline: map: '{key}' of the route '{name}' must be a number; got {given!r}")
    return float(given)


def line_length(paths: list[list[list[float]]]) -> float:
    return sum(distance_km(start, end) for path in paths for start, end in zip(path, path[1:], strict=False))


def far_end(paths: list[list[list[float]]], center: list[float], name: str) -> list[float]:
    """The place a line leads to: its end away from the base, whichever way it was drawn."""
    ends = sorted([paths[0][0], paths[-1][-1]], key=lambda point: distance_km(center, point))
    nearest, allowed = distance_km(center, ends[0]), load_tokens()["map"]["route_base_km"]
    if nearest > allowed:
        raise ValueError(f"hairline: map: the route '{name}' neither starts nor ends at the base; its nearest end is "
                         f"{format_number(nearest, 0)} km away (at most {allowed})")
    return ends[1]


def line_route(feature: dict, index: int, columns: dict, center: list[float]) -> dict:
    properties = feature.get("properties") or {}
    given = properties.get(columns["name"])
    if given is None or pd.isna(given):
        raise ValueError(f"hairline: map: route {index + 1} has no property '{columns['name']}'; found "
                         f"{', '.join(sorted(properties)) or 'none'}")
    name = str(given)
    paths = line_parts(feature.get("geometry"), f"route '{name}'")
    if not paths:
        raise ValueError(f"hairline: map: the route '{name}' has no line; give a LineString or MultiLineString")
    length = property_number(properties, LENGTH, name)
    return {"name": name, "point": far_end(paths, center, name), "paths": paths,
            "minutes": property_number(properties, MINUTES, name),
            "distance": line_length(paths) if length is None else length}


def line_routes(collection: dict, columns: dict, center: list[float]) -> list[dict]:
    found = [line_route(feature, index, columns, center) for index, feature in enumerate(features_of(collection))]
    names = [route["name"] for route in found]
    twice = next((name for name in names if names.count(name) > 1), None)
    if twice is not None:
        raise ValueError(f"hairline: map: the route '{twice}' is given more than once; give one line per "
                         "place")
    return found


def reach_text(route: dict, speed: float | None, digits: int) -> str:
    """'82 km', with the line's own travel time '82 km · 55 min'; a great circle takes its time from the speed."""
    if route["paths"] is None:
        return distance_text(route["distance"], speed, digits)
    if route["minutes"] is None:
        return distance_text(route["distance"], None, digits)
    return word("distance_time", None, distance=format_number(route["distance"], digits),
                minutes=format_number(route["minutes"], 0))


def route_parts(routes: object, columns: dict, center: list[float] | None, speed: float | None,
                center_name: str | None, quiet: str) -> tuple[list[dict], dict | None]:
    """The routes with their labels ('Fulda' over '82 km', in the colour `quiet`), and the GeoJSON of supplied lines."""
    if routes is None:
        return [], None
    if center is None:
        raise ValueError("hairline: map: routes start at the base; give center=(longitude, latitude)")
    collection = supplied_lines(routes)
    found = table_routes(routes, columns, center) if collection is None else line_routes(collection, columns, center)
    digits = auto_digits([route["distance"] for route in found], coarse=True)
    ink = current_settings().neutral["ink"]
    for route in found:
        reach, name = reach_text(route, speed, digits), route["name"]
        full = f"{center_name} \u2013 {name}" if center_name else name
        route |= {"reach": reach, "tip": f"{full}: {reach}", "lines": [{"text": name, "color": ink},
                                                                       {"text": reach, "color": quiet}]}
    return found, collection


def share_labels(marks: Sequence[dict], routes: Sequence[dict], shows_distances: bool) -> None:
    """One label for a place that has both a chart and a route: the chart's, the distance in its tooltip and, when
    `shows_distances`, below its name."""
    charted = {mark["name"]: mark for mark in marks}
    for route in routes:
        distance = route["lines"][-1:] if shows_distances else []
        mark = charted.get(route["name"])
        if mark is None:
            route["lines"] = route["lines"][:1] + distance
        else:
            mark["lines"] += distance
            mark["tip"] += (": " if mark["tip"] == mark["name"] else " \u00b7 ") + route["reach"]
            route["lines"] = []
