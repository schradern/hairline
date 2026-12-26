"""apply_frame(): measure, compute the frame, then position axes and draw frame text."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from hairline.drawing import run_drawings, text_positions
from hairline.errors import HairlineLayoutError
from hairline.focus import apply_entity_colors, apply_highlight, focus_legend_items, place_reference_labels
from hairline.layout.axes_style import align_edge_labels, centre_y_labels, label_width, set_tick_visibility
from hairline.layout.bare import fitted_box
from hairline.layout.draw import add_text
from hairline.layout.frame import compute_frame, kept_height
from hairline.layout.geometry import FrameInput, FrameLayout, load_font_metrics
from hairline.layout.legend import TITLE, LegendItem, draw_legend, items_from_axes, pack_rows, ramp_key_items
from hairline.layout.measure import text_width, wrap
from hairline.layout.panels import ComposedHeader, PanelHeader, compose_header
from hairline.layout.styles import header_gaps, header_styles, role_style
from hairline.layout.table import draw_table, names_above, table_keys, table_label_width, table_lines
from hairline.layout.ticking import configure_all_ticks
from hairline.marks import apply_light_slots, line_scale, scale_panel_lines
from hairline.settings import role_size
from hairline.slots import more_slots_advice, slot_count
from hairline.tokens import load_tokens

if TYPE_CHECKING:
    from hairline.figure import HairlineFigure

HEIGHT_TOLERANCE_PT = 1e-6


@dataclass
class Measured:
    title: list[str]
    subtitle: list[str]
    caption: list[str]
    legend: list
    y_label_width: float
    column_label_widths: tuple[float, ...] = ()
    x_tick_rows: tuple[bool, ...] = ()


def grid_position(figure: HairlineFigure, index: int) -> tuple[int, int]:
    return divmod(index, figure.columns)


def shows_x_labels(figure: HairlineFigure, index: int) -> bool:
    if index in figure.bare_panels:
        return False
    return not figure.sharex or index + figure.columns >= len(figure.axes)


def shows_y_labels(figure: HairlineFigure, index: int) -> bool:
    if index in figure.bare_panels:
        return False
    return not figure.sharey or grid_position(figure, index)[1] == 0


def legend_row(figure: HairlineFigure) -> list[LegendItem]:
    """The chart's own items (given, or collected from the axes), then the reference lines and spans it does not
    already name: those join the row whether or not the chart sets one."""
    own = figure.legend_items if figure.legend_items is not None else (
        focus_legend_items(figure, items_from_axes(figure.axes)) if figure.collect_legend else [])
    named = {item.label for item in own}
    return [*own, *(item for item in figure.extra_legend_items if item.label not in named)]


def measure_texts(figure: HairlineFigure, width_pt: float, y_labels: list[list[str]]) -> Measured:
    settings, margin = figure.settings, load_tokens()["spacing"]["margin"] * figure.settings.base_size
    usable = width_pt - 2 * margin

    def wrapped(text: str | None, role: str) -> list[str]:
        style = role_style(settings, role)
        return wrap(text, style["family"], style["size"], style["weight"], usable) if text else []
    legend = legend_row(figure)
    if figure.legend_heading and legend:
        legend = [LegendItem(TITLE, "#000000", figure.legend_heading), *legend]
    figure.table_keys = table_keys(figure.table_spec, legend)
    figure.table_names_above = names_above(figure, width_pt)
    widths = column_widths(figure, y_labels)
    return Measured(wrapped(figure.title, "title"), wrapped(figure.subtitle, "subtitle"),
                    wrapped(figure.caption, "caption"), legend, widths[0], tuple(widths), x_tick_rows(figure))


def block_style(figure: HairlineFigure, color: str | None = None) -> dict:
    """Row-block names: the label size at the key weight, in the block's colour."""
    return role_style(figure.settings, "label", load_tokens()["type"]["key_weight"], color)


def block_width(figure: HairlineFigure, index: int) -> float:
    """Room left of a panel's y labels for its row-block names and the gap after them."""
    if index not in figure.blocks:
        return 0.0
    style = block_style(figure)
    names = max(text_width(name, style["family"], style["size"], style["weight"]) for name, _, _ in
                figure.blocks[index])
    return names + load_tokens()["lanes"]["label_gap"] * figure.settings.base_size


