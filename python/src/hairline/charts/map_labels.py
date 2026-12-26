"""Labels on a map that never overlap each other or the marks: each label tries eight places around its mark
(right, left, above, below, then the corners), then the same directions further out on a leader line, step by
step; the first free place wins. A label no place keeps off the rings and routes takes the place crossing the
fewest of them, on a surface halo. Labels are placed in the order given (the largest mark first), so the most
important ones get the closest places. Pure; mirrored in R's map_labels.R."""

from __future__ import annotations

import math
import warnings
from collections.abc import Sequence

from hairline.charts.donut_geometry import Measure, baseline_for, line_height, text
from hairline.numbers import listed

DIRECTIONS = [(1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (1, 1), (-1, -1), (-1, 1)]
# Between those, for a label no place in the eight directions keeps clear.
FINER_DIRECTIONS = [(1, -0.5), (1, 0.5), (-1, -0.5), (-1, 0.5), (0.5, -1), (0.5, 1), (-0.5, -1), (-0.5, 1)]


def block_size(lines: list[dict], measure: Measure, style: dict) -> tuple[float, float]:
    widths = [measure(line["text"], "label", line.get("weight")) for line in lines]
    return max(widths), len(lines) * line_height(style, "label")


def block_texts(lines: list[dict], left: float, top: float, width: float, align: str, style: dict) -> list[dict]:
    x = {"left": left, "right": left + width, "center": left + width / 2}[align]
    step = line_height(style, "label")
    return [text(x, baseline_for(top + (index + 0.5) * step, style, "label"), line["text"], "label",
                 line["color"], align, line.get("weight")) for index, line in enumerate(lines)]


def attached(point: list[float], direction: tuple[float, float], size: tuple[float, float]) -> tuple[float, float, str]:
    """Left and top of a block attached at `point` on the side `direction` points to, and its text alignment."""
    width, height = size
    left = point[0] if direction[0] > 0 else point[0] - width if direction[0] < 0 else point[0] - width / 2
    top = point[1] if direction[1] > 0 else point[1] - height if direction[1] < 0 else point[1] - height / 2
    align = "left" if direction[0] > 0 else "right" if direction[0] < 0 else "center"
    return left, top, align


def reach(request: dict, direction: tuple[float, float], distance: float) -> list[float]:
    """The point `distance` beyond the mark's edge in `direction` (its half extents on each axis)."""
    cx, cy = request["center"]
    return [cx + direction[0] * (request["half"][0] + distance), cy + direction[1] * (request["half"][1] + distance)]


def mark_edge(request: dict, direction: tuple[float, float]) -> list[float]:
    """Where a leader leaves the mark: its edge, on a round mark's rim."""
    cx, cy = request["center"]
    share = 1.0 / math.hypot(*direction) if request["round"] else 1.0
    return [cx + direction[0] * request["half"][0] * share, cy + direction[1] * request["half"][1] * share]


def overlaps(first: list[float], second: list[float]) -> bool:
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


def inside(rect: list[float], area: list[float]) -> bool:
    return rect[0] >= area[0] and rect[1] >= area[1] and rect[2] <= area[2] and rect[3] <= area[3]


def segment_crosses(rect: list[float], start: list[float], end: list[float]) -> bool:
    """Whether the segment passes through the rectangle (Liang-Barsky clipping)."""
    low, high = 0.0, 1.0
    dx, dy = end[0] - start[0], end[1] - start[1]
    for step, room in ((-dx, start[0] - rect[0]), (dx, rect[2] - start[0]), (-dy, start[1] - rect[1]),
                       (dy, rect[3] - start[1])):
        if step == 0:
            if room < 0:
                return False
            continue
        share = room / step
        if step < 0:
            low = max(low, share)
        else:
            high = min(high, share)
        if low > high:
            return False
    return True


def crosses(rect: list[float], lines: list[list[list[float]]]) -> bool:
    return any(segment_crosses(rect, line[index], line[index + 1]) for line in lines for index in range(len(line) - 1))


def crossings(rect: list[float], lines: list[list[list[float]]]) -> int:
    """How many segments of the drawn lines pass through the rectangle."""
    return sum(segment_crosses(rect, line[index], line[index + 1]) for line in lines for index in range(len(line) - 1))


def candidates(request: dict, steps: int, rules: dict, base: float,
               directions: Sequence[tuple[float, float]] = DIRECTIONS) -> list[dict]:
    """Places next to the mark, then out on leaders of growing length, up to `steps`."""
    gap, step = rules["label_gap"] * base, rules["leader_step"] * base
    found = [{"point": reach(request, direction, gap), "direction": direction, "leader": None}
             for direction in directions]
    for count in range(1, steps + 1 if request["leader"] else 1):
        for direction in directions:
            end = reach(request, direction, count * step)
            found.append({"point": reach(request, direction, count * step + gap), "direction": direction,
                          "leader": [mark_edge(request, direction), end]})
    return found


def own_rect(request: dict) -> list[float]:
    (cx, cy), (half_x, half_y) = request["center"], request["half"]
    return [cx - half_x, cy - half_y, cx + half_x, cy + half_y]


def is_free(option: dict, rect: list[float], context: dict, strict: bool) -> bool:
    """Inside the area, clear of every placed rectangle, its leader crossing none but its own mark's and those its
    mark lies on, and (when `strict`) clear of the drawn lines."""
    if not inside(rect, context["area"]) or any(overlaps(rect, other) for other in context["taken"]):
        return False
    if option["leader"] and any(segment_crosses(other, *option["leader"]) for other in context["taken"]
                                if not holds(other, context["own"])):
        return False
    return not strict or context["halo"] or not crosses(rect, context["lines"])


def holds(rect: list[float], own: list[float]) -> bool:
    """Whether the mark `own` is the rectangle's or has its centre in it (a small circle on a large one)."""
    x, y = (own[0] + own[2]) / 2, (own[1] + own[3]) / 2
    return rect == own or (rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3])


