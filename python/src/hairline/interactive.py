"""Interactive HTML: the static SVG plus targets for tooltips and series highlighting, drawn
by a script shared with the R package. Targets are in pt from the figure's top-left corner."""

from __future__ import annotations

import base64
import json
import math
import re
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex
from matplotlib.container import BarContainer

from hairline.fonts import face_weight
from hairline.layout.axes_style import x_values
from hairline.marks import FIXED_WIDTH_IDS, SECONDARY_ID, STATIC_ID
from hairline.numbers import (
    auto_digits,
    format_number,
    format_percent,
    locale_symbols,
    part_text,
    places_showing,
    snap_noise,
    word,
)
from hairline.settings import role_size
from hairline.ticks import are_years
from hairline.tokens import load_tokens

if TYPE_CHECKING:
    from hairline.figure import HairlineFigure



def number_texts(values, percent: bool, digits: int | None = None, locale: str | None = None) -> list[str]:
    """Values formatted with `digits` decimals, or the shared digits rule (percentages for share axes), in
    `locale` (the figure's own, so a later change of the session's settings does not reach it)."""
    array = np.asarray(values, dtype=float)
    if percent:
        digits = auto_digits(array * 100, coarse=True) if digits is None else digits
        write = lambda value: format_percent(snap_noise(value), digits, locale)  # noqa: E731
    else:
        digits = auto_digits(array) if digits is None else digits
        write = lambda value: format_number(snap_noise(value), digits, locale)  # noqa: E731
    # Each distinct value is written once: steps, counts and repeated measures repeat their values.
    written: dict[float, str] = {}
    return [written[value] if value in written else written.setdefault(value, write(value))
            for value in array.tolist()]


def axis_number_texts(figure: HairlineFigure, index: int, which: str, values) -> list[str]:
    """Values on panel `index`'s axis `which`, as that axis labels them (percent or number), in the reader's decimals
    for it, else the chart's own, else those the shared rule gives."""
    percent = (index, which) in figure.percent_axes
    digits = figure.axis_digits.get((index, which), figure.chart_digits.get((index, which, percent)))
    return number_texts(values, percent, digits, figure.settings.locale)


def bar_texts(figure: HairlineFigure, index: int, axis: str, values) -> list[str]:
    """The bars' values as their labels write them, a small one with the decimals that show it. Percentages keep the
    finer decimals of the shared rule, but never read 0% or 100% for a part that is neither."""
    percent, locale = (index, axis) in figure.percent_axes, figure.settings.locale
    digits = figure.chart_digits.get((index, axis, percent))
    if digits is None or (index, axis) in figure.axis_digits:
        return axis_number_texts(figure, index, axis, values)
    if percent:
        digits = max(digits, auto_digits(np.asarray(values, dtype=float) * 100, coarse=True))
        return [part_text(float(value), digits, locale) for value in values]
    return [number_texts([value], False, places_showing(value, digits), locale)[0] for value in values]


def is_date_axis(axis) -> bool:
    converter = axis.get_converter() if hasattr(axis, "get_converter") else axis.converter
    return converter is not None and type(converter).__module__ == "matplotlib.dates"


def date_texts(values, zone) -> list[str]:
    """ISO dates in the data's own time zone (matplotlib keeps it as the axis units), with the clock time when any
    point has one (and its seconds when any has those), so hourly or second-apart points stay apart. Times are
    rounded to the second first: matplotlib's day numbers leave microsecond noise."""
    import datetime

    import matplotlib.dates as dates
    zone = zone if isinstance(zone, datetime.tzinfo) else None
    moments = [(dates.num2date(float(value), tz=zone) + datetime.timedelta(microseconds=500_000)).replace(microsecond=0)
               for value in values]
    seconds = any(moment.second for moment in moments)
    timed = seconds or any((moment.hour, moment.minute) != (0, 0) for moment in moments)
    day = locale_symbols(None)["date_format"]
    shape = f"{day} %H:%M:%S" if seconds else f"{day} %H:%M" if timed else day
    return [moment.strftime(shape) for moment in moments]