def side_pair_width(figure: HairlineFigure, label: str, value: str) -> float:
    """A key number's width: its label in the label style, then its value at the value weight."""
    plain = role_style(figure.settings, "label")
    strong = role_style(figure.settings, "label", load_tokens()["type"]["value_weight"])
    return text_width(f"{label} ", plain["family"], plain["size"], plain["weight"]) + \
        text_width(value, strong["family"], strong["size"], strong["weight"])


def side_rows(entries: list[tuple[float, str, str]]) -> dict[float, list[tuple[str, str]]]:
    """A numbers column's rows: the pairs at each position, in the order given (several measures per row)."""
    rows: dict[float, list[tuple[str, str]]] = {}
    for position, label, value in entries:
        rows.setdefault(position, []).append((label, value))
    return rows


def side_pair_widths(figure: HairlineFigure, entries: list[tuple[float, str, str]]) -> list[float]:
    """The width of each column of pairs, so the measures line up from row to row, as spread's numbers do."""
    rows = list(side_rows(entries).values())
    count = max((len(pairs) for pairs in rows), default=0)
    return [max((side_pair_width(figure, *pairs[index]) for pairs in rows if index < len(pairs)), default=0.0)
            for index in range(count)]


def side_block_width(figure: HairlineFigure, entries: list[tuple[float, str, str]]) -> float:
    widths = side_pair_widths(figure, entries)
    pair_gap = load_tokens()["spacing"]["stats_pair"] * figure.settings.base_size
    return sum(widths) + pair_gap * max(len(widths) - 1, 0)


def side_widths(figure: HairlineFigure) -> tuple[float, ...]:
    """Room right of each column's panels for their numbers column and the gap before it."""
    widths = [0.0] * figure.columns
    gap = load_tokens()["spacing"]["y_labels_plot"] * figure.settings.base_size
    for index, entries in figure.side_numbers.items():
        column = grid_position(figure, index)[1]
        widths[column] = max(widths[column], side_block_width(figure, entries) + gap if entries else 0.0)
    return tuple(widths)


def side_number_texts(figure: HairlineFigure) -> list:
    """Each numbers column beside its panel, the label faint and the value muted, as spread's key numbers; several
    measures on a row in aligned columns."""
    artists, cap = [], load_font_metrics().cap_height
    neutral, base = figure.settings.neutral, figure.settings.base_size
    gap, pair_gap = load_tokens()["spacing"]["y_labels_plot"] * base, load_tokens()["spacing"]["stats_pair"] * base
    plain = role_style(figure.settings, "label", None, neutral["faint"])
    strong = role_style(figure.settings, "label", load_tokens()["type"]["value_weight"], neutral["muted"])
    for index, entries in sorted(figure.side_numbers.items()):
        box, (low, high) = figure.plot_boxes[index], figure.axes[index].get_ylim()
        widths = side_pair_widths(figure, entries)
        for position, pairs in side_rows(entries).items():
            baseline = box.y + (high - position) / (high - low) * box.height + plain["size"] * cap / 2
            x = box.x + box.width + gap
            for (label, value), width in zip(pairs, widths, strict=False):
                artists.append(add_text(figure.figure, x, baseline, f"{label} ", plain))
                artists.append(add_text(figure.figure, x + side_pair_width(figure, label, ""), baseline, value,
                                        strong))
                x += width + pair_gap
    return artists


def column_widths(figure: HairlineFigure, y_labels: list[list[str]]) -> list[float]:
    """Widest y tick label per column (and the row-block names before it), counting only panels that show their
    labels."""
    size, widths = role_size(figure.settings, "label"), [0.0] * figure.columns
    for index, labels in enumerate(y_labels):
        if shows_y_labels(figure, index):
            column = grid_position(figure, index)[1]
            widths[column] = max(widths[column], label_width(labels, figure.settings.font, size)
                                 + block_width(figure, index))
    widths[0] = max(widths[0], table_label_width(figure))
    return widths


def x_tick_rows(figure: HairlineFigure) -> tuple[bool, ...]:
    rows = math.ceil(len(figure.axes) / figure.columns)
    showing = {grid_position(figure, index)[0] for index in range(len(figure.axes)) if shows_x_labels(figure, index)}
    return tuple(row in showing for row in range(rows))


