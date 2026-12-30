"""The parts of a map's spec, in longitude and latitude: charts on locations (one row per location, or per location
and group), reach rings around a base with their distances and times, and driving-time areas (routes: map_routes.py).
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
    group_names,
    missing_cells,
    missing_notes,
)
from hairline.charts.map_colors import area_tint, distance_shades
from hairline.charts.map_shapes import read_collection, regions_from
from hairline.numbers import auto_digits, format_number, format_percent, given_places, word
from hairline.settings import current_settings
from hairline.tokens import load_tokens

KINDS = ("circle", "bars", "stacked", "donut")
WHOLES = ("stacked", "donut")  # parts of a total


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
    """Reach rings, the nearest first, with their distance (and flight time)."""
    radii = sorted(float(radius) for radius in rings or ())
    if any(radius <= 0 for radius in radii):
        raise ValueError(f"hairline: map: ring radii must be above 0 km; got {radii}")
    texts = [distance_text(radius, speed, given_places(radius)) for radius in radii]
    return [{"radius": radius, "text": text, "tip": text} for radius, text in zip(radii, texts, strict=True)]


def band_parts(rings: list[dict], ramp_name: str) -> list[dict]:
    """The rings as coloured areas, the farthest first (drawn below), shorter distances darker."""
    return [{**ring, "color": color}
            for ring, color in zip(rings[::-1], distance_shades(ramp_name, len(rings)), strict=True)]


def city_parts(cities: pd.DataFrame | None, columns: dict, shown: set[str]) -> list[dict]:
    """Towns for orientation, without those the map already names."""
    if cities is None:
        return []
    check_columns(cities, [columns["lon"], columns["lat"], columns["name"]])
    check_labels(cities, [columns["name"]], "map")
    rows = [(str(row[columns["name"]]), row) for _, row in cities.iterrows()]
    return [{"name": name, "point": place_point(row, columns, name)} for name, row in rows if name not in shown]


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


def check_kind(columns: dict, kind: str) -> None:
    if kind not in KINDS:
        raise ValueError(f"hairline: map: kind must be one of {', '.join(KINDS)}; got {kind!r}")
    if kind != "circle" and (columns["group"] is None or columns["value"] is None):
        raise ValueError(f"hairline: map: kind='{kind}' needs value= and group= (one row per location and group)")
    if columns["group"] is not None and columns["value"] is None:
        raise ValueError("hairline: map: group= splits a value into parts; give value= too")


def check_parts(points: pd.DataFrame, columns: dict, kind: str) -> None:
    """Parts of a total are 0 or more; a negative one has no height in a column and no angle in a donut."""
    below = points[points[columns["value"]] < 0] if kind in WHOLES else points.iloc[:0]
    if len(below):
        raise ValueError(f"hairline: map: kind='{kind}' shows parts of a total, so '{columns['value']}' must be 0 or "
                         f"more; '{below[columns['name']].iloc[0]}' has {below[columns['value']].iloc[0]:g}")


def shown_groups(points: pd.DataFrame, columns: dict, located: list[dict]) -> list[str]:
    """The groups of the places drawn: a categorical's order, otherwise that of first appearance."""
    drawn = {str(row[columns["group"]]) for entry in located for row in entry["rows"]}
    return [group for group in group_names(points[columns["group"]]) if group in drawn]


def mark_parts(points: pd.DataFrame | None, columns: dict, kind: str,
               colors: Mapping[str, str] | None, look: dict) -> tuple[str, list[dict], dict[str, str]]:
    """The marks' kind ('dot' without values), the marks largest first, and the group colours. `look` holds what all
    marks share: lone (colour), quiet (text colour), period, shows_zero."""
    if points is None:
        if columns["value"] is not None:
            raise ValueError("hairline: map: value= sizes the circles of points=; give the places as points= (routes= "
                             "draws lines and distances only)")
        return kind, [], {}
    check_kind(columns, kind)
    located = located_rows(points, columns)
    if columns["value"] is not None:
        check_present(points, columns["value"], "map")
        check_numeric(points, [column for column in (columns["value"], columns["previous"]) if column], "map")
        check_parts(points, columns, kind)
        located = [entry for entry in located if summed(entry["rows"], columns["value"]) is not None]
    groups = shown_groups(points, columns, located) if columns["group"] else []
    palette = entities.colors_for(groups, colors) if groups else {}
    digits = auto_digits([row[columns["value"]] for entry in located for row in entry["rows"]]) \
        if columns["value"] else 0
    drawn_kind = kind if columns["value"] else "dot"
    look = {**look, "kind": drawn_kind, "digits": digits, "palette": palette}
    marks = [location_mark(entry, columns, look) for entry in located]
    marks.sort(key=lambda mark: -mark["value"])
    return drawn_kind, marks, palette


