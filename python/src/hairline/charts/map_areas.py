"""Areas served by several bases, in pt: each base's cell (the part of the map nearer to it than to any other base,
measured on the page), cut to its reach (a geodesic circle) and to the land. One geometry for two readings: in
one colour the cells together show where any base reaches (coverage); in a colour per base or group they show who
serves where (catchment areas). Pure; mirrored in R's map_areas.R.

Distances to decide the nearest base are measured in the projection, which keeps distances from the map's middle
true; on a regional map a border between two cells lies within a few hundred metres of the true one."""

from __future__ import annotations

from hairline.charts.map_projection import circle
from hairline.charts.map_shapes import clip_edge, clipped, contains
from hairline.charts.tips import tagged

Ring = list[list[float]]


def nearer_half(polygon: Ring, own: list[float], other: list[float]) -> Ring:
    """The part of a convex polygon nearer to `own` than to `other` (one half-plane)."""
    middle = [(own[0] + other[0]) / 2, (own[1] + other[1]) / 2]
    normal = [other[0] - own[0], other[1] - own[1]]

    def side(point):
        return (point[0] - middle[0]) * normal[0] + (point[1] - middle[1]) * normal[1]

    def crossing(start, end):
        share = side(start) / (side(start) - side(end))
        return [start[0] + (end[0] - start[0]) * share, start[1] + (end[1] - start[1]) * share]
    return clip_edge(polygon, lambda point: side(point) <= 0, crossing) if polygon else []


def cell(places: list[list[float]], index: int, rect: list[float]) -> Ring:
    """The part of the map rectangle nearer to base `index` than to any other."""
    left, top, right, bottom = rect
    polygon = [[left, top], [right, top], [right, bottom], [left, bottom]]
    for other, place in enumerate(places):
        if other != index and place != places[index]:
            polygon = nearer_half(polygon, places[index], place)
    return polygon


def orientation(polygon: Ring) -> float:
    """Twice the signed area: its sign tells which side of each edge is inside."""
    return sum(polygon[index - 1][0] * point[1] - point[0] * polygon[index - 1][1]
               for index, point in enumerate(polygon))


def convex_clipped(subject: Ring, window: Ring) -> Ring:
    """The subject polygon (any shape) cut to a convex window (Sutherland-Hodgman)."""
    turn = 1.0 if orientation(window) >= 0 else -1.0
    for index, end in enumerate(window):
        start = window[index - 1]
        edge = [end[0] - start[0], end[1] - start[1]]

        def side(point, start=start, edge=edge):
            return turn * (edge[0] * (point[1] - start[1]) - edge[1] * (point[0] - start[0]))

        def crossing(first, second, side=side):
            share = side(first) / (side(first) - side(second))
            return [first[0] + (second[0] - first[0]) * share, first[1] + (second[1] - first[1]) * share]
        if not subject:
            return []
        subject = clip_edge(subject, lambda point, side=side: side(point) >= 0, crossing)
    return subject if len(subject) >= 3 else []


def zone(spec: dict, page, places: list[list[float]], index: int, rect: list[float], steps: int) -> Ring:
    """Base `index`'s cell, cut to its reach when there is one."""
    found = cell(places, index, rect)
    if spec["reach"] is None or not found:
        return found
    reach = [page(point) for point in circle(spec["bases"][index]["point"], spec["reach"], steps)][:-1]
    return convex_clipped(found, reach)


def served_regions(spec: dict) -> list[dict]:
    """The land areas may cover: every region within a reach; without one (nearest base everywhere) only the regions
    that hold a base, so catchment areas end at the border of the area studied."""
    if spec["reach"] is not None:
        return spec["regions"]
    holding = [region for region in spec["regions"]
               if any(contains(ring, base["point"]) for ring in region["rings"] for base in spec["bases"])]
    return holding or spec["regions"]


def border_lines(spec: dict, page, rect: list[float], rules: dict, style: dict) -> list[dict]:
    """The boundaries again over coloured areas, as the white hairlines they are on the bare land."""
    if not (spec["bases"] or spec["isochrones"] or spec["bands"]):
        return []
    lines = []
    for region in spec["regions"]:
        for ring in region["rings"]:
            points = clipped([page(point) for point in ring], rect)
            if points:
                lines.append({"kind": "line", "role": "border", "points": points + [points[0]],
                              "color": style["neutral"]["surface"], "width": rules["region_edge"] * style["base"]})
    return lines


def area_shapes(spec: dict, page, rect: list[float], rules: dict) -> list[dict]:
    """Each base's zone, on the land where there are boundaries, in its colour, tagged with its series."""
    places = [page(base["point"]) for base in spec["bases"]]
    land = [clipped([page(point) for point in ring], rect) for region in served_regions(spec)
            for ring in region["rings"]]
    shapes = []
    for index, base in enumerate(spec["bases"]):
        window = zone(spec, page, places, index, rect, rules["circle_steps"])
        if not window:
            continue
        pieces = [convex_clipped(ring, window) for ring in land if ring] if spec["regions"] else [window]
        shapes += [tagged({"kind": "polygon", "role": "area", "name": base["name"], "points": piece,
                           "fill": base["color"]}, base["series"], base["tip"])
                   for piece in pieces if len(piece) >= 3]
    return shapes


def band_shapes(spec: dict, page, rect: list[float], rules: dict) -> list[dict]:
    """The rings as filled discs on the land, the widest below, each step nearer the base darker."""
    land = [clipped([page(point) for point in ring], rect) for region in spec["regions"] for ring in region["rings"]]
    left, top, right, bottom = rect
    shapes = []
    for band in spec["bands"]:
        window = [page(point) for point in circle(spec["center"], band["radius"], rules["circle_steps"])][:-1]
        subjects = land if spec["regions"] else [[[left, top], [right, top], [right, bottom], [left, bottom]]]
        pieces = [convex_clipped(subject, window) for subject in subjects if subject]
        shapes += [tagged({"kind": "polygon", "role": "band", "points": piece, "fill": band["color"]}, band["text"],
                          band["tip"]) for piece in pieces if piece]
    return shapes
