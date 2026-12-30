"""Map fixtures for tools/build_fixtures.py: sphere maths at known points, and the shapes of maps built from small
synthetic boundaries (two squares), so both packages draw the same projection, rings, routes, marks and labels."""

from __future__ import annotations

import pandas as pd

from hairline.charts.map import map_spec
from hairline.charts.map_geometry import map_drawing
from hairline.charts.map_projection import destination, distance_km, great_circle, project
from hairline.layout.geometry import Box
from hairline.settings import use

BASE = [10.0, 50.0]
PAIRS = [[[10.0, 50.0], [10.0, 51.0]], [[9.48, 51.31], [13.40, 52.52]], [[-0.13, 51.51], [2.35, 48.86]]]


def square(west: float, south: float, size: float) -> list[list[float]]:
    return [[west, south], [west + size, south], [west + size, south + size], [west, south + size], [west, south]]


def regions() -> dict:
    """Two neighbouring squares, the second a MultiPolygon with an island."""
    first = {"type": "Polygon", "coordinates": [square(9.0, 49.5, 1.0)]}
    second = {"type": "MultiPolygon", "coordinates": [[square(10.0, 49.5, 1.0)], [square(11.2, 50.6, 0.2)]]}
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"name": "West", "hospital": "Alpha"}, "geometry": first},
        {"type": "Feature", "properties": {"name": "East"}, "geometry": second}]}


def isochrones() -> dict:
    shapes = [(15, square(9.85, 49.9, 0.3)), (30, square(9.7, 49.8, 0.6))]
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"minutes": minutes}, "geometry": {"type": "Polygon", "coordinates": [ring]}}
        for minutes, ring in shapes]}


def points() -> pd.DataFrame:
    return pd.DataFrame({"name": ["Alpha", "Beta", "Gamma", "Delta"], "lon": [9.3, 10.4, 10.05, 9.95],
                         "lat": [49.8, 50.2, 50.02, 49.98], "cases": [420.0, 180.0, 95.0, 60.0],
                         "previous": [400.0, 200.0, 95.0, 50.0]})


def grouped() -> pd.DataFrame:
    rows = []
    for name, lon, lat, first, second in [("Alpha", 9.3, 49.8, 40, 25), ("Beta", 10.4, 50.2, 12, 30),
                                          ("Gamma", 10.05, 50.02, 8, 5)]:
        rows += [{"name": name, "lon": lon, "lat": lat, "group": "Stroke", "n": first},
                 {"name": name, "lon": lon, "lat": lat, "group": "Infarction", "n": second}]
    return pd.DataFrame(rows)


def bases() -> pd.DataFrame:
    return pd.DataFrame({"name": ["Nord", "Süd", "Ost"], "lon": [9.4, 10.5, 10.2], "lat": [50.0, 49.9, 50.3],
                         "operator": ["First", "Second", "First"]})


def routes() -> pd.DataFrame:
    return pd.DataFrame({"name": ["North", "South-east", "West"], "lon": [10.1, 10.8, 9.2],
                         "lat": [50.6, 49.6, 50.05],
                         "patients": [40.0, 0.0, 12.0]})


def roads() -> dict:
    """Invented roads: one from the base, one towards it in two parts, one without a length."""
    lines = [({"name": "North", "patients": 40, "km": 71, "minutes": 52},
              {"type": "LineString", "coordinates": [BASE, [10.2, 50.2], [10.0, 50.4], [10.1, 50.6]]}),
             ({"name": "Beta", "patients": 90, "km": 40.4},
              {"type": "MultiLineString", "coordinates": [[[10.4, 50.2], [10.3, 50.05]], [[10.3, 50.05], BASE]]}),
             ({"name": "West", "patients": 12},
              {"type": "LineString", "coordinates": [[9.2, 50.05], [9.6, 49.9], [9.6001, 49.9001], BASE]})]
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": properties, "geometry": geometry} for properties, geometry in lines]}