def first_column_has_axes(figure: HairlineFigure) -> bool:
    return any(index not in figure.bare_panels for index in range(0, len(figure.axes), figure.columns))


def frame_input(figure: HairlineFigure, measured: Measured, size: tuple[float, float], legend_rows: int,
                header_lines: tuple[int, ...]) -> FrameInput:
    settings = figure.settings
    sizes = {role: role_size(settings, role) for role in load_tokens()["type"]["roles"]}
    rows = math.ceil(len(figure.axes) / figure.columns)
    return FrameInput(width_pt=size[0], height_pt=size[1], base_size=settings.base_size, sizes=sizes,
                      title_lines=max(len(measured.title), 1), subtitle_lines=len(measured.subtitle),
                      legend_rows=legend_rows, caption_lines=len(measured.caption), panel_rows=rows,
                      panel_columns=figure.columns, panel_header_lines=header_lines,
                      y_title=figure.y_title_text is not None, x_title=figure.x_title_text is not None,
                      x_tick_labels=measured.x_tick_rows[-1], y_labels=first_column_has_axes(figure),
                      y_label_width_pt=measured.y_label_width, table_lines=table_lines(figure),
                      column_label_widths=measured.column_label_widths, x_tick_rows=measured.x_tick_rows,
                      x_title_rows=tuple(any(grid_position(figure, index)[0] == row and header.x_title
                                             for index, header in figure.headers.items()) for row in range(rows)),
                      row_weights=tuple(figure.row_heights), side_widths=side_widths(figure),
                      x_tick_extra_pt=x_tick_extra(figure, sizes["label"]))


def x_tick_extra(figure: HairlineFigure, size: float) -> float:
    """The height x labels of more than one line add under the plot: one line pitch (cap height, descender and
    the line gap) per line after the first (same rule in R)."""
    lines = max((label.count("\n") + 1 for (_, which), labels in figure.category_axes.items() if which == "x"
                 for label in labels), default=1)
    metrics, line_gap = load_font_metrics(), load_tokens()["type"]["line_gap"]
    return (lines - 1) * size * (metrics.cap_height + metrics.descender + line_gap)


def header_bounds(layout: FrameLayout, figure: HairlineFigure, index: int) -> tuple[float, float]:
    box = layout.panels[index]
    left = layout.left if grid_position(figure, index)[1] == 0 else box.x
    return left, box.x + box.width


def panel_headers(figure: HairlineFigure) -> dict[int, PanelHeader]:
    """Each panel's header; with `panel_letters`, a panel without one gets a header for its letter alone."""
    if not figure.panel_letters:
        return figure.headers
    return {index: figure.headers.get(index, PanelHeader("")) for index in range(len(figure.axes))}


def compose_headers(figure: HairlineFigure, layout: FrameLayout) -> dict[int, ComposedHeader]:
    styles, gaps, composed = header_styles(figure.settings), header_gaps(figure.settings), {}
    for index, header in panel_headers(figure).items():
        letter = chr(ord("A") + index) if figure.panel_letters else None
        left, right = header_bounds(layout, figure, index)
        composed[index] = compose_header(header, left, right, letter, styles, gaps)
    return composed


def lines_per_row(figure: HairlineFigure, composed: dict[int, ComposedHeader]) -> tuple[int, ...]:
    rows = math.ceil(len(figure.axes) / figure.columns)
    counts = [0] * rows
    for index, header in composed.items():
        row = grid_position(figure, index)[0]
        counts[row] = max(counts[row], header.lines)
    return tuple(counts)


def legend_style(figure: HairlineFigure) -> dict:
    return {**role_style(figure.settings, "label"), "base": figure.settings.base_size,
            "cap_height": load_font_metrics().cap_height}


