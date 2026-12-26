"""Donut geometry in pt: segment outlines with constant-width gaps, outside labels with leader lines,
labels along the rings, the centre total and the hierarchical key. Pure: the same inputs give the same
shapes in both languages; `measure(text, role)` supplies text widths."""

from __future__ import annotations

import math
from collections.abc import Callable

from hairline.charts.tips import tagged
from hairline.charts.wrapping import TOLERANCE, fit_lines, spread_blocks, widest_line, wrap_words
from hairline.color.vision import contrast
from hairline.errors import HairlineLayoutError
from hairline.layout.geometry import Box
from hairline.tokens import load_tokens

Measure = Callable[..., float]


def point(cx: float, cy: float, radius: float, angle: float) -> list[float]:
    return [cx + radius * math.cos(math.radians(angle)), cy - radius * math.sin(math.radians(angle))]


def arc(cx: float, cy: float, radius: float, start: float, end: float, step: float) -> list[list[float]]:
    count = max(2, math.ceil(abs(start - end) / step) + 1)
    return [point(cx, cy, radius, start + (end - start) * index / (count - 1)) for index in range(count)]


def segment_polygon(cx: float, cy: float, inner: float, outer: float, span: tuple[float, float],
                    rules: dict) -> list[list[float]] | None:
    """Annulus sector from span[0] down to span[1] (degrees, clockwise), inset so neighbours keep a fixed gap."""
    gap, step = rules["gap_pt"], rules["arc_step"]
    inset_outer = math.degrees(math.asin(min(1.0, gap / 2 / outer)))
    inset_inner = math.degrees(math.asin(min(1.0, gap / 2 / inner)))
    start, end = span
    if start - end <= 2 * inset_inner:
        return None
    return arc(cx, cy, outer, start - inset_outer, end + inset_outer, step) + arc(
        cx, cy, inner, end + inset_inner, start - inset_inner, step)


def ring_radii(count: int, radius: float, hole: float, gap: float) -> list[tuple[float, float]]:
    start = hole * radius
    thickness = (radius - start - gap * (count - 1)) / count
    return [(start + ring * (thickness + gap), start + ring * (thickness + gap) + thickness) for ring in range(count)]


def ring_spans(ring: list[dict]) -> list[tuple[float, float]]:
    spans, cumulative = [], 0.0
    for segment in ring:
        spans.append((90 - 360 * cumulative, 90 - 360 * (cumulative + segment["share"])))
        cumulative += segment["share"]
    return spans


def segment_shapes(rings: list[list[dict]], cx: float, cy: float, radii: list[tuple[float, float]],
                   rules: dict) -> list[dict]:
    shapes = []
    for ring, (inner, outer) in zip(rings, radii, strict=True):
        for segment, span in zip(ring, ring_spans(ring), strict=True):
            points = segment_polygon(cx, cy, inner, outer, span, rules)
            if points:
                shapes.append(tagged({"kind": "polygon", "points": points, "fill": segment["color"]},
                                     segment["name"], f"{segment['name']}: {segment['share_text']}"))
    return shapes


def text(x: float, y: float, content: str, role: str, color: str, align: str = "left",
         weight: int | None = None) -> dict:
    return {"kind": "text", "x": x, "y": y, "text": content, "role": role, "color": color, "align": align,
            "weight": weight}


def line_height(style: dict, role: str) -> float:
    return style["sizes"][role] * (1 + style["line_gap"])


def baseline_for(centre: float, style: dict, role: str) -> float:
    return centre + style["cap_height"] * style["sizes"][role] / 2


def label_pair(segment: dict, x: float, y: float, side: str, measure: Measure, style: dict, rules: dict,
               lines: list[str] | None = None) -> list:
    """Name in ink, share in muted, reading left to right, aligned away from the donut. A wrapped name takes
    `lines`, the first centred on `y`; the share follows the last, or stands alone after an empty last line."""
    size, neutral, line = style["sizes"]["label"], style["neutral"], line_height(style, "label")
    lines = lines or [segment["name"]]
    space, baseline = rules["label_space"] * size, baseline_for(y + (len(lines) - 1) * line, style, "label")
    shapes = [text(x, baseline_for(y + index * line, style, "label"), content, "label", neutral["ink"],
                   "left" if side == "right" else "right") for index, content in enumerate(lines[:-1])]
    if not lines[-1]:
        return shapes + [text(x, baseline, segment["share_text"], "label", neutral["muted"],
                              "left" if side == "right" else "right")]
    if side == "right":
        name_width = measure(lines[-1], "label")
        return shapes + [text(x, baseline, lines[-1], "label", neutral["ink"]),
                         text(x + name_width + space, baseline, segment["share_text"], "label", neutral["muted"])]
    share_width = measure(segment["share_text"], "label")
    return shapes + [text(x - share_width - space, baseline, lines[-1], "label", neutral["ink"], "right"),
                     text(x, baseline, segment["share_text"], "label", neutral["muted"], "right")]