def option_rect(option: dict, size: tuple[float, float]) -> list[float]:
    left, top, _ = attached(option["point"], option["direction"], size)
    return [left, top, left + size[0], top + size[1]]


def chosen_place(options: list[dict], size: tuple[float, float], context: dict) -> dict | None:
    """The first place clear of everything; else, of the places clear of labels and marks, the one crossing the
    fewest drawn line segments (the first of equals); None when every place meets a label or mark."""
    for option in options:
        if is_free(option, option_rect(option, size), context, True):
            return option
    loose = [option for option in options if is_free(option, option_rect(option, size), context, False)]
    if not loose:
        return None
    return min(loose, key=lambda option: crossings(option_rect(option, size), context["lines"]))


def place_labels(requests: list[dict], obstacles: list[list[float]], area: list[float], measure: Measure,
                 style: dict, rules: dict, lines: list[list[list[float]]] | None = None) -> list[dict]:
    """Texts (and leader lines) for every request {center, half, round, leader, lines, halo}, clear of the
    obstacles' rectangles and, where any place allows, of the drawn `lines` (rings, routes); a request with `halo`
    may sit on lines, on a surface halo. Where no place near the mark is free the leader reaches further; a label
    that finds none at all stays beside its mark, with a warning."""
    taken, shapes, crowded = [list(rect) for rect in obstacles], [], []
    for request in requests:
        size = block_size(request["lines"], measure, style)
        context = {"area": area, "taken": taken, "lines": lines or [], "own": own_rect(request),
                   "halo": request.get("halo", False)}
        near = candidates(request, rules["leader_steps"], rules, style["base"])
        chosen = chosen_place(near, size, context) or \
            chosen_place(candidates(request, rules["leader_steps_far"], rules, style["base"],
                                    DIRECTIONS + FINER_DIRECTIONS), size, context)
        if chosen is None:
            chosen = near[0]
            crowded.append(request["lines"][0]["text"])
        left, top, align = attached(chosen["point"], chosen["direction"], size)
        taken.append([left, top, left + size[0], top + size[1]])
        if chosen["leader"]:
            shapes.append({"kind": "line", "role": "leader", "points": chosen["leader"],
                           "color": style["neutral"]["axis"], "width": style["leader_width"]})
        # A label left on a line (no place clear of the rings and routes) gets a halo, so the line breaks behind it.
        if context["halo"] or crosses(taken[-1], context["lines"]):
            shapes.append(halo_shape(taken[-1], rules["halo_pad"] * style["base"], style))
        shapes += block_texts(request["lines"], left, top, size[0], align, style)
    if crowded:
        warnings.warn(f"hairline: map: no free place for the label of {listed(crowded)}, which overlaps another; draw "
                      "the map larger, or label fewer places", stacklevel=2)
    return shapes


def halo_shape(rect: list[float], pad: float, style: dict) -> dict:
    """A surface rectangle under a label that may sit on lines (the base's name among its routes)."""
    left, top, right, bottom = rect[0] - pad, rect[1] - pad, rect[2] + pad, rect[3] + pad
    return {"kind": "polygon", "role": "halo", "points": [[left, top], [right, top], [right, bottom], [left, bottom]],
            "fill": style["neutral"]["surface"]}