def plan_layout(figure: HairlineFigure, measured: Measured, size: tuple[float, float]):
    spacing, margin = load_tokens()["spacing"], load_tokens()["spacing"]["margin"] * figure.settings.base_size
    placed = pack_rows(measured.legend, margin, size[0] - margin, legend_style(figure), spacing,
                       ramp_key_items(figure.ramp_key))
    legend_rows = max((entry.row for entry in placed), default=-1) + 1
    metrics = load_font_metrics()
    provisional = tuple(1 if any(grid_position(figure, i)[0] == row for i in panel_headers(figure)) else 0
                        for row in range(math.ceil(len(figure.axes) / figure.columns)))
    # The provisional pass only places the headers across; its height merely has to leave the panels room.
    spec = frame_input(figure, measured, size, legend_rows, provisional)
    layout = compute_frame(replace(spec, height_pt=kept_height(spec, metrics, least_plot_height(figure))), metrics)
    composed = compose_headers(figure, layout)
    spec = kept_plot_room(figure, frame_input(figure, measured, size, legend_rows, lines_per_row(figure, composed)),
                          metrics)
    layout = compute_frame(spec, metrics)
    return layout, placed, compose_headers(figure, layout), (spec.width_pt, spec.height_pt)


def keeps_plot_room(figure: HairlineFigure) -> bool:
    """Figures with axes keep their plot room; drawn panels have their own height (fitted to their content)."""
    return any(index not in figure.bare_panels for index in range(len(figure.axes)))


def least_plot_height(figure: HairlineFigure) -> float:
    """The least height in pt the axes panels keep together: the chart's own or `spacing.min_plot_height`, and
    never less than the y labels need to stand apart."""
    own = (figure.min_plot or load_tokens()["spacing"]["min_plot_height"]) * figure.settings.base_size
    return max(own, label_rows_height(figure))


def label_rows_height(figure: HairlineFigure) -> float:
    """The plot height at which no two y labels of a panel meet: each label's lines (cap height and descender,
    with the line gap between lines) and `ticks.label_rows_gap` between labels, at the closest pair of labels,
    for every row of panels (same rule in R)."""
    tokens, metrics = load_tokens(), load_font_metrics()
    gap, line_gap = tokens["ticks"]["label_rows_gap"], tokens["type"]["line_gap"]
    need = 0.0
    for index, ax in enumerate(figure.axes):
        shown = [label for label in ax.yaxis.get_ticklabels() if label.get_visible() and label.get_text().strip()]
        low, high = sorted(ax.get_ylim())
        places = sorted(float(label.get_position()[1]) for label in shown
                        if low - 1e-9 <= float(label.get_position()[1]) <= high + 1e-9)
        steps = [second - first for first, second in zip(places, places[1:], strict=False) if second > first]
        if index in figure.bare_panels or not steps or high <= low:
            continue
        lines = max(label.get_text().count("\n") + 1 for label in shown)
        size = shown[0].get_fontsize()
        pitch = size * (lines * (metrics.cap_height + metrics.descender) + (lines - 1) * line_gap + gap)
        need = max(need, pitch * (high - low) / min(steps))
    rows = math.ceil(len(figure.axes) / figure.columns)
    return need * rows


def kept_plot_room(figure: HairlineFigure, spec: FrameInput, metrics) -> FrameInput:
    """The frame for a figure grown, where needed, until its axes panels together keep the least plot height
    (`spacing.min_plot_height` x the base size, or the chart's own): a narrow figure whose title, legend, headers,
    axis or table would squeeze the plot gets taller instead. While fit_height() measures a drawn panel, the panel
    is grown only to the least panel height, so a frame that wraps to many lines (a narrow column) cannot squeeze it
    out before its content is measured; a height given for a drawn panel is kept, or refused when too short."""
    if keeps_plot_room(figure):
        least = least_plot_height(figure)
    elif figure.fitting:
        least = 0.0
    else:
        return spec
    height = kept_height(spec, metrics, least)
    if height <= spec.height_pt + HEIGHT_TOLERANCE_PT:
        return spec
    figure.figure.set_size_inches(spec.width_pt / 72, height / 72, forward=False)
    return replace(spec, height_pt=height)