def outside_width(ring: list[dict], measure: Measure, style: dict, rules: dict) -> float:
    space = rules["label_space"] * style["sizes"]["label"]
    widest = max((measure(segment["name"], "label") + space + measure(segment["share_text"], "label")
                  for segment in ring), default=0.0)
    return (rules["leader_elbow"] + rules["leader_run"] + rules["label_gap"]) * style["base"] + widest


def outside_lines(ring: list[dict], box: Box, radius: float, measure: Measure, style: dict, rules: dict,
                  chart: str) -> list[list[str]]:
    """Each label's lines: one while the labels fit beside the ring, wrapped into the room beside a ring of the
    minimum radius otherwise."""
    room = box.width / 2 - radius - (rules["leader_elbow"] + rules["leader_run"] + rules["label_gap"]) * style["base"]
    space = rules["label_space"] * style["sizes"]["label"]
    return [fit_lines(segment["name"], room, measure, chart, "the label", measure(segment["share_text"], "label"),
                      space) for segment in ring]


def leader_entries(ring: list[dict], cx: float, cy: float, radius: float, style: dict, rules: dict,
                   spans: list[tuple[float, float]] | None = None) -> list[dict]:
    entries = []
    for segment, (start, end) in zip(ring, spans or ring_spans(ring), strict=True):
        middle = (start + end) / 2
        side = "right" if math.cos(math.radians(middle)) >= -1e-9 else "left"
        entries.append({"segment": segment, "side": side,
                        "anchor": point(cx, cy, radius + rules["leader_offset"] * style["base"], middle),
                        "knee": point(cx, cy, radius + rules["leader_elbow"] * style["base"], middle)})
    return entries


def placed_leaders(ring: list[dict], cx: float, cy: float, radius: float, box: Box, style: dict, rules: dict,
                   spans: list[tuple[float, float]] | None = None, lines: list[list[str]] | None = None) -> list[dict]:
    """Each label's side, lines, height `y` and leader `points`, in the segments' own order down each side; `routed`
    marks a leader that turns beyond the ring (see leader_points)."""
    line, base, placed = line_height(style, "label"), style["base"], []
    entries = leader_entries(ring, cx, cy, radius, style, rules, spans)
    for entry, entry_lines in zip(entries, lines or [[segment["name"]] for segment in ring], strict=True):
        entry["lines"] = entry_lines
    for side, direction in (("left", -1), ("right", 1)):
        group = sorted((entry for entry in entries if entry["side"] == side), key=lambda entry: entry["knee"][1])
        lifts = [(len(entry["lines"]) - 1) * line / 2 for entry in group]
        centres = spread_blocks([entry["knee"][1] + lift for entry, lift in zip(group, lifts, strict=True)],
                                [len(entry["lines"]) * line for entry in group], box.y, box.y + box.height,
                                in_order=True)
        elbow, run = radius + rules["leader_elbow"] * base, rules["leader_run"] * base
        for entry, centre, lift in zip(group, centres, lifts, strict=True):
            entry["y"], entry["end_x"] = centre - lift, cx + direction * (elbow + run)
            entry["points"] = leader_points(entry, (cx, cy), radius)
            entry["routed"] = entry["points"] is None
        for entry, turn in turns(group, run):
            entry["points"] = [entry["anchor"], entry["knee"], [cx + direction * (elbow + turn), entry["knee"][1]],
                               [cx + direction * (elbow + turn), entry["y"]], [entry["end_x"], entry["y"]]]
        placed += group
    return placed


