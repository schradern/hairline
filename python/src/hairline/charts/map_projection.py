"""Sphere maths for maps, in km and degrees (longitude, latitude): great-circle distance, the point at a bearing and
distance, sampled circles and great circles, and the azimuthal equidistant projection. Pure; mirrored in R's
map_projection.R.

The earth is a sphere of the mean radius (tokens map.earth_radius_km). Over a few hundred km this differs from the
WGS84 ellipsoid by under 0.5 %, well inside what a printed map can show. The azimuthal equidistant projection keeps
every distance and bearing from its centre true, so reach rings around a base are exact circles and great-circle
lines from the base are straight."""

from __future__ import annotations

import math

from hairline.tokens import load_tokens

Point = list[float]


def earth_radius() -> float:
    return load_tokens()["map"]["earth_radius_km"]


def central_angle(start: Point, end: Point) -> float:
    """Angle at the earth's centre between two points, in radians (haversine: exact for short distances)."""
    lon1, lat1, lon2, lat2 = (math.radians(value) for value in (*start, *end))
    half = (math.sin((lat2 - lat1) / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * math.asin(min(1.0, math.sqrt(half)))


def distance_km(start: Point, end: Point) -> float:
    return earth_radius() * central_angle(start, end)


def destination(origin: Point, bearing: float, distance: float) -> Point:
    """The point `distance` km from `origin` at `bearing` degrees clockwise from north."""
    lon, lat = math.radians(origin[0]), math.radians(origin[1])
    angle, heading = distance / earth_radius(), math.radians(bearing)
    end_lat = math.asin(math.sin(lat) * math.cos(angle) + math.cos(lat) * math.sin(angle) * math.cos(heading))
    end_lon = lon + math.atan2(math.sin(heading) * math.sin(angle) * math.cos(lat),
                               math.cos(angle) - math.sin(lat) * math.sin(end_lat))
    return [math.degrees(end_lon), math.degrees(end_lat)]


def circle(center: Point, radius: float, steps: int) -> list[Point]:
    """A closed geodesic circle: `steps` points at equal bearings, the first repeated at the end."""
    points = [destination(center, 360 * step / steps, radius) for step in range(steps)]
    return points + [points[0]]


def unit_vector(point: Point) -> tuple[float, float, float]:
    lon, lat = math.radians(point[0]), math.radians(point[1])
    return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)


def great_circle(start: Point, end: Point, steps: int) -> list[Point]:
    """`steps` + 1 points along the shorter great circle from start to end (spherical interpolation)."""
    angle = central_angle(start, end)
    if angle == 0:
        return [list(start), list(end)]
    first, second = unit_vector(start), unit_vector(end)
    points = []
    for step in range(steps + 1):
        share = step / steps
        a, b = math.sin((1 - share) * angle) / math.sin(angle), math.sin(share * angle) / math.sin(angle)
        x, y, z = (a * one + b * two for one, two in zip(first, second, strict=True))
        points.append([math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y)))])
    return points


def project(center: Point, point: Point) -> Point:
    """Azimuthal equidistant position of `point` around `center`, in km east and north of it."""
    angle = central_angle(center, point)
    lon0, lat0 = math.radians(center[0]), math.radians(center[1])
    lon, lat = math.radians(point[0]), math.radians(point[1])
    scale = 1.0 if angle < 1e-12 else angle / math.sin(angle)
    radius = earth_radius()
    east = radius * scale * math.cos(lat) * math.sin(lon - lon0)
    north = radius * scale * (math.cos(lat0) * math.sin(lat) - math.sin(lat0) * math.cos(lat) * math.cos(lon - lon0))
    return [east, north]


def bounds(points: list[Point]) -> list[float]:
    """[west, south, east, north] of km positions."""
    xs, ys = [point[0] for point in points], [point[1] for point in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def padded(extent: list[float], share: float, least: float) -> list[float]:
    """The extent grown by `share` of its larger side on every side, and to at least `least` km across."""
    west, south, east, north = extent
    pad = share * max(east - west, north - south, least)
    middle_x, middle_y = (west + east) / 2, (south + north) / 2
    half_x, half_y = max((east - west) / 2, least / 2) + pad, max((north - south) / 2, least / 2) + pad
    return [middle_x - half_x, middle_y - half_y, middle_x + half_x, middle_y + half_y]


def frame_for(extent: list[float], box, most_tall: float) -> dict:
    """Scale (pt per km) and origin that fit the km extent to the box's width, north up, at the box's top; a tall
    extent is capped at `most_tall` times the box width and centred."""
    west, south, east, north = extent
    across, up = east - west, north - south
    scale = min(box.width / across, most_tall * box.width / up)
    left = box.x + (box.width - across * scale) / 2
    return {"scale": scale, "west": west, "north": north, "left": left, "top": box.y,
            "rect": [left, box.y, left + across * scale, box.y + up * scale]}


def to_page(frame: dict, position: Point) -> Point:
    """A km position as pt from the figure's top-left corner."""
    return [frame["left"] + (position[0] - frame["west"]) * frame["scale"],
            frame["top"] + (frame["north"] - position[1]) * frame["scale"]]