def x_texts(figure: HairlineFigure, index: int, ax, values) -> list[str]:
    """X values as text: ISO dates on a date axis, category names on a category axis, else numbers."""
    categories = figure.category_axes.get((index, "x"))
    if index in figure.time_hours:
        return [clock_text(value) for value in values]
    if categories:
        return [categories[int(round(value))] if 0 <= round(value) < len(categories) else "" for value in values]
    if is_date_axis(ax.xaxis):
        return date_texts(values, ax.xaxis.get_units())
    if (index, "x") not in figure.percent_axes and are_years(x_values(ax)):
        return [str(round(value)) for value in values]
    return axis_number_texts(figure, index, "x", values)


def download_numbers(values, percent: bool = False) -> list[str]:
    """Values for the data download, which a program reads: unrounded (12 digits), with a plain minus and point and
    no thousands separator; percentages on a share axis, whose column says so."""
    return [f"{(value * 100 if percent else value) + 0.0:.12g}" for value in np.asarray(values, dtype=float).tolist()]


def x_numbers(figure: HairlineFigure, index: int, ax, values) -> list[str]:
    """X values for the data download; empty where the tip's text (a category, a date, a time of day) is written."""
    if figure.category_axes.get((index, "x")) or index in figure.time_hours or is_date_axis(ax.xaxis):
        return [""] * len(values)
    return download_numbers(values, (index, "x") in figure.percent_axes)


def pair_separator(figure: HairlineFigure) -> str:
    """What joins two values in a tooltip: a comma, or a semicolon where the comma is the decimal mark (de)."""
    return locale_symbols(figure.settings.locale)["pair_separator"]


def clock_text(hours: float) -> str:
    """Hours since midnight as a time of day: 7.25 is '07:15', 25.5 is '01:30'."""
    minutes = int(round(float(hours) * 60)) % 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def hover_targets(figure: HairlineFigure, to_pt) -> list[dict]:
    """The boxes charts registered with HairlineFigure.hover(): lanes cells, swimlane bars."""
    found = []
    for mark in figure.hover_marks:
        ax = figure.axes[mark["index"]]
        x0, y0, x1, y1 = mark["box"]
        corner, opposite = to_pt(ax, (x0, y1)), to_pt(ax, (x1, y0))
        left, top = min(corner[0], opposite[0]), min(corner[1], opposite[1])
        rect = [left, top, abs(opposite[0] - corner[0]), abs(opposite[1] - corner[1])]
        found.append({"name": mark["name"], "color": mark["color"], "marks": [{"rect": rect}],
                      "tips": [{"at": [left + rect[2] / 2, top], "text": mark["text"]}]})
    return found


MARK_STYLE = ("alpha", "width", "r", "color", "edge", "edge_width", "hit")


def registered_mark(mark: dict, ax, to_pt) -> dict:
    """A mark registered with HairlineFigure.target(), from the panel's data to pt; sizes and colours as given."""
    found = {key: mark[key] for key in MARK_STYLE if key in mark}
    if "rect" in mark:
        x0, y0, x1, y1 = mark["rect"]
        corner, opposite = to_pt(ax, (x0, y1)), to_pt(ax, (x1, y0))
        found["rect"] = [min(corner[0], opposite[0]), min(corner[1], opposite[1]), abs(opposite[0] - corner[0]),
                         abs(opposite[1] - corner[1])]
    for kind in ("polygon", "line"):
        if kind in mark:
            found[kind] = [to_pt(ax, point) for point in mark[kind]]
    for kind in ("dot", "diamond"):
        if kind in mark:
            found[kind] = to_pt(ax, mark[kind])
    return found


def registered_tips(figure: HairlineFigure, mark: dict, ax, to_pt) -> list[dict]:
    """Tips as given, and values written as their axis labels them, after the series name ("Group: 12.3")."""
    tips = mark["tips"]
    texts: dict[int, str] = {}
    for axis in ("x", "y"):
        valued = [index for index, tip in enumerate(tips) if "value" in tip and tip.get("axis", "y") == axis]
        written = axis_number_texts(figure, mark["index"], axis, [tips[index]["value"] for index in valued])
        texts.update({index: tip_text(mark["name"], value) for index, value in zip(valued, written, strict=True)})
    return [{"at": to_pt(ax, tip["at"]), "text": texts.get(index, tip.get("text", ""))}
            for index, tip in enumerate(tips)]