def turns(group: list[dict], run: float) -> list[tuple[dict, float]]:
    """How far past the elbow each routed leader of a side turns: every one on a line of its own, so that neighbours
    neither share a line nor cross. Among labels pushed down the lowest turns first, among those pushed up the
    highest."""
    routed = [entry for entry in group if entry["routed"]]
    down = [entry for entry in reversed(routed) if entry["y"] >= entry["knee"][1]]
    up = [entry for entry in routed if entry["y"] < entry["knee"][1]]
    return [(entry, run * rank / len(pushed)) for pushed in (down, up) for rank, entry in enumerate(pushed)]


def tangled(leaders: list[dict], radius: float, style: dict, rules: dict) -> bool:
    """Whether more than `most_routed` labels of one side stand away from their segments, or any does beside a ring
    that the labels have pressed to its minimum radius."""
    allowed = rules["most_routed"] if radius > rules["min_radius"] * style["base"] else 0
    return any(sum(entry["routed"] for entry in leaders if entry["side"] == side) > allowed
               for side in ("left", "right"))


def outside_labels(ring: list[dict], cx: float, cy: float, radius: float, box: Box, measure: Measure,
                   style: dict, rules: dict, spans: list[tuple[float, float]] | None = None,
                   lines: list[list[str]] | None = None) -> list[dict]:
    """Labels beside the ring on leader lines that meet their first line; labels taller than the panel run on
    below it (the figure grows to hold them)."""
    primitives = []
    for entry in placed_leaders(ring, cx, cy, radius, box, style, rules, spans, lines):
        direction = -1 if entry["side"] == "left" else 1
        primitives.append({"kind": "line", "points": entry["points"], "color": style["neutral"]["axis"],
                           "width": style["leader_width"]})
        primitives += label_pair(entry["segment"], entry["end_x"] + direction * rules["label_gap"] * style["base"],
                                 entry["y"], entry["side"], measure, style, rules, entry["lines"])
    return primitives


def leader_points(entry: dict, centre: tuple[float, float], radius: float) -> list[list[float]] | None:
    """From the segment to its label's line: across to the label's height at the knee, then along it. A label
    pushed past its segment's height (labels spread apart near the top or bottom) would draw that across the ring:
    None, and the leader runs out at the knee's height and turns beyond the ring's widest point instead."""
    direct = [entry["anchor"], [entry["knee"][0], entry["y"]], [entry["end_x"], entry["y"]]]
    return direct if clear_of_ring(direct, centre, radius) else None


LEADER_STEPS = 16


def clear_of_ring(points: list[list[float]], centre: tuple[float, float], radius: float) -> bool:
    """Every point along the polyline at least `radius` from the centre."""
    for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False):
        for step in range(LEADER_STEPS + 1):
            t = step / LEADER_STEPS
            if math.hypot(x1 + (x2 - x1) * t - centre[0], y1 + (y2 - y1) * t - centre[1]) < radius - TOLERANCE:
                return False
    return True


def total_lines(label: str, hole: float, measure: Measure, style: dict) -> list[str]:
    """The total's label in as few lines as the hole allows: the block of value and lines fits inside the circle."""
    panel, caption, count = line_height(style, "panel"), line_height(style, "caption"), 1
    while (panel + count * caption) / 2 < hole:
        room = 2 * math.sqrt(hole ** 2 - ((panel + count * caption) / 2) ** 2)
        lines = wrap_words(label, room + TOLERANCE, measure, "caption")
        if widest_line(lines, measure, "caption") > room + TOLERANCE:
            break
        if len(lines) <= count:
            return lines
        count += 1
    words = max(label.split() or [label], key=lambda word: measure(word, "caption"))
    raise HairlineLayoutError(f"hairline: donut: total_label {label!r} does not fit the hole, {2 * hole:.0f} pt "
                              f"across ({words!r} alone needs {measure(words, 'caption'):.0f} pt). Shorten it, "
                              "leave it out, or use a wider size")


def centre_total(total: str | None, label: str | None, cx: float, cy: float, style: dict,
                 lines: list[str] | None = None) -> list[dict]:
    if total is None:
        return []
    neutral, caption_line = style["neutral"], line_height(style, "caption")
    lines = lines or ([label] if label else [])
    value_baseline = baseline_for(cy, style, "panel") - len(lines) * caption_line / 2
    primitives = [text(cx, value_baseline, total, "panel", neutral["ink"], "center")]
    for index, content in enumerate(lines):
        primitives.append(text(cx, value_baseline + (index + 1) * caption_line, content, "caption", neutral["muted"],
                               "center"))
    return primitives


