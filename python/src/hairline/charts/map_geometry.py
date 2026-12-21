"""Map geometry in pt: the spec's longitude and latitude projected (azimuthal equidistant around its origin) and
fitted to the panel's width, north up. Bottom to top: boundaries clipped to the map, driving-time areas, reach
rings with their labels on a surface halo, great-circle routes, the charts on locations, the base, a scale bar when
no ring gives the distances, and labels placed clear of each other (map_labels.py). Pure; mirrored in R's
map_geometry.R."""

from __future__ import annotations

import math

from hairline.charts.donut_geometry import Measure, baseline_for, text
from hairline.charts.map_areas import area_shapes, border_lines
from hairline.charts.map_labels import overlaps, own_rect, place_labels
from hairline.charts.map_marks import disc, mark_shapes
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
from hairline.charts.map_shapes import clipped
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
                         "fill": region.get("fill", style["neutral"]["band"]), "edge": style["neutral"]["surface"],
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


def halo_box(x: float, y: float, width: float, style: dict, pad: float) -> list[float]:
    """[left, top, right, bottom] around a label centred at x on baseline y."""
    size = style["sizes"]["label"]
    return [x - width / 2 - pad, y - style["cap_height"] * size - pad, x + width / 2 + pad,
            y + style["descender"] * size + pad]


def ring_labels(spec: dict, page, measure: Measure, rules: dict, style: dict) -> tuple[list[dict], list[list[float]]]:
    """Each ring's distance on a surface halo where the ring meets the first free bearing; the halos, kept clear by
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
        shapes += [{"kind": "polygon", "role": "halo", "points": corners, "fill": style["neutral"]["surface"]},
                   text(x, y, ring["text"], "label", style["neutral"]["muted"], "center")]
    return shapes, halos


def route_shapes(spec: dict, page, rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    """Great-circle lines from the base to each destination, a dot at the end, and the destinations' labels."""
    shapes, requests, base = [], [], style["base"]
    radius = rules["dot_radius"] * base
    for route in spec["routes"]:
        line = [page(point) for point in great_circle(spec["center"], route["point"], rules["route_steps"])]
        end = line[-1]
        shapes += [tagged({"kind": "line", "role": "route", "points": line, "color": spec["route_color"],
                           "width": rules["route_width"] * base}, route["name"], route["tip"]),
                   {"kind": "polygon", "role": "destination", "points": disc(end[0], end[1], radius),
                    "fill": spec["route_color"]}]
        requests.append({"center": end, "half": [radius, radius], "round": True, "leader": True,
                         "lines": route["lines"]})
    return shapes, requests


def base_shapes(spec: dict, page, rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    if spec["center"] is None:
        return [], []
    x, y = page(spec["center"])
    radius = rules["base_radius"] * style["base"]
    shape = {"kind": "polygon", "role": "base", "points": disc(x, y, radius), "fill": style["neutral"]["ink"],
             "edge": style["neutral"]["surface"], "edge_width": rules["edge_width"] * style["base"]}
    lines = [{"text": spec["center_name"], "color": style["neutral"]["ink"]}] if spec["center_name"] else []
    request = {"center": [x, y], "half": [radius, radius], "round": True, "leader": False, "lines": lines,
               "halo": True}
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


def map_frame(spec: dict, box: Box, rules: dict) -> dict:
    km = [project(spec["origin"], point) for point in spec["frame_points"]]
    return frame_for(padded(bounds(km), rules["pad"], rules["least_km"]), box, rules["most_tall"])


def map_drawing(spec: dict, box: Box, measure: Measure, style: dict) -> list[dict]:
    """All shapes and texts of one map inside `box` (pt from the figure's top-left corner)."""
    rules = load_tokens()["map"]
    frame = map_frame(spec, box, rules)

    def page(point):
        return to_page(frame, project(spec["origin"], point))
    rect = frame["rect"]
    shapes = region_shapes(spec, page, rect, rules, style) + area_shapes(spec, page, rect, rules)
    shapes += border_lines(spec, page, rect, rules, style)
    shapes += isochrone_shapes(spec, page, rect, rules)
    shapes += ring_shapes(spec, page, rules, style) if spec["center"] is not None else []
    routes, route_requests = route_shapes(spec, page, rules, style)
    marks, requests = mark_shapes(spec, [page(mark["point"]) for mark in spec["marks"]], rules, style)
    base, base_requests = base_shapes(spec, page, rules, style)
    served, served_requests = served_shapes(spec, page, rules, style)
    labels, obstacles = ring_labels(spec, page, measure, rules, style) if spec["center"] is not None else ([], [])
    if not spec["rings"]:
        bar, bar_rect = scale_bar(frame, rules, style)
        labels, obstacles = labels + bar, obstacles + [bar_rect]
    everything = base_requests + served_requests + requests + route_requests
    obstacles += [own_rect(request) for request in everything]
    area = [box.x, rect[1], box.x + box.width, rect[3]]
    drawn = [shape["points"] for shape in shapes + routes if shape["kind"] == "line"]
    placed = place_labels([request for request in everything if request["lines"]], obstacles, area, measure, style,
                          rules, drawn)
    return shapes + routes + marks + base + served + labels + placed