def registered_targets(figure: HairlineFigure, to_pt) -> list[dict]:
    """The series charts registered with HairlineFigure.target(): raincloud groups, ridges, study overview rows."""
    found = []
    for mark in figure.targets:
        ax = figure.axes[mark["index"]]
        found.append({"name": mark["name"], "color": mark["color"],
                      "marks": [registered_mark(item, ax, to_pt) for item in mark["marks"]],
                      "tips": registered_tips(figure, mark, ax, to_pt)})
    return found


def tip_text(name: str, values: str) -> str:
    """'Series: x, y', or the values alone for a figure without a series name or title."""
    return f"{name}: {values}" if name else values


def series_name(label: str, figure: HairlineFigure, index: int) -> str:
    if label and not label.startswith("_"):
        return label
    header = figure.headers.get(index)
    # A header that names the fit's numbers ("Linear fit") does not name the points drawn under it.
    named = header is not None and header.name != word("linear_fit", figure.settings.locale)
    return header.name if named else figure.title


def steps(xy: np.ndarray) -> np.ndarray:
    """A steps-post path: horizontal to the next x, then vertical."""
    if len(xy) < 2:
        return xy
    # Each later point after a corner at its own x and the previous y, built at once.
    points = np.empty((2 * len(xy) - 1, 2))
    points[0] = xy[0]
    points[1::2, 0], points[1::2, 1] = xy[1:, 0], xy[:-1, 1]
    points[2::2] = xy[1:]
    return points


def finite_runs(xy: np.ndarray) -> list[np.ndarray]:
    """The stretches of a line between missing values, where matplotlib breaks it; missing points get no tip."""
    finite = np.flatnonzero(np.isfinite(xy).all(axis=1))
    if not len(finite):
        return []
    return [xy[run] for run in np.split(finite, np.flatnonzero(np.diff(finite) > 1) + 1)]


def line_targets(figure: HairlineFigure, index: int, ax, to_pt) -> list[dict]:
    found = []
    for line in ax.lines:
        if line.get_gid() in FIXED_WIDTH_IDS or line.get_gid() in (SECONDARY_ID, STATIC_ID):
            continue
        if line.get_linestyle() in ("None", "none", "", " "):
            continue
        xy = np.asarray(line.get_xydata(), dtype=float)
        runs = finite_runs(xy)
        if not runs:
            continue
        xy = np.concatenate(runs)
        paths = [steps(run) if line.get_drawstyle() == "steps-post" else run for run in runs]
        name = series_name(line.get_label(), figure, index)
        tips = point_tips(figure, index, ax, to_pt, xy, name)
        found.append({"name": name, "color": to_hex(line.get_color()),
                      "marks": [{"line": to_pt(ax, path), "width": line.get_linewidth()} for path in paths],
                      "columns": value_columns(figure, "points", index), "tips": tips})
    return found


def point_tips(figure: HairlineFigure, index: int, ax, to_pt, xy: np.ndarray, name: str) -> list[dict]:
    """A tip per point: its text, its two values as written, and as the data download writes them."""
    xs, ys = x_texts(figure, index, ax, xy[:, 0]), axis_number_texts(figure, index, "y", xy[:, 1])
    raw_xs = x_numbers(figure, index, ax, xy[:, 0])
    raw_ys = download_numbers(xy[:, 1], (index, "y") in figure.percent_axes)
    return [{"at": at, "text": tip_text(name, f"{x}{pair_separator(figure)}{y}"), "values": [x, y],
             "raw": [raw_x, raw_y]}
            for at, x, y, raw_x, raw_y in zip(to_pt(ax, xy), xs, ys, raw_xs, raw_ys, strict=True)]