def key_rows(rings: list[list[dict]]) -> list[tuple[int, dict]]:
    """Segments depth first: each parent followed by its children, in drawing order."""
    def children(depth: int, parent: int | None) -> list[tuple[int, dict]]:
        if depth == len(rings):
            return []
        rows = []
        for segment in rings[depth]:
            if segment["parent"] == parent:
                rows += [(depth, segment)] + children(depth + 1, segment["index"])
        return [row for row in rows if not repeats_parent(row, rows)]
    return children(0, None)


def repeats_parent(row: tuple[int, dict], rows: list[tuple[int, dict]]) -> bool:
    """An only child named like its parent (an unsplit category) adds nothing to the key."""
    depth, segment = row
    parents = [item for level, item in rows if level == depth - 1 and item["index"] == segment["parent"]]
    return bool(parents) and parents[0]["name"] == segment["name"] and parents[0]["share"] == segment["share"]


def key_right(rows: list[tuple[int, dict]], x: float, right: float, measure: Measure, style: dict,
              rules: dict) -> float:
    """Shares right-aligned just past the longest name, not at the far edge of a wide panel."""
    base = style["base"]
    names = max(depth * rules["key_indent"] * base + measure(segment["name"], "label") for depth, segment in rows)
    shares = max(measure(segment["share_text"], "label") for _, segment in rows)
    return min(right, x + (style["swatch"] + style["swatch_text"] + rules["key_gap"]) * base + names + shares)


def key_lines(rows: list[tuple[int, dict]], x: float, right: float, measure: Measure, style: dict,
              rules: dict, chart: str = "donut") -> list[list[str]]:
    """Each key name's lines: one while names and shares fit the panel, wrapped before the share column
    otherwise."""
    base = style["base"]
    shares = max(measure(segment["share_text"], "label") for _, segment in rows)
    text_left = (style["swatch"] + style["swatch_text"]) * base
    return [fit_lines(segment["name"], right - shares - rules["key_gap"] * base - x - depth * rules["key_indent"]
                      * base - text_left, measure, chart, "the key name") for depth, segment in rows]


def square(x: float, y: float, side: float, fill: str) -> dict:
    return {"kind": "polygon", "points": [[x, y], [x + side, y], [x + side, y + side], [x, y + side]], "fill": fill}


def hierarchical_key(rings: list[list[dict]], x: float, box: Box, cy: float, measure: Measure, style: dict,
                     rules: dict, chart: str = "donut") -> list[dict]:
    """Rows centred beside the donut; a name wraps before the share column, which stays on its first line. Rows
    taller than the panel start at its top and run on below it (the figure grows to hold them)."""
    base, neutral, rows = style["base"], style["neutral"], key_rows(rings)
    right = key_right(rows, x, box.x + box.width, measure, style, rules)
    lines = key_lines(rows, x, right, measure, style, rules, chart)
    line, side = line_height(style, "label"), style["swatch"] * base
    pitches = [len(name) * line + rules["key_row_gap"] * base for name in lines]
    top, primitives = max(box.y, cy - sum(pitches) / 2), []
    for (depth, segment), name, pitch in zip(rows, lines, pitches, strict=True):
        centre, left = top + (line + rules["key_row_gap"] * base) / 2, x + depth * rules["key_indent"] * base
        baseline = baseline_for(centre, style, "label")
        primitives += [square(left, centre - side / 2, side, segment["color"])]
        primitives += [text(left + side + style["swatch_text"] * base, baseline_for(centre + index * line, style,
                                                                                   "label"), content, "label",
                            neutral["ink"]) for index, content in enumerate(name)]
        primitives.append(text(right, baseline, segment["share_text"], "label", neutral["muted"], "right"))
        top += pitch
    return primitives


def inside_sector(point_xy: list[float], centre: tuple[float, float], radii: tuple[float, float],
                  span: tuple[float, float], pad: float) -> bool:
    dx, dy = point_xy[0] - centre[0], centre[1] - point_xy[1]
    radius = math.hypot(dx, dy)
    if not radii[0] + pad <= radius <= radii[1] - pad:
        return False
    angle_pad = math.degrees(pad / radius)
    offset = (span[0] - angle_pad - math.degrees(math.atan2(dy, dx))) % 360
    return offset <= span[0] - span[1] - 2 * angle_pad


