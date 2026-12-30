"""Map geometry in pt: the spec's longitude and latitude projected (azimuthal equidistant around its origin) and
fitted to the panel's width, north up. Bottom to top: boundaries clipped to the map, driving-time areas, reach
rings with their labels on a halo, routes, the charts on locations, the base, a scale bar when
no ring gives the distances, and labels placed clear of each other (map_labels.py). Pure; mirrored in R's
map_geometry.R."""

from __future__ import annotations

import math
from collections.abc import Callable

from hairline.charts.donut_geometry import Measure, baseline_for, text
from hairline.charts.map_areas import area_shapes, band_shapes, border_lines
from hairline.charts.map_labels import overlaps, own_rect, place_labels
from hairline.charts.map_marks import disc, mark_heights, mark_shapes
from hairline.charts.map_projection import (
    bounds,
    circle,
    destination,
    frame_for,
    great_circle,
    padded,
    project,
    to_page,
)
from hairline.charts.map_shapes import clipped, contains
from hairline.charts.tips import tagged
from hairline.layout.geometry import Box
from hairline.numbers import format_number, word
from hairline.tokens import load_tokens


def region_shapes(spec: dict, page, rect: list[float], rules: dict, style: dict) -> list[dict]:
    shapes = []
    for region in spec["regions"]:
        for ring in region["rings"]:
            points = clipped([page(point) for point in ring], rect)
            if points:
                shape = {"kind": "polygon", "role": "region", "name": region["name"], "points": points,
                         "fill": region.get("fill", spec["land"]), "edge": style["neutral"]["surface"],
                         "edge_width": rules["region_edge"] * style["base"]}
                grouped = "group" in region
                shapes.append(tagged(shape, region["group"], f"{region['name']}: {region['group']}") if grouped
                              else shape)
    return shapes


def isochrone_shapes(spec: dict, page, rect: list[float], rules: dict) -> list[dict]:
    shapes = []
    for area in spec["isochrones"]:
        for ring in area["rings"]:
            points = clipped([page(point) for point in ring], rect)
            if points:
                shapes.append(tagged({"kind": "polygon", "role": "isochrone", "points": points, "fill": area["color"],
                                      "alpha": rules["isochrone_opacity"]}, area["name"], area["tip"]))
    return shapes


def ring_shapes(spec: dict, page, rules: dict, style: dict) -> list[dict]:
    base = style["base"]
    return [tagged({"kind": "line", "role": "ring", "points": [page(point) for point in
                                                                circle(spec["center"], ring["radius"],
                                                                       rules["circle_steps"])],
                    "color": style["neutral"]["muted"], "width": rules["ring_width"] * base,
                    "dash": [length * base for length in rules["ring_dash"]]}, ring["text"], ring["tip"])
            for ring in spec["rings"]]


def ground_color(point: list[float], shapes: list[dict], surface: str) -> str:
    """The colour drawn last at a point: what a halo there must match."""
    return next((shape["fill"] for shape in reversed(shapes)
                 if shape["kind"] == "polygon" and contains(shape["points"], point)), surface)


def halo_box(x: float, y: float, width: float, style: dict, pad: float) -> list[float]:
    """[left, top, right, bottom] around a label centred at x on baseline y."""
    size = style["sizes"]["label"]
    return [x - width / 2 - pad, y - style["cap_height"] * size - pad, x + width / 2 + pad,
            y + style["descender"] * size + pad]


def ring_labels(spec: dict, page, measure: Measure, rules: dict, style: dict,
                ground: Callable[[list[float]], str]) -> tuple[list[dict], list[list[float]]]:
    """Each ring's distance on a halo where the ring meets the first free bearing; the halos, kept clear by
    the other labels."""
    shapes, halos, pad = [], [], rules["halo_pad"] * style["base"]
    for ring in spec["rings"]:
        width = measure(ring["text"], "label")
        options = []
        for bearing in rules["ring_label_bearings"]:
            x, middle = page(destination(spec["center"], bearing, ring["radius"]))
            y = baseline_for(middle, style, "label")
            options.append((x, y, halo_box(x, y, width, style, pad)))
        x, y, halo = next((option for option in options if not any(overlaps(option[2], other) for other in halos)),
                          options[0])
        halos.append(halo)
        corners = [[halo[0], halo[1]], [halo[2], halo[1]], [halo[2], halo[3]], [halo[0], halo[3]]]
        shapes += [{"kind": "polygon", "role": "halo", "points": corners,
                    "fill": ground([x, (halo[1] + halo[3]) / 2])},
                   text(x, y, ring["text"], "label", spec["quiet"], "center")]
    return shapes, halos