def point_targets(figure: HairlineFigure, index: int, ax, to_pt) -> list[dict]:
    found = []
    for collection in ax.collections:
        offsets = np.asarray(collection.get_offsets(), dtype=float)
        offsets = offsets[np.isfinite(offsets).all(axis=1)] if offsets.ndim == 2 else offsets
        if not isinstance(collection, PathCollection) or collection.get_gid() == STATIC_ID or not len(offsets) \
                or not len(collection.get_facecolor()):
            continue
        name = series_name(collection.get_label(), figure, index)
        radius = float(np.sqrt(collection.get_sizes()[0]) / 2) if len(collection.get_sizes()) else 2.0
        found.append({"name": name, "color": to_hex(collection.get_facecolor()[0]),
                      "marks": [{"dot": at, "r": radius} for at in to_pt(ax, offsets)],
                      "columns": value_columns(figure, "points", index),
                      "tips": point_tips(figure, index, ax, to_pt, offsets, name)})
    return found


def bar_targets(figure: HairlineFigure, index: int, ax, to_pt) -> list[dict]:
    found = []
    for container in ax.containers:
        if not isinstance(container, BarContainer):
            continue
        horizontal = getattr(container, "orientation", "vertical") == "horizontal"
        name = series_name(container.get_label(), figure, index)
        marks, tips, values = [], [], []
        # A missing bar (all its values missing) is not drawn and gets no tooltip.
        patches = [patch for patch in container.patches
                   if math.isfinite(patch.get_width() if horizontal else patch.get_height())]
        for patch in patches:
            low, high = to_pt(ax, (patch.get_x(), patch.get_y() + patch.get_height())), to_pt(
                ax, (patch.get_x() + patch.get_width(), patch.get_y()))
            # A negative bar runs the other way; the target is the same box with its corners in order.
            left, top = min(low[0], high[0]), min(low[1], high[1])
            marks.append({"rect": [left, top, abs(high[0] - low[0]), abs(high[1] - low[1])]})
            values.append(patch.get_width() if horizontal else patch.get_height())
        axis = "x" if horizontal else "y"
        texts = bar_texts(figure, index, axis, values)
        centres = [patch.get_y() + patch.get_height() / 2 if horizontal else patch.get_x() + patch.get_width() / 2
                   for patch in patches]
        labels = category_texts(figure, index, "y" if horizontal else "x", centres)
        raw = download_numbers(values, (index, axis) in figure.percent_axes)
        for mark, label, value, number in zip(marks, labels, texts, raw, strict=True):
            x, y, width, height = mark["rect"]
            tips.append({"at": [x + width / 2, y], "text": tip_text(name, f"{label}{pair_separator(figure)}{value}"),
                         "values": [label, value], "raw": ["", number]})
        found.append({"name": name, "color": to_hex(patches[0].get_facecolor()) if marks else "#000000",
                      "columns": value_columns(figure, "bars_horizontal" if horizontal else "bars", index),
                      "marks": marks, "tips": tips})
    return found


def value_columns(figure: HairlineFigure, kind: str, index: int) -> list[str]:
    """The names of a tip's two values in the data download: the axis titles, x before y for points and lines,
    the category before the value for bars (on the vertical axis when they lie down); without a title, "x" for
    points' first value and the locale's words for a category and a value. A share's column says "(%)"."""
    locale = figure.settings.locale
    across, up = figure.x_title_text, figure.y_title_text
    if kind == "points":
        return [percent_column(across or "x", (index, "x") in figure.percent_axes),
                percent_column(up or word("csv_value", locale), (index, "y") in figure.percent_axes)]
    category, value, axis = (up, across, "x") if kind == "bars_horizontal" else (across, up, "y")
    return [category or word("csv_category", locale),
            percent_column(value or word("csv_value", locale), (index, axis) in figure.percent_axes)]


def percent_column(name: str, percent: bool) -> str:
    return f"{name} (%)" if percent and "%" not in name else name


def csv_options(figure: HairlineFigure) -> dict:
    """What the page needs to write the data download: its column words and button text in the figure's locale,
    the decimal mark, the separator (a semicolon where the comma is the decimal mark, as spreadsheets there expect)
    and the file's name, from the title."""
    locale = figure.settings.locale
    return {"series": word("csv_series", locale), "value": word("csv_value", locale),
            "download": word("csv_download", locale), "file": csv_file(figure.title),
            "decimal": locale_symbols(locale)["decimal"],
            "separator": ";" if locale_symbols(locale)["decimal"] == "," else ","}