def text_fits(x: float, y: float, width: float, height: float, centre: tuple[float, float],
              radii: tuple[float, float], span: tuple[float, float], pad: float) -> bool:
    """Points around the text's box (corners and edges) all inside the padded ring sector."""
    steps = [index / 4 for index in range(5)]
    left, top = x - width / 2, y - height / 2
    outline = [[left + width * step, top + height * edge] for step in steps for edge in (0, 1)] + [
        [left + width * edge, top + height * step] for step in steps for edge in (0, 1)]
    return all(inside_sector(item, centre, radii, span, pad) for item in outline)


def ring_label(segment: dict, span: tuple[float, float], radii: tuple[float, float], cx: float, cy: float,
               measure: Measure, style: dict, rules: dict) -> list[dict]:
    if segment["share"] < rules["ring_min_share"]:
        return []
    x, y = point(cx, cy, (radii[0] + radii[1]) / 2, (span[0] + span[1]) / 2)
    height, pad = style["cap_height"] * style["sizes"]["label"], rules["ring_label_pad"] * style["base"]
    candidates = [f"{segment['name']} {segment['share_text']}", segment["share_text"]]
    fitting = [content for content in candidates
               if text_fits(x, y, measure(content, "label"), height, (cx, cy), radii, span, pad)]
    if not fitting:
        return []
    neutral = style["neutral"]
    color = neutral["ink"] if contrast(segment["color"], neutral["ink"]) >= contrast(
        segment["color"], neutral["surface"]) else neutral["surface"]
    return [text(x, baseline_for(y, style, "label"), fitting[0], "label", color, "center")]


def ring_labels(rings: list[list[dict]], radii: list[tuple[float, float]], cx: float, cy: float,
                measure: Measure, style: dict, rules: dict) -> list[dict]:
    primitives = []
    for ring, ring_radius in zip(rings, radii, strict=True):
        for segment, span in zip(ring, ring_spans(ring), strict=True):
            primitives += ring_label(segment, span, ring_radius, cx, cy, measure, style, rules)
    return primitives


def ring_place(spec: dict, mode: str, box: Box, measure: Measure, style: dict) -> tuple[float, float]:
    """The ring's radius and centre x beside the labels of `mode`."""
    rules = load_tokens()["donut"]
    if mode == "outside":
        side = outside_width(spec["rings"][0], measure, style, rules)
        return (max(min(box.height / 2, (box.width - 2 * side) / 2), rules["min_radius"] * style["base"]),
                box.x + box.width / 2)
    if mode == "key":
        radius = min(box.height / 2, box.width * rules["key_share"] / 2)
        return radius, box.x + radius
    return min(box.height, box.width) / 2, box.x + box.width / 2


def donut_drawing(spec: dict, box: Box, measure: Measure, style: dict) -> list[dict]:
    """All shapes and texts of one donut inside `box` (pt from the figure's top-left corner). A donut whose `labels`
    were not chosen (`free`) takes the key where leaders outside would tangle."""
    rules, rings, base, mode = load_tokens()["donut"], spec["rings"], style["base"], spec["labels"]
    hole, cy = rules["hole"] if len(rings) == 1 else rules["hole_nested"], box.y + box.height / 2
    radius, cx = ring_place(spec, mode, box, measure, style)
    if mode == "outside":
        lines = outside_lines(rings[0], box, radius, measure, style, rules, "donut")
        leaders = placed_leaders(rings[0], cx, cy, radius, box, style, rules, lines=lines)
        if spec.get("free") and tangled(leaders, radius, style, rules):
            mode = "key"
            radius, cx = ring_place(spec, mode, box, measure, style)
    radii = ring_radii(len(rings), radius, hole, rules["gap_pt"])
    primitives = segment_shapes(rings, cx, cy, radii, rules)
    if mode == "outside":
        primitives += outside_labels(rings[0], cx, cy, radius, box, measure, style, rules, lines=lines)
    elif mode == "key":
        primitives += hierarchical_key(rings, cx + radius + rules["key_gap"] * base, box, cy, measure, style, rules)
    else:
        primitives += ring_labels(rings, radii, cx, cy, measure, style, rules)
    label = spec["total_label"]
    lines = total_lines(label, radii[0][0], measure, style) if spec["total"] is not None and label else None
    return primitives + centre_total(spec["total"], label, cx, cy, style, lines)
