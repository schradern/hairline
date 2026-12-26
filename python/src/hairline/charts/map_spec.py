"""The parts of a map's spec, in longitude and latitude: charts on locations (one row per location, or per location
and group), reach rings and flight routes from a base with their distances and times, and driving-time areas.
Texts and colours are settled here, so the geometry only places them. Mirrored in R's map_spec.R."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from hairline import entities
from hairline.charts.common import (
    check_columns,
    check_labels,
    check_numeric,
    check_present,
    missing_cells,
    missing_notes,
)
from hairline.charts.map_projection import distance_km
from hairline.charts.map_shapes import read_collection, regions_from
from hairline.marks import lone_color
from hairline.numbers import auto_digits, format_number, format_percent, given_places, word
from hairline.palettes import ramp
from hairline.settings import current_settings
from hairline.tokens import load_tokens

KINDS = ("circle", "bars", "donut")


def distance_text(distance: float, speed: float | None, digits: int) -> str:
    """'50 km', or with a speed in km/h '50 km · 17 min' (straight-line flight time, whole minutes)."""
    shown = format_number(distance, digits)
    if speed is None:
        return word("distance_km", None, distance=shown)
    return word("distance_time", None, distance=shown, minutes=format_number(distance / speed * 60, 0))


def change_text(value: float, previous: float | None) -> str | None:
    """'+12 %' (whole percent, a true minus when lower); None without a previous value or from zero."""
    if previous is None or pd.isna(previous) or previous == 0:
        return None
    change = value / previous - 1
    return ("+" if round(change * 100) > 0 else "") + format_percent(change, 0)


def ring_parts(rings: Sequence[float] | None, speed: float | None) -> list[dict]:
    radii = sorted(float(radius) for radius in rings or ())
    if any(radius <= 0 for radius in radii):
        raise ValueError(f"hairline: map: ring radii must be above 0 km; got {radii}")
    texts = [distance_text(radius, speed, given_places(radius)) for radius in radii]
    return [{"radius": radius, "text": text, "tip": text} for radius, text in zip(radii, texts, strict=True)]


def place_point(row: Mapping, columns: dict, name: str) -> list[float]:
    """The row's [longitude, latitude]; a place without them, or beyond the globe, cannot be drawn."""
    for key in ("lon", "lat"):
        if pd.isna(row[columns[key]]):
            raise ValueError(f"hairline: map: '{name}' has no '{columns[key]}'; give its coordinates or leave the "
                             "row out")
    longitude, latitude = float(row[columns["lon"]]), float(row[columns["lat"]])
    if not (abs(longitude) <= 180 and abs(latitude) <= 90):
        raise ValueError(f"hairline: map: '{name}' lies at longitude {longitude:g}, latitude {latitude:g}, which is "
                         f"not on the globe; '{columns['lon']}' runs from -180 to 180 and '{columns['lat']}' from -90 "
                         "to 90")
    return [longitude, latitude]


def route_parts(routes: pd.DataFrame | None, columns: dict, center: list[float] | None, speed: float | None,
                center_name: str | None) -> list[dict]:
    """A great-circle route from the base to each row's location, labelled with its distance (and time)."""
    if routes is None:
        return []
    if center is None:
        raise ValueError("hairline: map: routes start at the base; give center=(longitude, latitude)")
    check_columns(routes, [columns["lon"], columns["lat"], columns["name"]])
    points = [place_point(row, columns, str(row[columns["name"]])) for _, row in routes.iterrows()]
    distances = [distance_km(center, point) for point in points]
    digits, neutral, found = auto_digits(distances, coarse=True), current_settings().neutral, []
    for name, point, distance in zip(routes[columns["name"]].astype(str), points, distances, strict=True):
        reach = distance_text(distance, speed, digits)
        route = f"{center_name} \u2013 {name}" if center_name else name
        found.append({"name": name, "point": point, "distance": distance, "tip": f"{route}: {reach}",
                      "lines": [{"text": name, "color": neutral["ink"]}, {"text": reach, "color": neutral["muted"]}]})
    return found


