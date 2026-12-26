"""Maps for regional medical questions: boundaries (bundled Natural Earth German states, or the user's GeoJSON or
GeoDataFrame), reach rings and great-circle flight routes around a base, driving-time areas the user supplies, and
charts on locations (proportional circles, small bars or small donuts) with their counts and changes, labelled
without collisions. Drawing never needs the network."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from hairline.alt_text import described, named
from hairline.charts.common import with_caption
from hairline.charts.diagrams_alt import largest
from hairline.charts.map_geometry import map_drawing
from hairline.charts.map_projection import circle
from hairline.charts.map_shapes import contains, read_collection, regions_from
from hairline.charts.map_spec import (
    base_parts,
    isochrone_parts,
    mark_parts,
    places_missing,
    region_groups,
    ring_parts,
    route_parts,
)
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.marks import lone_color
from hairline.numbers import format_number, given_places, word
from hairline.settings import current_settings
from hairline.tokens import load_tokens

# Points of a ring that frame the map: enough that the ring's widest reach lies inside.
FRAME_STEPS = 72


def frame_points(spec: dict) -> list[list[float]]:
    """The points the map frames: everything drawn on it, or the boundaries alone."""
    points = [mark["point"] for mark in spec["marks"]] + [route["point"] for route in spec["routes"]]
    points += [point for area in spec["isochrones"] for ring in area["rings"] for point in ring]
    points += [point for base in spec["bases"] for point in
               (circle(base["point"], spec["reach"], FRAME_STEPS) if spec["reach"] else [base["point"]])]
    if spec["center"] is not None:
        widest = max((ring["radius"] for ring in spec["rings"]), default=0.0)
        points += circle(spec["center"], widest, FRAME_STEPS) if widest else [spec["center"]]
    if spec["center"] is None:
        # Without a base the map shows whole regions: those holding a location, or all of them.
        holding = [region for region in spec["regions"]
                   if any(contains(ring, point) for ring in region["rings"] for point in points)]
        points += [point for region in holding or spec["regions"] for ring in region["rings"] for point in ring]
    if not points:
        raise ValueError("hairline: map: nothing to draw; give boundaries, points, rings, routes or isochrones")
    return points


def origin_of(spec: dict) -> list[float]:
    """The projection's centre: the base, else the middle of what the map frames."""
    if spec["center"] is not None:
        return list(spec["center"])
    xs, ys = [point[0] for point in spec["frame_points"]], [point[1] for point in spec["frame_points"]]
    return [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]


def map_spec(regions: object = "germany_states", *, points: pd.DataFrame | None = None, columns: dict,
             kind: str = "circle", period: str | None = None, center: Sequence[float] | None = None,
             center_name: str | None = None, rings: Sequence[float] | None = None, speed: float | None = None,
             routes: pd.DataFrame | None = None, isochrones: object = None, isochrone_minutes: str = "minutes",
             region_name: str = "name", colors: Mapping[str, str] | None = None, bases: pd.DataFrame | None = None,
             by: str | None = None, reach: float | None = None, region_group: str | None = None) -> dict:
    """Everything the map draws, in longitude and latitude, with its texts and colours."""
    collection, attribution = read_collection(regions) if regions is not None else ({}, None)
    center = [float(center[0]), float(center[1])] if center is not None else None
    if rings and center is None:
        raise ValueError("hairline: map: rings are drawn around the base; give center=(longitude, latitude)")
    if speed is not None and speed <= 0:
        raise ValueError(f"hairline: map: speed is in km/h and must be above 0; got {speed}")
    kind, marks, groups = mark_parts(points, columns, kind, period, colors)
    served, areas = base_parts(bases, columns, by, reach, speed, colors)
    shapes = regions_from(collection, region_name, "region") if regions is not None else []
    region_colors = region_groups(shapes, region_group, colors)
    spec = {"regions": shapes, "region_colors": region_colors,
            "attribution": attribution, "center": center, "center_name": center_name, "kind": kind,
            "marks": marks, "missing": places_missing(points, columns), "groups": groups,
            "rings": ring_parts(rings, speed), "route_color": lone_color(),
            "routes": route_parts(routes, columns, center, speed, center_name),
            "isochrones": isochrone_parts(isochrones, isochrone_minutes, load_tokens()["map"]["isochrone_ramp"]),
            "bases": served, "reach": float(reach) if reach is not None and served else None, "areas": areas}
    spec["frame_points"] = frame_points(spec)
    spec["origin"] = origin_of(spec)
    return spec


