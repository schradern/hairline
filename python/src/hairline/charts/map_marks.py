"""Charts on map locations, in pt: proportional circles (area by value), small bars per group or one
stacked column standing on the location, or small donuts (area by total, segments by group); each with the rectangle
its label must keep clear of. Pure; mirrored in R's map_marks.R."""

from __future__ import annotations

import math

from hairline.charts.donut_geometry import arc
from hairline.charts.tips import tagged

DISC_STEPS = 48


def disc(cx: float, cy: float, radius: float) -> list[list[float]]:
    return [[cx + radius * math.cos(2 * math.pi * step / DISC_STEPS),
             cy + radius * math.sin(2 * math.pi * step / DISC_STEPS)] for step in range(DISC_STEPS)]


def scaled_radius(value: float, largest: float, most: float, rules: dict, base: float) -> float:
    """Radius whose area is proportional to the value, the largest at `most`, none below `least_radius`."""
    share = math.sqrt(value / largest) if largest > 0 and value > 0 else 0.0
    return max(most * share, rules["least_radius"]) * base


def valued_disc(value: float, color: str, largest: float, rules: dict, style: dict) -> tuple[float, str]:
    """Radius and colour of a place's circle; a place with 0 is a small grey dot, there but without any."""
    if value == 0:
        return rules["quiet_radius"] * style["base"], style["neutral"]["faint"]
    return scaled_radius(value, largest, rules["symbol_radius"], rules, style["base"]), color


def circle_mark(mark: dict, at: list[float], largest: float, rules: dict, style: dict) -> tuple[list[dict], dict]:
    radius, fill = valued_disc(mark["value"], mark["color"], largest, rules, style)
    shape = tagged({"kind": "polygon", "role": "symbol", "name": mark["name"], "radius": radius,
                    "points": disc(at[0], at[1], radius), "fill": fill, "alpha": rules["symbol_opacity"],
                    "edge": style["neutral"]["surface"], "edge_width": rules["edge_width"] * style["base"]},
                   mark["name"], mark["tip"])
    return [shape], {"center": at, "half": [radius, radius], "round": True}


def standing(left: float, right: float, foot: float, top: float, rules: dict, style: dict) -> tuple[dict, dict]:
    """The line bars or a column stand on, and the extent of both."""
    gap = rules["bar_gap"] * style["base"]
    line = {"kind": "line", "role": "bar_base", "points": [[left - gap, foot], [right + gap, foot]],
            "color": style["neutral"]["ink"], "width": style["axis_width"]}
    return line, {"center": [(left + right) / 2, (foot + top) / 2], "half": [(right - left) / 2 + gap,
                                                                             (foot - top) / 2], "round": False}


def bar_marks(mark: dict, at: list[float], largest: float, rules: dict, style: dict) -> tuple[list[dict], dict]:
    """Bars side by side, centred on the location and standing on it; height by value on one scale for the map."""
    base = style["base"]
    width, gap, tallest = rules["bar_width"] * base, rules["bar_gap"] * base, rules["bar_height"] * base
    count = len(mark["parts"])
    left = at[0] - (count * width + (count - 1) * gap) / 2
    shapes, top = [], at[1]
    for index, part in enumerate(mark["parts"]):
        x, height = left + index * (width + gap), tallest * part["value"] / largest if largest > 0 else 0.0
        top = min(top, at[1] - height)
        shapes.append(tagged({"kind": "polygon", "role": "bar", "name": mark["name"], "fill": part["color"],
                              "points": [[x, at[1]], [x + width, at[1]], [x + width, at[1] - height],
                                         [x, at[1] - height]]}, part["name"], part["tip"]))
    right = left + count * width + (count - 1) * gap
    line, extent = standing(left, right, at[1], top, rules, style)
    return [*shapes, line], extent