def located_rows(points: pd.DataFrame, columns: dict) -> list[dict]:
    """One entry per location (by name, in order of first appearance) with its rows. Rows of one name at two places
    are refused: their values would be added up and drawn at the first."""
    check_columns(points, [columns[key] for key in ("lon", "lat", "name", "value", "previous", "group")])
    check_labels(points, [columns["name"], columns["group"]], "map")
    nearby = load_tokens()["map"]["same_place_degrees"]
    found: dict[str, dict] = {}
    for _, row in points.iterrows():
        name = str(row[columns["name"]])
        point = place_point(row, columns, name)
        entry = found.setdefault(name, {"name": name, "point": point, "rows": []})
        if any(abs(here - there) > nearby for here, there in zip(point, entry["point"], strict=True)):
            raise ValueError(f"hairline: map: '{name}' has two places ({entry['point'][0]:g}, {entry['point'][1]:g} "
                             f"and {point[0]:g}, {point[1]:g}); give each place its own name")
        entry["rows"].append(row)
    return list(found.values())


def summed(rows: list, column: str | None) -> float | None:
    """The sum of the values there are; None without any, which is not zero."""
    values = [] if column is None else [float(row[column]) for row in rows if not pd.isna(row[column])]
    return sum(values) if values else None


def change_there(entry: dict, columns: dict) -> str | None:
    """The change on the period before, unless a value of either is missing: the sums would not compare."""
    if columns["previous"] is None:
        return None
    if any(pd.isna(row[columns[key]]) for row in entry["rows"] for key in ("value", "previous")):
        return None
    return change_text(summed(entry["rows"], columns["value"]), summed(entry["rows"], columns["previous"]))


def places_missing(points: pd.DataFrame | None, columns: dict) -> str | None:
    """The caption note naming places without a value, and those that add up only some of their rows."""
    if points is None or columns["value"] is None:
        return None
    return missing_notes(missing_cells(points[columns["value"]], [points[columns["name"]]]))


def mark_parts(points: pd.DataFrame | None, columns: dict, kind: str, period: str | None,
               colors: Mapping[str, str] | None) -> tuple[str, list[dict], dict[str, str]]:
    """The marks' kind ('dot' without values), the marks largest first, and the group colours."""
    if points is None:
        return kind, [], {}
    if kind not in KINDS:
        raise ValueError(f"hairline: map: kind must be one of {', '.join(KINDS)}; got {kind!r}")
    if kind != "circle" and (columns["group"] is None or columns["value"] is None):
        raise ValueError(f"hairline: map: kind='{kind}' needs value= and group= (one row per location and group)")
    if columns["group"] is not None and columns["value"] is None:
        raise ValueError("hairline: map: group= splits a value into parts; give value= too")
    located = located_rows(points, columns)
    if columns["value"] is not None:
        check_present(points, columns["value"], "map")
        check_numeric(points, [column for column in (columns["value"], columns["previous"]) if column], "map")
        located = [entry for entry in located if summed(entry["rows"], columns["value"]) is not None]
    groups = list(dict.fromkeys(str(row[columns["group"]]) for entry in located for row in entry["rows"])) \
        if columns["group"] else []
    palette = entities.colors_for(groups, colors) if groups else {}
    values = [summed(entry["rows"], columns["value"]) or 0.0 for entry in located]
    digits = auto_digits([row[columns["value"]] for entry in located for row in entry["rows"]]) \
        if columns["value"] else 0
    marks = [location_mark(entry, value, columns, digits, period, palette)
             for entry, value in zip(located, values, strict=True)]
    marks.sort(key=lambda mark: -mark["value"])
    return (kind if columns["value"] else "dot"), marks, palette


def location_mark(entry: dict, value: float, columns: dict, digits: int, period: str | None,
                  palette: dict[str, str]) -> dict:
    neutral, name = current_settings().neutral, entry["name"]
    lines = [{"text": name, "color": neutral["ink"]}]
    tip = name
    if columns["value"]:
        change = change_there(entry, columns)
        value_text = format_number(value, digits)
        lines.append({"text": " \u00b7 ".join(filter(None, [value_text, change])), "color": neutral["muted"]})
        since = word("map_change", None, change=change, period=period) if change and period else change
        tip = f"{name}: {value_text}" + (f" ({since})" if since else "")
    parts = [{"name": str(row[columns["group"]]), "value": float(row[columns["value"]]),
              "color": palette[str(row[columns["group"]])],
              "tip": f"{name}, {row[columns['group']]}: {format_number(float(row[columns['value']]), digits)}"}
             for row in entry["rows"] if not pd.isna(row[columns["value"]])] if columns["group"] else []
    return {"name": name, "point": entry["point"], "value": value, "color": lone_color(), "tip": tip,
            "lines": lines, "parts": parts, "digits": digits}