def position_axes(figure: HairlineFigure, layout: FrameLayout, size: tuple[float, float]) -> None:
    settings = figure.settings
    y_pad = load_tokens()["spacing"]["y_labels_plot"] * settings.base_size
    x_pad = load_tokens()["spacing"]["x_tick_pad"] * role_size(settings, "label")
    metrics = load_font_metrics()
    lift = (metrics.ascender - metrics.cap_height) / 2 * role_size(settings, "label")
    figure.plot_boxes = []
    for index, ax in enumerate(figure.axes):
        box = fitted_box(layout.panels[index], figure.bare_panels.get(index))
        figure.plot_boxes.append(box)
        ax.set_position((box.x / size[0], 1 - (box.y + box.height) / size[1], box.width / size[0],
                         box.height / size[1]))
        if index in figure.bare_panels:
            ax.set_axis_off()
        else:
            set_tick_visibility(ax, shows_x_labels(figure, index), shows_y_labels(figure, index), y_pad, x_pad)
            align_edge_labels(ax)
            centre_y_labels(ax, lift)


def draw_lines(figure: HairlineFigure, x: float, baselines: list[float], lines: list[str], role: str) -> list:
    style = role_style(figure.settings, role)
    return [add_text(figure.figure, x, baseline, line, style) for baseline, line in zip(baselines, lines,
                                                                                         strict=True)]


def draw_headers(figure: HairlineFigure, layout: FrameLayout, composed: dict[int, ComposedHeader]) -> list:
    artists = []
    for index, header in composed.items():
        baselines = layout.panel_header_baselines[grid_position(figure, index)[0]]
        artists += [add_text(figure.figure, run.x, baselines[run.line], run.text, run.style) for run in header.runs]
    return artists


def draw_axis_titles(figure: HairlineFigure, layout: FrameLayout) -> list:
    artists, style = [], role_style(figure.settings, "label")
    if figure.y_title_text is not None:
        artists.append(add_text(figure.figure, layout.y_title_left, layout.y_title_baseline, figure.y_title_text,
                                style))
    if figure.x_title_text is not None:
        right = max(box.x + box.width for box in layout.panels[:len(figure.axes)])
        artists.append(add_text(figure.figure, right, layout.x_title_baseline, figure.x_title_text, style, "right"))
    for index, header in sorted(figure.headers.items()):
        if header.x_title:
            box = layout.panels[index]
            baseline = layout.x_title_row_baselines[grid_position(figure, index)[0]]
            artists.append(add_text(figure.figure, box.x + box.width, baseline, header.x_title, style, "right"))
    return artists


def block_texts(figure: HairlineFigure, layout: FrameLayout, measured: Measured) -> list:
    """Each row block's name at the left of its panel's label column, on the baseline of the block's first row."""
    from hairline.marks import point_fill, surface_of
    artists, cap = [], load_font_metrics().cap_height
    surface = surface_of(figure.settings)
    for index, blocks in sorted(figure.blocks.items()):
        box, ax = figure.plot_boxes[index], figure.axes[index]
        column = grid_position(figure, index)[1]
        left = layout.left if column == 0 else box.x - load_tokens()["spacing"]["y_labels_plot"] * \
            figure.settings.base_size - measured.column_label_widths[column]
        low, high = ax.get_ylim()
        position = sum(count for _, _, count in blocks) - 1
        for name, color, count in blocks:
            style = block_style(figure, point_fill(color, surface))
            centre = box.y + (high - position) / (high - low) * box.height
            artists.append(add_text(figure.figure, left, centre + style["size"] * cap / 2, name, style))
            position -= count
    return artists


def fit_inside_labels(figure: HairlineFigure) -> None:
    """Labels inside bars (swimlanes, stacked segments) show only where their bar holds them: along the bar (its
    length, less a pad either side) and across it (its thickness, when given). Same rule in R."""
    pad = 2 * load_tokens()["swimlanes"]["label_pad"] * figure.settings.base_size
    style, metrics = role_style(figure.settings, "label"), load_font_metrics()
    tall = style["size"] * (metrics.cap_height + metrics.descender)
    for index, artist, start, end, *across in figure.inside_labels:
        vertical, thickness = across if across else (False, None)
        box, ax = figure.plot_boxes[index], figure.axes[index]
        (low, high), (cross_low, cross_high) = (ax.get_ylim(), ax.get_xlim()) if vertical else \
            (ax.get_xlim(), ax.get_ylim())
        length, extent = (box.height, box.width) if vertical else (box.width, box.height)
        wide = text_width(artist.get_text(), style["family"], style["size"])
        along, size = (end - start) / abs(high - low) * length - pad, (tall if vertical else wide)
        fits = size <= along
        if thickness is not None:
            fits = fits and (wide if vertical else tall) <= thickness / abs(cross_high - cross_low) * extent
        artist.set_visible(fits)