UNSAFE_FILE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
FILE_LENGTH = 80


def csv_file(title: str | None) -> str:
    """'Admissions by sex.csv': the title without the characters a file name cannot hold, at most 80 of them;
    'data.csv' without a title."""
    name = UNSAFE_FILE.sub("-", title or "").strip(" .-")[:FILE_LENGTH].strip(" .-")
    return f"{name or 'data'}.csv"


def category_texts(figure: HairlineFigure, index: int, axis: str, positions) -> list[str]:
    labels = figure.category_axes.get((index, axis)) or []
    return [labels[int(round(value))] if 0 <= round(value) < len(labels) else "" for value in positions]


def drawn_targets(figure: HairlineFigure) -> list[dict]:
    """Drawn charts mark their shapes with `series` (and one `tip` per series) while drawing."""
    found: dict[str, dict] = {}
    for shape in figure.shapes:
        if "series" not in shape:
            continue
        entry = found.setdefault(shape["series"], {"name": shape["series"], "color": shape.get("fill") or
                                                   shape.get("color"), "marks": [], "tips": []})
        # A shape that is only hovered (a PRISMA box under its text) is not drawn over the veil.
        hit = {"hit": True} if shape.get("hover_only") else {}
        if shape["kind"] == "polygon":
            entry["marks"].append({"polygon": shape["points"], "alpha": shape.get("alpha", 1.0), **hit})
        elif shape["kind"] == "line":
            entry["marks"].append({"line": shape["points"], "width": shape["width"], **hit})
        if "tip" in shape:
            entry["tips"].append({"at": shape["tip_at"], "text": shape["tip"]})
    return list(found.values())


def merged(series: list[dict]) -> list[dict]:
    """One entry per name: a group's line, points and bars highlight together."""
    by_name: dict[str, dict] = {}
    for entry in series:
        if entry["name"] in by_name:
            by_name[entry["name"]]["marks"] += entry["marks"]
            by_name[entry["name"]]["tips"] += entry["tips"]
        else:
            by_name[entry["name"]] = entry
    return list(by_name.values())


def legend_targets(figure: HairlineFigure) -> list[dict]:
    centers = figure.report.get("legend_row_centers", []) if figure.report else []
    line = role_size(figure.settings, "label") * (1 + load_tokens()["type"]["line_gap"])
    return [{"name": entry.item.label, "box": [entry.x, centers[entry.row] - line / 2, entry.right - entry.x, line]}
            for entry in figure.legend_placed if entry.row < len(centers)]


def rounded(value, digits: int = 2):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, (list, tuple)):
        return [rounded(item, digits) for item in value]
    if isinstance(value, dict):
        return {key: rounded(item, digits) for key, item in value.items()}
    return value


# Decimals of a scene's cube coordinates: finer than the targets' pt, so the turned surface starts where the static
# one is drawn (a hundredth of the cube's width would be a point or two on the page).
SCENE_DIGITS = 5


def scene_targets(figure: HairlineFigure) -> list[dict]:
    """Each surface's scene, its tooltip texts and the limits of turning it, for the script to draw it again from
    the reader's angle (charts/surface_geometry.py)."""
    from hairline.charts.surface_geometry import surface_scene
    from hairline.drawing import drawing_style, measure_for
    rules = load_tokens()["surface"]
    turning = {key: rules[key] for key in ("elevation_limits", "turn_step", "tilt_step", "drag_degrees_per_pt")}
    style, measure = drawing_style(figure.settings), measure_for(figure.settings)
    hint = word("turn_hint", figure.settings.locale)
    found = []
    for index, spec in sorted(figure.scenes.items()):
        scene = surface_scene(spec, measure, style)
        found.append(rounded({"panel": index, **scene, "tips": spec["tips"], "turning": turning, "hint": hint,
                              **pair_targets(figure.plot_boxes[index], spec, scene, measure, style)}, SCENE_DIGITS))
    return found