def map_description(spec: dict, locale: str) -> str:
    """'Map. Largest: Kassel (1,234). Rings at 25, 50 and 100 km around Christoph 7.'"""
    findings = []
    if spec["marks"] and spec["kind"] != "dot":
        digits = spec["marks"][0]["digits"]
        findings.append(word("map_largest", locale, items=largest([(mark["name"], mark["value"])
                                                                   for mark in spec["marks"]], digits, locale)))
    if spec["rings"]:
        radii = [ring["radius"] for ring in spec["rings"]]
        distances = named([format_number(radius, given_places(radius), locale) for radius in radii], locale)
        findings.append(word("map_rings", locale, distances=distances,
                             center=spec["center_name"] or word("map_base", locale)))
    return described("kind_map", " ".join(findings), locale)


def attributed(caption: str | None, spec: dict) -> str | None:
    """The caption, the places without a value, and the bundled boundaries' source."""
    source = spec["attribution"]
    return with_caption(caption, spec["missing"], word("map_attribution", None, source=source) if source else None)


def map_legend(spec: dict) -> list[tuple[str, str, str]]:
    """Areas of the bases, groups of the small charts, then driving times from the shortest."""
    keyed = {**spec["region_colors"], **spec["areas"], **spec["groups"]}
    items = [("square", color, name) for name, color in keyed.items()]
    return items + [("square", area["color"], area["name"]) for area in reversed(spec["isochrones"])]


def map(regions: object = "germany_states", *, points: pd.DataFrame | None = None, lon: str = "lon",  # noqa: A001
        lat: str = "lat", name: str = "name", value: str | None = None, previous: str | None = None,
        group: str | None = None, kind: str = "circle", period: str | None = None,
        center: Sequence[float] | None = None, center_name: str | None = None, rings: Sequence[float] | None = None,
        speed: float | None = None, routes: pd.DataFrame | None = None, isochrones: object = None,
        isochrone_minutes: str = "minutes", region_name: str = "name", colors: Mapping[str, str] | None = None,
        bases: pd.DataFrame | None = None, by: str | None = None, reach: float | None = None,
        region_group: str | None = None, title: str | None = None, subtitle: str | None = None,
        caption: str | None = None, size: str = "onehalf") -> HairlineFigure:
    """A map: boundaries, reach rings (km) and flight routes from a base at `center`, the areas several `bases`
    serve (within `reach` km in one colour, or by nearest base in a colour per `by` group), driving-time areas, and
    circles, bars or donuts on `points`; `region_group` colours boundaries by a property (a district's hospital).
    See the guide (docs/guide/map.md) for every option.

    Example::

        hospitals = pd.DataFrame({"name": ["Göttingen", "Fulda"], "lon": [9.92, 9.68], "lat": [51.54, 50.56]})
        hl.map(routes=hospitals, center=(9.48, 51.31), center_name="Base", rings=[25, 50, 100])
    """
    columns = {"lon": lon, "lat": lat, "name": name, "value": value, "previous": previous, "group": group}
    spec = map_spec(regions, points=points, columns=columns, kind=kind, period=period, center=center,
                    center_name=center_name, rings=rings, speed=speed, routes=routes, isochrones=isochrones,
                    isochrone_minutes=isochrone_minutes, region_name=region_name, colors=colors, bases=bases, by=by,
                    reach=reach, region_group=region_group)
    result = figure(title or word("kind_map"), subtitle=subtitle, caption=attributed(caption, spec),
                    size=size)
    items = map_legend(spec)
    if items:
        result.legend(items)
    result.description = map_description(spec, current_settings().locale)
    result.keeps_layout = True
    result.draw(0, lambda box, measure, style: map_drawing(spec, box, measure, style))
    # A second pass: the first resize can move the frame's own rows by a pixel, which a map as tall as it is wide
    # (no slack in the panel) shows; R's fit plans the final size directly.
    return fit_height(fit_height(result))