def mark_lines(name: str, shown: str | None, change: str | None, is_none: bool, look: dict) -> list[dict]:
    """'Fulda  61' on one line, a change below it; a place with 0 has its name in grey, like its dot."""
    neutral = current_settings().neutral
    if shown is None:
        return [{"text": name, "color": neutral["ink"]}]
    if is_none and not look["shows_zero"]:
        return [{"text": name, "color": look["quiet"]}]
    # No-break spaces, which SVG keeps apart.
    lines = [{"text": f"{name}\u00a0\u00a0{shown}", "color": look["quiet"] if is_none else neutral["ink"]}]
    return lines + ([{"text": change, "color": look["quiet"]}] if change else [])


def group_parts(entry: dict, columns: dict, look: dict) -> list[dict]:
    """The place's value per group, in the order of the legend at every place; rows of one group add up."""
    found = []
    for group, color in look["palette"].items():
        rows = [row for row in entry["rows"] if str(row[columns["group"]]) == group]
        value = summed(rows, columns["value"])
        if value is not None:
            found.append({"name": group, "value": value, "color": color,
                          "tip": f"{entry['name']}, {group}: {format_number(value, look['digits'])}"})
    return found


def location_mark(entry: dict, columns: dict, look: dict) -> dict:
    name, digits = entry["name"], look["digits"]
    value, shown, change, tip = summed(entry["rows"], columns["value"]) or 0.0, None, None, name
    if columns["value"]:
        change, shown = change_there(entry, columns), format_number(value, digits)
        since = word("map_change", None, change=change, period=look["period"]) if change and look["period"] else change
        tip = f"{name}: {shown}" + (f" ({since})" if since else "")
    is_none = look["kind"] == "circle" and value == 0
    parts = group_parts(entry, columns, look) if columns["group"] else []
    return {"name": name, "point": entry["point"], "value": value, "color": look["lone"], "tip": tip,
            "lines": mark_lines(name, shown, change, is_none, look), "parts": parts, "digits": digits,
            "is_none": is_none}


def zero_note(marks: list[dict], look: dict) -> str | None:
    """What the caption says about grey dots without a number."""
    has_none = any(mark["is_none"] for mark in marks)
    return word("map_zero") if has_none and not look["shows_zero"] else None


def isochrone_parts(isochrones: object, minutes_property: str, ramp_name: str) -> tuple[list[dict], dict | None]:
    """Driving-time areas, the longest first (drawn below), shorter times darker, and their GeoJSON."""
    if isochrones is None:
        return [], None
    collection, _ = read_collection(isochrones)
    areas = regions_from(collection, minutes_property, "isochrone")
    for area in areas:
        minutes = area["properties"].get(minutes_property)
        if minutes is None or pd.isna(minutes):
            raise ValueError(f"hairline: map: every isochrone needs the property '{minutes_property}' (minutes); "
                             f"found properties {sorted(area['properties'])}")
        area["minutes"] = float(minutes)
    areas.sort(key=lambda area: -area["minutes"])
    colors = distance_shades(ramp_name, len(areas))
    found = [{"name": word("drive_time", None, minutes=format_number(area["minutes"], 0)), "minutes": area["minutes"],
             "rings": area["rings"], "color": color, "tip": word("drive_time", None,
                                                                 minutes=format_number(area["minutes"], 0))}
            for area, color in zip(areas, colors, strict=True)]
    return found, collection


def base_parts(bases: pd.DataFrame | None, columns: dict, by: str | None, reach: float | None,
               speed: float | None, colors: Mapping[str, str] | None,
               lone: str) -> tuple[list[dict], dict[str, str]]:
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
    chosen = {label: lone} if covering else entities.colors_for(list(dict.fromkeys(groups)), colors)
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
