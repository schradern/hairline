"""Series colours and mark styles: light-slot treatment and point density."""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence

import matplotlib as mpl
from matplotlib.collections import PathCollection
from matplotlib.colors import is_color_like, to_hex

from hairline.color.space import hex_to_oklch, oklch_to_hex
from hairline.color.vision import contrast
from hairline.palettes import light_slots, palette
from hairline.settings import Settings, current_settings
from hairline.tokens import load_tokens


def series_colors(categories: Sequence[str], palette_name: str | Sequence[str] | None = None) -> dict[str, str]:
    """Map categories to palette slots in order; never repeats a colour."""
    colors = palette(palette_name, n=len(categories))
    return dict(zip(categories, colors, strict=True))


def surface_of(settings: Settings) -> str:
    return settings.neutral["surface"] if settings.background != "transparent" else "#ffffff"


def is_light(color: str, settings: Settings) -> bool:
    return light_slots([color], surface_of(settings)) == [1]


def point_fill(color: str, surface: str) -> str:
    """The colour itself, or a shade of its hue that reaches 3:1 against the surface: darker on a light
    surface, lighter on a dark one."""
    limit, step = load_tokens()["checks"]["contrast_light_slot"], load_tokens()["points"]["fill_lightness_step"]
    lightness, chroma, hue = hex_to_oklch(color)
    direction = -1 if hex_to_oklch(surface)[0] >= 0.5 else 1
    fill = color
    while contrast(fill, surface) < limit and 0 < lightness < 1:
        lightness = min(1.0, max(0.0, lightness + direction * step))
        fill = oklch_to_hex(lightness, chroma, hue)
    return fill


def lone_color(settings: Settings | None = None) -> str:
    """Colour of a lone series (a chart without groups): the accent, made readable on the surface, else slot 1."""
    settings = settings or current_settings()
    return point_fill(settings.accent, surface_of(settings)) if settings.accent else settings.palette[0]


def single_color(colors: Mapping[str, str] | str | None, chart: str) -> str:
    """The colour of a chart without groups: the one given as `colors`, else lone_color(). A mapping names groups, and
    there are none to take its colours, so that is said."""
    if colors is None:
        return lone_color()
    if isinstance(colors, str):
        if not is_color_like(colors):
            raise ValueError(f"hairline: {chart}: colors gives {colors!r}, which is not a colour; use a hex code such "
                             "as '#0a6ddd' or a colour name")
        return to_hex(colors)
    warnings.warn(f"hairline: {chart}: colors names {', '.join(map(str, colors))}, but this chart has no groups, so "
                  "its one colour stays; give a single colour (colors=\"#0a6ddd\"), or by= to colour by group",
                  stacklevel=4)
    return lone_color()


def context_color(settings: Settings | None = None) -> str:
    """Grey for series that recede (highlight), lighter than ink on light surfaces, darker on dark ones."""
    settings = settings or current_settings()
    return load_tokens()["focus"]["context_dark" if settings.scheme == "dark" else "context"]


def point_step(count: int) -> tuple[float, float]:
    """Radius (times base size) and opacity for a layer of `count` points in one panel."""
    for step in load_tokens()["points"]["steps"]:
        if step["max"] is None or count <= step["max"]:
            return step["radius"], step["opacity"]
    raise ValueError("hairline: tokens points.steps needs a last step with max null")


def line_style(color: str, settings: Settings | None = None) -> dict[str, object]:
    """Line width for a series; light slots are drawn 1.3x heavier."""
    settings, lines = settings or current_settings(), load_tokens()["lines"]
    width = lines["data"] * settings.base_size
    return {"color": color, "linewidth": width * (lines["light_slot_line"] if is_light(color, settings) else 1)}


def point_style(color: str, settings: Settings | None = None, count: int = 1) -> dict[str, object]:
    """Marker style for a series of `count` points: no outline, light slots filled darker, size by density."""
    settings = settings or current_settings()
    radius, opacity = point_step(count)
    return {"color": point_fill(color, surface_of(settings)), "markersize": 2 * radius * settings.base_size,
            "markeredgewidth": 0, "alpha": opacity}


SECONDARY_ID = "hairline-secondary"
FIXED_ID = "hairline-fixed"
# Data artists that stay out of interactive HTML targets (fit lines, density outlines, jittered points).
STATIC_ID = "hairline-static"
# Structural lines (references, medians, brackets) keep their width on every panel.
FIXED_WIDTH_IDS = {"hairline-reference", "hairline-median", FIXED_ID}
MM_PER_PT = 25.4 / 72


def line_scale(width_pt: float) -> float:
    """Data lines thin out on narrower panels: the step for a plot box `width_pt` wide."""
    width_mm = width_pt * MM_PER_PT
    for step in load_tokens()["lines"]["panel_steps"]:
        if step["max_mm"] is None or width_mm <= step["max_mm"]:
            return step["scale"]
    raise ValueError("hairline: tokens lines.panel_steps needs a last step with max_mm null")


def scale_panel_lines(axes, boxes, bases: dict[int, float]) -> None:
    """Set every data line to its first width times its panel's step; repeat layouts start from that width."""
    for ax, box in zip(axes, boxes, strict=True):
        scale = line_scale(box.width)
        for line in ax.lines:
            if line.get_gid() not in FIXED_WIDTH_IDS:
                line.set_linewidth(bases.setdefault(id(line), line.get_linewidth()) * scale)


def treat_line(line, settings: Settings) -> None:
    if line.get_gid() == SECONDARY_ID or line.get_gid() in FIXED_WIDTH_IDS:
        return
    color = to_hex(line.get_color())
    if is_light(color, settings):
        line.set_linewidth(line.get_linewidth() * load_tokens()["lines"]["light_slot_line"])


def is_default_size(collection) -> bool:
    sizes = collection.get_sizes()
    return len(sizes) == 1 and abs(sizes[0] - mpl.rcParams["lines.markersize"] ** 2) < 1e-9


def fill_collection(collection, settings: Settings) -> None:
    """Light faces take their darker fill; collections coloured through a colour map keep theirs."""
    faces = collection.get_facecolor()
    if collection.get_array() is None and len(faces):
        surface = surface_of(settings)
        collection.set_facecolor([point_fill(to_hex(face), surface) for face in faces])


def size_collection(collection, settings: Settings) -> None:
    """No outline on filled points; size and opacity follow the count unless the plot set them."""
    faces = collection.get_facecolor()
    if not len(faces) or all(face[3] == 0 for face in faces):
        return
    collection.set_linewidth(0)
    radius, opacity = point_step(len(collection.get_offsets()))
    if is_default_size(collection):
        collection.set_sizes([(2 * radius * settings.base_size) ** 2])
    if collection.get_alpha() is None:
        collection.set_alpha(opacity)


def apply_light_slots(axes, settings: Settings, done: set[int], sized: set[int]) -> None:
    """Give light-slot lines and points their cue once, and size every point set by its count (as in R)."""
    for ax in axes:
        for line in ax.lines:
            if id(line) not in done:
                done.add(id(line))
                treat_line(line, settings)
        for collection in ax.collections:
            if not isinstance(collection, PathCollection):
                continue
            if id(collection) not in done:
                done.add(id(collection))
                fill_collection(collection, settings)
            if id(collection) not in sized:
                sized.add(id(collection))
                size_collection(collection, settings)