def draw_frame(figure: HairlineFigure, layout: FrameLayout, measured: Measured, placed, composed) -> None:
    spacing, lines = load_tokens()["spacing"], dict(load_tokens()["lines"])
    scale = line_scale(figure.plot_boxes[0].width) if figure.plot_boxes else 1.0
    lines.update(data=lines["data"] * scale, secondary=lines["secondary"] * scale,
                 outline_color=figure.settings.neutral["axis"], surface=figure.settings.neutral["surface"])
    artists = draw_lines(figure, layout.left, layout.title_baselines, measured.title, "title")
    artists += draw_lines(figure, layout.left, layout.subtitle_baselines, measured.subtitle, "subtitle")
    artists += draw_lines(figure, layout.left, layout.caption_baselines, measured.caption, "caption")
    artists += draw_legend(figure.figure, placed, layout.legend_row_centers, legend_style(figure), spacing, lines)
    artists += draw_headers(figure, layout, composed) + draw_axis_titles(figure, layout)
    artists += draw_table(figure, layout, lines) + block_texts(figure, layout, measured) + side_number_texts(figure)
    figure.frame_artist.replace_children(run_drawings(figure) + artists)


def build_report(figure: HairlineFigure, layout: FrameLayout, measured: Measured, placed, composed) -> dict:
    data = layout.to_dict()
    data["panels"] = data["panels"][:len(figure.axes)]
    title_style = role_style(figure.settings, "title")
    data["title_line_rights"] = [layout.left + text_width(line, title_style["family"], title_style["size"],
                                                          title_style["weight"]) for line in measured.title]
    data["legend_item_rights"] = [entry.right for entry in placed]
    data["legend_labels"] = [entry.item.label for entry in placed]
    data["panel_header_lines"] = [composed[index].lines if index in composed else 0
                                  for index in range(len(figure.axes))]
    data["header_run_xs"] = [run.x for index in sorted(composed) for run in composed[index].runs]
    data["bare_panels"] = sorted(figure.bare_panels)
    data["drawing_texts"] = text_positions(figure)
    data["table_value_xs"] = list(figure.table_value_xs)
    data["plot_boxes"] = [[box.x, box.y, box.width, box.height] for box in figure.plot_boxes]
    data["panel_letters"] = [chr(ord("A") + index) for index in sorted(composed)] if figure.panel_letters else []
    return round_report(data)


def round_report(value):
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, list):
        return [round_report(item) for item in value]
    if isinstance(value, dict):
        return {key: round_report(item) for key, item in value.items()}
    return value


def check_categories(figure: HairlineFigure) -> None:
    """Refuse more labelled series than palette slots instead of letting matplotlib repeat colours. Series that
    each have a colour of their own (`colors=`, a ramp) repeat none, whatever the palette holds."""
    items, slots = items_from_axes(figure.axes), len(figure.settings.palette)
    count = len(items)
    if count > slots and len({item.color.lower() for item in items}) < count:
        label = figure.settings.palette_label
        raise HairlineLayoutError(f"hairline: {slot_count(label, slots)} but {count} categories were given; "
                                  f"{more_slots_advice(label)}")


def apply_frame(figure: HairlineFigure) -> dict[int, list[str]]:
    """Lay out the figure; return key-number labels dropped per panel."""
    check_categories(figure)
    size = tuple(value * 72 for value in figure.figure.get_size_inches())
    apply_entity_colors(figure)
    apply_highlight(figure)
    apply_light_slots(figure.axes, figure.settings, figure.light_slot_done, figure.point_done)
    measured = measure_texts(figure, size[0], configure_all_ticks(figure))
    layout, placed, composed, size = plan_layout(figure, measured, size)
    position_axes(figure, layout, size)
    scale_panel_lines(figure.axes, figure.plot_boxes, figure.line_widths)
    place_reference_labels(figure)
    fit_inside_labels(figure)
    draw_frame(figure, layout, measured, placed, composed)
    figure.report = build_report(figure, layout, measured, placed, composed)
    figure.legend_placed = list(placed)
    return {index: header.dropped for index, header in composed.items() if header.dropped}
