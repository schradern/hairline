"""Maps for regional medical questions: numbers per place (circles, small bars, stacked columns or donuts), distances
from a base (straight lines or supplied roads, reach rings, distances or driving times as coloured areas), and the
areas several bases serve, on bundled German states or the user's own boundaries, with labels clear of each other and
the sources' credits in the caption. Drawing never needs the network."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from hairline.alt_text import described, named
from hairline.charts.diagrams_alt import largest
from hairline.charts.map_colors import laid_over, land_color, map_colors, quiet_color
from hairline.charts.map_credits import attributed, credit_parts
from hairline.charts.map_geometry import map_drawing
from hairline.charts.map_projection import circle
from hairline.charts.map_routes import route_parts, share_labels
from hairline.charts.map_shapes import contains, read_collection, regions_from
from hairline.charts.map_spec import (
    band_parts,
    base_parts,
    city_parts,
    isochrone_parts,
    mark_parts,
    places_missing,
    region_groups,
    ring_parts,
    zero_note,
)
from hairline.drawing import fit_height
from hairline.figure import HairlineFigure, figure
from hairline.numbers import format_number, given_places, word
from hairline.settings import current_settings
from hairline.tokens import load_tokens

# Points of a ring that frame the map: enough that the ring's widest reach lies inside.
FRAME_STEPS = 72


def frame_points(spec: dict) -> list[list[float]]:
    """The points the map frames: everything drawn on it, or the boundaries alone."""
    points = [mark["point"] for mark in spec["marks"]] + [route["point"] for route in spec["routes"]]
    points += [point for route in spec["routes"] for path in route["paths"] or [] for point in path]
    points += [point for area in spec["isochrones"] for ring in area["rings"] for point in ring]
    points += [point for base in spec["bases"] for point in
               (circle(base["point"], spec["reach"], FRAME_STEPS) if spec["reach"] else [base["point"]])]
    if spec["center"] is not None:
        widest = max((ring["radius"] for ring in [*spec["rings"], *spec["bands"]]), default=0.0)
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


def check_layers(center: Sequence[float] | None, rings: Sequence[float] | None, speed: float | None, *,
                 fill_rings: bool, has_times: bool, has_bases: bool) -> None:
    if rings and center is None:
        raise ValueError("hairline: map: rings are drawn around the base; give center=(longitude, latitude)")
    if speed is not None and speed <= 0:
        raise ValueError(f"hairline: map: speed is in km/h and must be above 0; got {speed}")
    if fill_rings and not rings:
        raise ValueError("hairline: map: fill_rings colours the areas of rings=; give their distances in km")
    if fill_rings and (has_times or has_bases):
        raise ValueError("hairline: map: fill_rings, isochrones= and bases= each colour the land; choose one (rings= "
                         "without fill_rings draws outlines over the others)")


def map_spec(regions: object = "germany_states", *, points: pd.DataFrame | None = None, columns: dict,
             kind: str = "circle", period: str | None = None, center: Sequence[float] | None = None,
             center_name: str | None = None, rings: Sequence[float] | None = None, speed: float | None = None,
             routes: object = None, isochrones: object = None, isochrone_minutes: str = "minutes",
             region_name: str = "name", colors: Mapping[str, str] | str | None = None,
             bases: pd.DataFrame | None = None, by: str | None = None, reach: float | None = None,
             region_group: str | None = None, cities: pd.DataFrame | None = None, fill_rings: bool = False,
             show_distances: bool | None = None,
             credit: str | Sequence[str] | bool | None = None) -> dict:
    """Everything the map draws, in longitude and latitude, with its texts and colours."""
    check_layers(center, rings, speed, fill_rings=fill_rings, has_times=isochrones is not None,
                 has_bases=bases is not None)
    collection, attribution = read_collection(regions) if regions is not None else (None, None)
    center = [float(center[0]), float(center[1])] if center is not None else None
    has_groups = (points is not None and columns["group"] is not None) or bases is not None or region_group is not None
    lone, colors, shades = map_colors(colors, has_groups, isochrones is not None or fill_rings)
    quiet = quiet_color(fill_rings or not (isochrones is None and bases is None and region_group is None))
    look = {"lone": lone, "quiet": quiet, "period": period, "shows_zero": cities is not None}
    kind, marks, groups = mark_parts(points, columns, kind, colors, look)
    paths, lines = route_parts(routes, columns, center, speed, center_name, quiet)
    has_numbers = bool(marks) and kind != "dot"
    share_labels(marks, paths, shows_distances=not has_numbers if show_distances is None else show_distances)
    served, areas = base_parts(bases, columns, by, reach, speed, colors, lone)
    shapes = regions_from(collection, region_name, "region") if collection is not None else []
    times, polygons = isochrone_parts(isochrones, isochrone_minutes, shades)
    circles, land = ring_parts(rings, speed), land_color()
    named_places = {place["name"] for place in [*marks, *paths, *served]} | {center_name}
    credits, uncredited = credit_parts({"boundaries": collection if attribution is None else None, "routes": lines,
                                        "isochrones": polygons}, credit)
    spec = {"regions": shapes, "region_colors": region_groups(shapes, region_group, colors), "land": land,
            "attribution": attribution, "credits": credits, "uncredited": uncredited, "center": center,
            "center_name": center_name, "kind": kind, "marks": marks, "groups": groups, "quiet": quiet,
            "notes": [places_missing(points, columns), zero_note(marks, look)],
            "rings": [] if fill_rings else circles, "bands": band_parts(circles, shades) if fill_rings else [],
            # Beside numbers the lines step back.
            "route_color": laid_over(lone, land, load_tokens()["map"]["route_share"]) if has_numbers else lone,
            "place_color": lone, "routes": paths, "isochrones": times,
            "cities": city_parts(cities, columns, named_places), "bases": served,
            "reach": float(reach) if reach is not None and served else None, "areas": areas}
    spec["frame_points"] = frame_points(spec)
    spec["origin"] = origin_of(spec)
    return spec


def map_description(spec: dict, locale: str) -> str:
    """'Map. Largest: Kassel (1,234). Rings at 25, 50 and 100 km around Christoph 7.'"""
    findings = []
    valued = spec["marks"] if spec["kind"] != "dot" else []
    if valued:
        findings.append(word("map_largest", locale, items=largest([(mark["name"], mark["value"]) for mark in valued],
                                                                  valued[0]["digits"], locale)))
    radii = sorted(ring["radius"] for ring in [*spec["rings"], *spec["bands"]])
    if radii:
        distances = named([format_number(radius, given_places(radius), locale) for radius in radii], locale)
        findings.append(word("map_rings", locale, distances=distances,
                             center=spec["center_name"] or word("map_base", locale)))
    return described("kind_map", " ".join(findings), locale)


def map_legend(spec: dict) -> list[tuple[str, str, str]]:
    """Areas of the bases, groups of the small charts, then distances or driving times from the shortest."""
    keyed = {**spec["region_colors"], **spec["areas"], **spec["groups"]}
    items = [("square", color, name) for name, color in keyed.items()]
    items += [("square", band["color"], band["text"]) for band in reversed(spec["bands"])]
    return items + [("square", area["color"], area["name"]) for area in reversed(spec["isochrones"])]


def map(regions: object = "germany_states", *, points: pd.DataFrame | None = None, lon: str = "lon",  # noqa: A001
        lat: str = "lat", name: str = "name", value: str | None = None, previous: str | None = None,
        group: str | None = None, kind: str = "circle", period: str | None = None,
        center: Sequence[float] | None = None, center_name: str | None = None, rings: Sequence[float] | None = None,
        speed: float | None = None, routes: object = None, isochrones: object = None,
        isochrone_minutes: str = "minutes", region_name: str = "name",
        colors: Mapping[str, str] | str | None = None,
        bases: pd.DataFrame | None = None, by: str | None = None, reach: float | None = None,
        region_group: str | None = None, cities: pd.DataFrame | None = None, fill_rings: bool = False,
        show_distances: bool | None = None,
        credit: str | Sequence[str] | bool | None = None, title: str | None = None, subtitle: str | None = None,
        caption: str | None = None, size: str = "onehalf") -> HairlineFigure:
    """A map of numbers per place, of distances, or both; layers combine freely.

    Numbers: `points` with `value` draws circles (`kind` and `group`: 'bars', 'stacked' or 'donut'). Distances from
    `center`: `routes`, a table of places (straight lines) or your own lines such as roads (GeoJSON, GeoDataFrame);
    `rings` in km, as outlines or with `fill_rings` as coloured areas; `isochrones`, driving-time areas you supply.
    With numbers on the map distances move to the tooltips, unless `show_distances`. Areas: `bases` within `reach` km,
    or by nearest base in a colour per `by` group; `region_group` colours boundaries by a property. `cities` adds towns
    for orientation, in grey, where there is room.

    `credit` names the source of supplied boundaries, lines and areas ('osm' for OpenStreetMap, or any text). `colors`
    is one colour, a colour per group, or a ramp's name; without it the map takes the active brand's. See the guide
    (docs/guide/map.md) for every option.

    Example::

        places = pd.DataFrame({"name": ["Göttingen", "Fulda"], "lon": [9.92, 9.68], "lat": [51.54, 50.56],
                               "patients": [46, 61]})
        hl.map(points=places, value="patients", routes=places, center=(9.48, 51.31), center_name="Hospital")
    """
    columns = {"lon": lon, "lat": lat, "name": name, "value": value, "previous": previous, "group": group}
    spec = map_spec(regions, points=points, columns=columns, kind=kind, period=period, center=center,
                    center_name=center_name, rings=rings, speed=speed, routes=routes, isochrones=isochrones,
                    isochrone_minutes=isochrone_minutes, region_name=region_name, colors=colors, bases=bases, by=by,
                    reach=reach, region_group=region_group, cities=cities, fill_rings=fill_rings,
                    show_distances=show_distances, credit=credit)
    result = figure(title or word("kind_map"), subtitle=subtitle, caption=attributed(caption, spec), size=size)
    items = map_legend(spec)
    if items:
        result.legend(items)
    result.description = map_description(spec, current_settings().locale)
    result.keeps_layout = True
    result.draw(0, lambda box, measure, style: map_drawing(spec, box, measure, style))
    # A second pass: the first resize can move the frame's own rows by a pixel, which a map as tall as it is wide
    # (no slack in the panel) shows; R's fit plans the final size directly.
    return fit_height(fit_height(result))