def smoothed(points: list[list[float]], step: float, window: int) -> list[list[float]]:
    """The line at equal steps, each point the mean of `window` neighbours on both sides (fewer towards the ends, which
    stay): a routed road has more bends than a map can show."""
    along = [0.0]
    for start, end in zip(points, points[1:], strict=False):
        along.append(along[-1] + math.dist(start, end))
    even, index = [points[0]], 0
    for count in range(1, math.ceil(along[-1] / step)):
        while along[index + 1] <= count * step:
            index += 1
        share = (count * step - along[index]) / (along[index + 1] - along[index])
        start, end = points[index], points[index + 1]
        even.append([start[0] + (end[0] - start[0]) * share, start[1] + (end[1] - start[1]) * share])
    even.append(points[-1])
    found = []
    for index in range(len(even)):
        half = min(window, index, len(even) - 1 - index)
        near = even[index - half:index + half + 1]
        found.append([sum(x for x, _ in near) / len(near), sum(y for _, y in near) / len(near)])
    return found


def route_shapes(spec: dict, page, rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    """The line between the base and each place (a great circle, or the line supplied, smoothed), above all lines a dot
    at each place, and the places' label requests. A place with its own chart has no dot."""
    lines, places, requests, base = [], [], [], style["base"]
    radius = rules["dot_radius"] * base
    for route in spec["routes"]:
        end = page(route["point"])
        paths = route["paths"] or [great_circle(spec["center"], route["point"], rules["route_steps"])]
        for path in paths:
            line = [page(point) for point in path]
            points = line if route["paths"] is None else smoothed(line, rules["path_step"] * base, rules["path_window"])
            lines.append(tagged({"kind": "line", "role": "route", "points": points, "color": spec["route_color"],
                                 "width": rules["route_width"] * base}, route["name"], route["tip"]))
        if route["lines"]:
            places.append(tagged({"kind": "polygon", "role": "destination", "points": disc(end[0], end[1], radius),
                                  "fill": spec["place_color"]}, route["name"], route["tip"]))
            requests.append({"center": end, "half": [radius, radius], "round": True, "leader": True,
                             "lines": route["lines"]})
    return lines + places, requests


def city_requests(spec: dict, page, rect: list[float], rules: dict, style: dict) -> list[dict]:
    """The towns for orientation that lie on the map: small grey dots with their names, drawn where there is room."""
    radius, requests = rules["quiet_radius"] * style["base"], []
    for city in spec["cities"]:
        x, y = page(city["point"])
        if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
            mark = {"kind": "polygon", "role": "city", "name": city["name"], "points": disc(x, y, radius),
                    "fill": spec["quiet"]}
            requests.append({"center": [x, y], "half": [radius, radius], "round": True, "leader": False,
                             "optional": True, "mark": mark, "lines": [{"text": city["name"], "color": spec["quiet"]}]})
    return requests


def base_shapes(spec: dict, page, rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    if spec["center"] is None:
        return [], []
    x, y = page(spec["center"])
    radius = rules["base_radius"] * style["base"]
    shape = {"kind": "polygon", "role": "base", "points": disc(x, y, radius), "fill": style["neutral"]["ink"],
             "edge": style["neutral"]["surface"], "edge_width": rules["edge_width"] * style["base"]}
    lines = [{"text": spec["center_name"], "color": style["neutral"]["ink"]}] if spec["center_name"] else []
    request = {"center": [x, y], "half": [radius, radius], "round": True, "leader": False, "lines": lines}
    return [shape], [request]


def served_shapes(spec: dict, page, rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    """A dot for each of several bases, and its name to place."""
    shapes, requests, radius = [], [], rules["dot_radius"] * style["base"]
    for base in spec["bases"]:
        x, y = page(base["point"])
        shapes.append({"kind": "polygon", "role": "served_base", "points": disc(x, y, radius),
                       "fill": style["neutral"]["ink"]})
        requests.append({"center": [x, y], "half": [radius, radius], "round": True, "leader": True,
                         "lines": [{"text": base["name"], "color": style["neutral"]["ink"]}]})
    return shapes, requests


def nice_length(most: float) -> float:
    """The longest 1, 2 or 5 times a power of ten that is at most `most`."""
    power = 10 ** math.floor(math.log10(most))
    return max(step * power for step in (1, 2, 5) if step * power <= most)


def scale_bar(frame: dict, rules: dict, style: dict) -> tuple[list[dict], list[float]]:
    """A bar of a round number of km at the map's lower left, its length written after it."""
    base, rect = style["base"], frame["rect"]
    length = nice_length(rules["scale_share"] * (rect[2] - rect[0]) / frame["scale"])
    left, y = rect[0] + rules["scale_inset"] * base, rect[3] - rules["scale_inset"] * base
    right, tick = left + length * frame["scale"], rules["scale_tick"] * base
    label = word("distance_km", None, distance=format_number(length, 0))
    baseline = baseline_for(y - tick / 2, style, "label")
    shapes = [{"kind": "line", "role": "scale", "points": [[left, y - tick], [left, y], [right, y], [right, y - tick]],
               "color": style["neutral"]["ink"], "width": style["axis_width"]},
              text(right + rules["label_gap"] * base, baseline, label, "label", style["neutral"]["muted"])]
    return shapes, [left, y - tick, right + rules["label_gap"] * base, y]


FRAME_PASSES = 3  # the scale shrinks a little as the frame grows, so its height is settled in steps


def map_frame(spec: dict, box: Box, rules: dict, style: dict) -> dict:
    """The frame around all places, reaching further north where a column would stand out of it."""
    km = [project(spec["origin"], point) for point in spec["frame_points"]]
    west, south, east, north = padded(bounds(km), rules["pad"], rules["least_km"])
    frame = frame_for([west, south, east, north], box, rules["most_tall"])
    risen = [(project(spec["origin"], mark["point"])[1], height + rules["label_gap"] * style["base"])
             for mark, height in zip(spec["marks"], mark_heights(spec, rules, style), strict=True) if height > 0]
    for _ in range(FRAME_PASSES):
        north = max([north, *(foot + height / frame["scale"] for foot, height in risen)])
        frame = frame_for([west, south, east, north], box, rules["most_tall"])
    return frame


def map_drawing(spec: dict, box: Box, measure: Measure, style: dict) -> list[dict]:
    """All shapes and texts of one map inside `box` (pt from the figure's top-left corner)."""
    rules = load_tokens()["map"]
    frame = map_frame(spec, box, rules, style)

    def page(point):
        return to_page(frame, project(spec["origin"], point))
    rect = frame["rect"]
    shapes = region_shapes(spec, page, rect, rules, style) + area_shapes(spec, page, rect, rules)
    shapes += band_shapes(spec, page, rect, rules) + isochrone_shapes(spec, page, rect, rules)
    grounds = list(shapes)

    def ground(point):
        return ground_color(point, grounds, style["neutral"]["surface"])
    shapes += border_lines(spec, page, rect, rules, style)
    shapes += ring_shapes(spec, page, rules, style) if spec["center"] is not None else []
    routes, route_requests = route_shapes(spec, page, rules, style)
    marks, requests = mark_shapes(spec, [page(mark["point"]) for mark in spec["marks"]], rules, style)
    base, base_requests = base_shapes(spec, page, rules, style)
    served, served_requests = served_shapes(spec, page, rules, style)
    labels, obstacles = ring_labels(spec, page, measure, rules, style, ground)
    if not spec["rings"]:
        bar, bar_rect = scale_bar(frame, rules, style)
        labels, obstacles = labels + bar, obstacles + [bar_rect]
    everything = base_requests + served_requests + requests + route_requests
    cities = city_requests(spec, page, rect, rules, style)
    obstacles += [own_rect(request) for request in everything]
    area = [box.x, rect[1], box.x + box.width, rect[3]]
    drawn = [shape["points"] for shape in shapes + routes if shape["kind"] == "line"
             and shape["role"] != "border"]
    placed = place_labels([request for request in everything if request["lines"]] + cities, obstacles, area, measure,
                          style, rules, drawn, ground)
    return shapes + routes + marks + base + served + labels + placed