def isochrone_parts(isochrones: object, minutes_property: str, ramp_name: str | None) -> list[dict]:
    """Driving-time areas, the longest first (drawn below), shorter times darker."""
    if isochrones is None:
        return []
    collection, _ = read_collection(isochrones)
    areas = regions_from(collection, minutes_property, "isochrone")
    for area in areas:
        minutes = area["properties"].get(minutes_property)
        if minutes is None or pd.isna(minutes):
            raise ValueError(f"hairline: map: every isochrone needs the property '{minutes_property}' (minutes); "
                             f"found properties {sorted(area['properties'])}")
        area["minutes"] = float(minutes)
    areas.sort(key=lambda area: -area["minutes"])
    colors = ramp(ramp_name, len(areas) + 1)[1:]
    return [{"name": word("drive_time", None, minutes=format_number(area["minutes"], 0)), "minutes": area["minutes"],
             "rings": area["rings"], "color": color, "tip": word("drive_time", None,
                                                                 minutes=format_number(area["minutes"], 0))}
            for area, color in zip(areas, colors, strict=True)]


def area_tint(color: str) -> str:
    """The colour laid over the land at `map.area_share`, as one opaque colour: the area and its legend square
    match, and neighbouring areas never mix."""
    share, land = load_tokens()["map"]["area_share"], current_settings().neutral["band"]
    channels = [round(int(color[index:index + 2], 16) * share + int(land[index:index + 2], 16) * (1 - share))
                for index in (1, 3, 5)]
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def base_parts(bases: pd.DataFrame | None, columns: dict, by: str | None, reach: float | None,
               speed: float | None, colors: Mapping[str, str] | None) -> tuple[list[dict], dict[str, str]]:
    """Several bases with the colour of their area and the legend: without `by` and with a reach, one colour for
    where any base reaches (coverage); otherwise a colour per `by` group, or per base (catchment areas)."""
    if bases is None:
        return [], {}
    if reach is not None and reach <= 0:
        raise ValueError(f"hairline: map: reach must be above 0 km; got {reach}")
    check_columns(bases, [columns["lon"], columns["lat"], columns["name"], by])
    check_labels(bases, [columns["name"], by], "map")
    names = bases[columns["name"]].astype(str).tolist()
    covering = by is None and reach is not None
    groups = names if by is None else bases[by].astype(str).tolist()
    reach_text = distance_text(reach, speed, given_places(reach)) if reach is not None else None
    label = word("map_within", None, reach=reach_text) if covering else None
    chosen = {label: lone_color()} if covering else entities.colors_for(list(dict.fromkeys(groups)), colors)
    palette = {series: area_tint(color) for series, color in chosen.items()}
    points = [place_point(row, columns, name) for name, (_, row) in zip(names, bases.iterrows(), strict=True)]
    found = []
    for name, group, point in zip(names, groups, points, strict=True):
        series = label if covering else group
        tip = name if group == name else f"{name} ({group})"
        found.append({"name": name, "point": point, "series": series, "color": palette[series],
                      "tip": f"{tip}: {reach_text}" if reach_text else tip})
    return found, palette


def region_groups(regions: list[dict], group_property: str | None,
                  colors: Mapping[str, str] | None) -> dict[str, str]:
    """Regions coloured by the group a property names (each district's hospital from a routing analysis), as
    opaque tints; the legend's colours. Regions without the property stay land."""
    if group_property is None:
        return {}
    groups = [region["properties"].get(group_property) for region in regions]
    named = [str(group) for group in groups if group is not None and not pd.isna(group)]
    if not named:
        raise ValueError(f"hairline: map: no boundary feature has the property '{group_property}'; found "
                         f"{sorted({key for region in regions for key in region['properties']})}")
    palette = {group: area_tint(color)
               for group, color in entities.colors_for(list(dict.fromkeys(named)), colors).items()}
    for region, group in zip(regions, groups, strict=True):
        if group is not None and not pd.isna(group):
            region["group"], region["fill"] = str(group), palette[str(group)]
    return palette