def options() -> list[dict]:
    """Each case's arguments (as both packages take them) apart from the data frames."""
    return [
        {"name": "reach", "routes": "routes", "center": BASE, "center_name": "Base", "rings": [10, 25, 50],
         "speed": 220},
        {"name": "circles", "points": "points", "value": "cases", "previous": "previous", "period": "2024"},
        {"name": "dots", "points": "points"},
        {"name": "bars", "points": "grouped", "value": "n", "group": "group", "kind": "bars"},
        {"name": "donuts", "points": "grouped", "value": "n", "group": "group", "kind": "donut"},
        {"name": "stacked", "points": "grouped", "value": "n", "group": "group", "kind": "stacked"},
        {"name": "stacked_at_the_edge", "points": "grouped", "value": "n", "group": "group", "kind": "stacked",
         "center": BASE},
        {"name": "isochrones", "isochrones": True, "center": BASE, "center_name": "Hospital"},
        {"name": "coverage", "bases": True, "reach": 40, "speed": 220},
        {"name": "operators", "bases": True, "by": "operator"},
        {"name": "nearest", "bases": True, "reach": 60, "by": "name"},
        {"name": "roads", "routes": "roads", "center": BASE, "center_name": "Base"},
        {"name": "numbers_and_roads", "points": "routes", "value": "patients", "routes": "roads", "center": BASE},
        {"name": "distances_shown", "points": "points", "value": "cases", "routes": "points", "center": BASE,
         "show_distances": True},
        {"name": "dots_and_routes", "points": "points", "routes": "points", "center": BASE},
        {"name": "filled_rings", "rings": [10, 25, 50], "fill_rings": True, "center": [10.1, 50.05],
         "center_name": "Base", "cities": "routes"},
        {"name": "cities", "points": "points", "value": "cases", "cities": "bases", "isochrones": True,
         "center": BASE},
        {"name": "region_groups", "region_group": "hospital", "points": "points"},
    ]


def case_spec(option: dict) -> dict:
    frames = {"points": points(), "grouped": grouped(), "routes": routes(), "roads": roads(),
              "bases": bases()}
    data = frames.get(option.get("points"))
    columns = {"lon": "lon", "lat": "lat", "name": "name", "value": option.get("value"),
               "previous": option.get("previous"), "group": option.get("group")}
    return map_spec(regions(), points=data, columns=columns, kind=option.get("kind", "circle"),
                    period=option.get("period"), center=option.get("center"), center_name=option.get("center_name"),
                    rings=option.get("rings"), speed=option.get("speed"),
                    routes=frames.get(option.get("routes")),
                    isochrones=isochrones() if option.get("isochrones") else None,
                    bases=bases() if option.get("bases") else None, by=option.get("by"), reach=option.get("reach"),
                    region_group=option.get("region_group"), cities=frames.get(option.get("cities")),
                    fill_rings=option.get("fill_rings", False),
                    show_distances=option.get("show_distances"))


def map_cases(style: dict, measure) -> dict:
    use(brand=False)
    box = Box(20, 60, 440, 400)
    sphere = [{"start": start, "end": end, "distance": distance_km(start, end), "projected": project(start, end),
               "destination": destination(start, 60.0, 120.0), "great_circle": great_circle(start, end, 8)}
              for start, end in PAIRS]
    cases = []
    for option in options():
        spec = case_spec(option)
        cases.append({"options": option, "frame_points": len(spec["frame_points"]),
                      "shapes": map_drawing(spec, box, measure, style)})
    return {"style": style, "box": [box.x, box.y, box.width, box.height], "regions": regions(),
            "isochrones": isochrones(), "points": points().to_dict(orient="list"),
            "grouped": grouped().to_dict(orient="list"), "routes": routes().to_dict(orient="list"), "roads": roads(),
            "bases": bases().to_dict(orient="list"),
            "sphere": sphere, "cases": cases}