def pair_targets(box, spec: dict, scene: dict, measure, style: dict) -> dict:
    """For a surface with its heatmap beside it: the surface's own box, and the heatmap's box and cells as
    [x, y, width, height, column, row] in pt, so the script marks one grid point in both."""
    if "flat" not in spec:
        return {}
    from hairline.charts.heatmap_geometry import heatmap_scene
    from hairline.charts.surface_geometry import pair_layout
    layout = pair_layout(scene, heatmap_scene(spec["flat"], measure, style), box)

    def corners(found) -> list[float]:
        return [found.x, found.y, found.width, found.height]
    return {"box": corners(layout["box"]), "flat": {"box": corners(layout["flat_box"]), "cells": layout["cells"]}}


def figure_targets(figure: HairlineFigure) -> dict:
    """Everything the shared script needs: size, style, plot boxes, series with marks and tips, legend boxes."""
    fig = figure.figure
    fig.canvas.draw()
    width, height = (float(value) * 72 for value in fig.get_size_inches())
    scale = 72 / fig.dpi

    def to_pt(ax, point):
        """A point in data units to pt from the top-left corner; an (n, 2) array of them to a list of points, in
        one transform."""
        if np.ndim(point) == 2:
            found = ax.transData.transform(np.asarray(point, dtype=float))
            return [[x * scale, height - y * scale] for x, y in found.tolist()]
        x, y = ax.transData.transform(point)
        return [float(x) * scale, height - float(y) * scale]
    series: list[dict] = []
    for index, ax in enumerate(figure.axes):
        if index not in figure.drawings:
            series += line_targets(figure, index, ax, to_pt) + point_targets(figure, index, ax, to_pt)
            series += bar_targets(figure, index, ax, to_pt)
    series += drawn_targets(figure) + hover_targets(figure, to_pt) + registered_targets(figure, to_pt)
    neutral, rules = figure.settings.neutral, load_tokens()["interactive"]
    style = {"ink": neutral["ink"], "surface": neutral["surface"], "axis": neutral["axis"],
             "font": figure.settings.font, "size": role_size(figure.settings, "label"), "veil": rules["veil"],
             "hit": rules["hit_pt"]}
    targets = rounded({"version": 1, "width": width, "height": height, "style": style, "csv": csv_options(figure),
                       "panels": [[box.x, box.y, box.width, box.height] for box in figure.plot_boxes],
                       "series": merged(series), "legend": legend_targets(figure)})
    return {**targets, "scenes": scene_targets(figure)} if figure.scenes else targets


def asset(name: str) -> str:
    return (resources.files("hairline") / "data" / "interactive" / name).read_text(encoding="utf-8")


FACE_WEIGHTS = (400, 500, 600)
FONT_FORMATS = {".ttf": ("font/ttf", "truetype"), ".otf": ("font/otf", "opentype")}


def bundled_font_files() -> list[tuple[list[int], str, bytes]]:
    weights = {"Regular": 400, "Medium": 500, "SemiBold": 600}
    folder = resources.files("hairline") / "data" / "fonts"
    return [([weights[file.split("-")[1].split(".")[0]]], ".ttf", (folder / file).read_bytes())
            for file in load_tokens()["interactive"]["fonts"]]


def installed_font_files(family: str) -> list[tuple[list[int], str, bytes]]:
    """The files matplotlib draws `family` with, per weight of the faces it has (one file may serve several); a
    collection (.ttc) cannot be embedded and is left to the reader's installed fonts."""
    from matplotlib.font_manager import FontProperties, findfont
    weights: dict[Path, list[int]] = {}
    for weight in sorted({face_weight(family, weight) for weight in FACE_WEIGHTS}):
        try:
            path = Path(findfont(FontProperties(family=family, weight=weight), fallback_to_default=False))
        except ValueError:
            continue
        if path.suffix.lower() in FONT_FORMATS:
            weights.setdefault(path, []).append(weight)
    return [(found, path.suffix.lower(), path.read_bytes()) for path, found in weights.items()]