def stacked_marks(mark: dict, at: list[float], largest: float, rules: dict, style: dict) -> tuple[list[dict], dict]:
    """One column standing on the location, its height by the location's total on one scale for the map, the parts
    from the foot up in group order."""
    base = style["base"]
    half, tallest = rules["column_width"] * base / 2, rules["column_height"] * base
    left, right, foot, shapes = at[0] - half, at[0] + half, at[1], []
    parts = [part for part in mark["parts"] if part["value"] > 0]
    # Dividers leave most of the smallest step to its colour.
    smallest = min((tallest * part["value"] / largest for part in parts), default=0.0)
    edge = min(rules["edge_width"] * base, rules["column_edge_share"] * smallest)
    for part in parts:
        top = foot - tallest * part["value"] / largest
        shapes.append(tagged({"kind": "polygon", "role": "stack", "name": mark["name"], "fill": part["color"],
                              "points": [[left, foot], [right, foot], [right, top], [left, top]],
                              "edge": style["neutral"]["surface"], "edge_width": edge},
                             part["name"], part["tip"]))
        foot = top
    line, extent = standing(left, right, at[1], foot, rules, style)
    return [*shapes, line], extent


def donut_marks(mark: dict, at: list[float], largest: float, rules: dict, style: dict) -> tuple[list[dict], dict]:
    """A small donut with its area by the location's total, segments clockwise from the top in group order."""
    radius = scaled_radius(mark["value"], largest, rules["donut_radius"], rules, style["base"])
    inner, start, shapes = radius * rules["donut_hole"], 90.0, []
    for part in mark["parts"]:
        end = start - 360 * part["value"] / mark["value"] if mark["value"] > 0 else start
        if start - end > 0:
            outline = arc(at[0], at[1], radius, start, end, rules["arc_step"]) + arc(at[0], at[1], inner, end,
                                                                                    start, rules["arc_step"])
            shapes.append(tagged({"kind": "polygon", "role": "segment", "name": mark["name"], "fill": part["color"],
                                  "points": outline, "edge": style["neutral"]["surface"],
                                  "edge_width": rules["edge_width"] * style["base"]}, part["name"], part["tip"]))
        start = end
    return shapes, {"center": at, "half": [radius, radius], "round": True}


def dot_mark(mark: dict, at: list[float], largest: float, rules: dict, style: dict) -> tuple[list[dict], dict]:
    """A location without a value: a small dot."""
    radius = rules["dot_radius"] * style["base"]
    shape = tagged({"kind": "polygon", "role": "dot", "name": mark["name"], "points": disc(at[0], at[1], radius),
                    "fill": mark["color"]}, mark["name"], mark["tip"])
    return [shape], {"center": at, "half": [radius, radius], "round": True}


DRAWERS = {"dot": dot_mark, "circle": circle_mark, "bars": bar_marks, "stacked": stacked_marks,
           "donut": donut_marks}


def largest_value(spec: dict) -> float:
    if spec["kind"] == "bars":
        return max((part["value"] for mark in spec["marks"] for part in mark["parts"]), default=0.0)
    return max((mark["value"] for mark in spec["marks"]), default=0.0)


def mark_heights(spec: dict, rules: dict, style: dict) -> list[float]:
    """How far each mark rises above its place, for bars and columns, which stand on it."""
    tallest = {"bars": rules["bar_height"], "stacked": rules["column_height"]}.get(spec["kind"], 0.0)
    largest = largest_value(spec)
    if tallest == 0 or largest <= 0:
        return [0.0] * len(spec["marks"])
    highest = [max((part["value"] for part in mark["parts"]), default=0.0) if spec["kind"] == "bars" else mark["value"]
               for mark in spec["marks"]]
    return [tallest * style["base"] * value / largest for value in highest]


def mark_shapes(spec: dict, places: list[list[float]], rules: dict, style: dict) -> tuple[list[dict], list[dict]]:
    """Every location's mark, and per location the label request (lines from the spec) with its mark's extent."""
    largest, shapes, requests = largest_value(spec), [], []
    for mark, at in zip(spec["marks"], places, strict=True):
        drawn, extent = DRAWERS[spec["kind"]](mark, at, largest, rules, style)
        shapes += drawn
        requests.append({**extent, "leader": True, "lines": mark["lines"]})
    return shapes, requests