def font_faces(family: str) -> str:
    """The figure's font as data URIs under its own name, so the page renders with the font the layout was
    measured with: the bundled files for the bundled family, else the installed files of the requested one."""
    bundled = family == load_tokens()["font"]["family"]
    faces = []
    for weights, suffix, data in bundled_font_files() if bundled else installed_font_files(family):
        media, kind = FONT_FORMATS[suffix]
        weight = f"{min(weights)} {max(weights)}" if len(weights) > 1 else str(weights[0])
        faces.append(f"@font-face{{font-family:'{family}';font-weight:{weight};"
                     f"src:url(data:{media};base64,{base64.b64encode(data).decode()}) format('{kind}')}}")
    return "".join(faces)


def shared_assets(families: list[str], scenes: bool) -> str:
    """What every figure on a page shares: the fonts, the styles, the reading rules and (for a surface) the scene
    script. A figure carries them itself, or a page of several (a report) carries them once for all."""
    faces = "".join(font_faces(family) for family in dict.fromkeys(families))
    scene_script = f'<script>{asset("hairline-scene.js")}</script>' if scenes else ""
    return f'<style>{faces}{asset("hairline.css")}</style><script>{asset("hairline-reading.js")}</script>{scene_script}'


def view_html(svg: str, targets: dict, kind: str) -> str:
    """One layout of the figure: its SVG, the overlay the script draws on and the tooltip's box."""
    return (f'<div class="hairline-view hairline-{kind}"><div class="hairline-stage">{svg[svg.index("<svg"):]}'
            f'<svg class="hairline-overlay" viewBox="0 0 {targets["width"]} {targets["height"]}" '
            f'xmlns="http://www.w3.org/2000/svg"></svg><div class="hairline-tip"></div></div></div>')


def own_ids(svg: str) -> str:
    """The phone layout's SVG with ids of its own, so its clip paths are not looked up in the full layout's."""
    return re.sub(r"""(\bid=["']|url\(#|href=["']#)""", r"\1phone-", svg)


def figure_html(svg: str, targets: dict, family: str, alt: str = "", assets: bool = True,
                phone: tuple[str, dict] | None = None) -> str:
    """One <figure>: static SVG, overlay, tooltip box, targets and script, and with `phone` (its SVG and targets) the
    layout shown on a narrow screen. With `assets` it is self-contained (embeddable as is); without, the page gives
    `shared_assets()` once."""
    views = view_html(svg, targets, "full")
    if phone is not None:
        views += view_html(own_ids(phone[0]), phone[1], "phone")
    rules = load_tokens()["phone"]
    targets = {**targets, "narrow": {"below": rules["below_px"], "text": rules["least_text_px"]},
               **({} if phone is None else {"phone": phone[1]})}
    style = targets["style"]
    variables = f"--hl-ink:{style['ink']};--hl-surface:{style['surface']};--hl-axis:{style['axis']};" \
                f"--hl-font:'{style['font']}'"
    # "<" as \u003c: a label holding "</script" or "<!--<script" would otherwise end or swallow the script block.
    data = json.dumps(targets, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    label = alt.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    own = shared_assets([family], bool(targets.get("scenes"))) if assets else ""
    return (f'<figure class="hairline-figure" style="{variables}" aria-label="{label}">{own}{views}'
            f'<script type="application/json" class="hairline-targets">{data}</script>'
            f'<script>{asset("hairline.js")}</script></figure>')


# The widest a figure is drawn on its own page, in px: past it, a large screen would only blow the text up.
PAGE_WIDTH = 1120


def page(title: str, fragment: str, surface: str = "#ffffff", locale: str = "en") -> str:
    safe, below = title.replace("&", "&amp;").replace("<", "&lt;"), load_tokens()["phone"]["below_px"]
    return (f'<!doctype html>\n<html lang="{locale}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{safe}</title>'
            f'<style>body{{margin:0;padding:16px;background:{surface}}}'
            f'body>.hairline-figure{{max-width:{PAGE_WIDTH}px;margin:0 auto}}'
            f'@media(max-width:{below}px){{body{{padding:4px}}}}</style></head>'
            f'<body>{fragment}</body></html>\n')
