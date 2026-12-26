"""How the charts write their numbers: every number of a figure agrees with the others and with the data. The same
cases as r/tests/testthat/test-written-numbers.R."""

import numpy as np
import pandas as pd
import pytest

import hairline as hl
from hairline.charts.common import clip_caption
from hairline.charts.grid_values import inner_ticks, place_texts
from hairline.charts.heatmap_margins import margin_spec
from hairline.charts.spread import spread_spec
from hairline.charts.surface import height_ticks
from hairline.charts.table import table_spec
from hairline.interactive import figure_targets
from hairline.numbers import given_places, is_whole, part_text, settled, takes_halves
from hairline.ticks import nice_breaks


def tips(figure) -> list[str]:
    figure.figure.canvas.draw()
    return [tip["text"] for series in figure_targets(figure)["series"] for tip in series["tips"]]


def values_frame(values: dict[str, list[float]]) -> pd.DataFrame:
    return pd.DataFrame([(name, value) for name, found in values.items() for value in found], columns=["arm", "v"])


# The rules

def test_a_number_is_written_as_given():
    assert [given_places(value) for value in (12.5, 25, 0.125, 1 / 3, 8.1e-12, 0.0)] == [1, 0, 3, 3, 13, 0]


def test_whole_numbers_with_float_noise_are_whole():
    assert is_whole([0.35 * 60, 30.0]) and not is_whole([0.35 * 61, 30.0]) and not is_whole([])
    assert takes_halves([5.0, 7.0]) and not takes_halves([5.5, 7.0])
    # Whole percentages keep a decimal only below 10%, where other percentages have one too.
    assert takes_halves([5.0, 7.0, 8.0], coarse=True) and not takes_halves([15.0, 17.0, 18.0], coarse=True)


def test_a_part_never_reads_as_nothing_or_all():
    written = [part_text(share, digits, "en") for share, digits in
               ((0.004, 0), (0.996, 0), (0.0004, 1), (0.9997, 1), (0.0, 1), (1.0, 1), (0.083, 1))]
    assert written == ["<1%", ">99%", "0.04%", "99.97%", "0.0%", "100.0%", "8.3%"]


def test_a_sum_that_cancels_is_zero():
    assert settled(0.1 + 0.2 - 0.3, 0.6) == 0
    assert settled(0.05, 240.0) == 0.05


# Bars

def test_bars_draw_values_near_nothing():
    figure = hl.bars(pd.DataFrame({"g": ["A", "B"], "v": [4.1e-10, 3.2e-10]}), "g", "v")
    assert "Highest: A (0.00000000041); lowest: B (0.00000000032)" in figure.description


def test_a_panel_total_is_never_a_false_zero():
    data = pd.DataFrame({"site": ["Ear"] * 2 + ["Eye"] * 2, "g": ["A", "B"] * 2, "v": [0.03, 0.02, 120.4, 260.1]})
    figure = hl.bars(data, "g", "v", facet="site", scales="shared")
    assert [dict(header.stats)["Total"] for header in figure.headers.values()] == ["0.05", "381"]


def test_a_stack_that_cancels_totals_zero():
    data = pd.DataFrame({"w": list("AAABBB"), "g": list("xyz") * 2, "v": [0.1, 0.2, -0.3, 0.4, 0.5, -0.2]})
    figure = hl.bars(data, "w", "v", by="g", stacked=True)
    assert "lowest: A (0.00)" in figure.description
    totals = [text.get_text() for text in figure.ax.texts if text.get_gid() == "hairline-total"]
    assert sorted(totals) == ["0.00", "0.70"]


def test_percent_tooltips_never_read_nothing_or_all():
    data = pd.DataFrame({"g": ["A"] * 499 + ["B"], "one": 1})
    assert tips(hl.bars(data, "g", percent=True)) == ["Count by g: A, >99%", "Count by g: B, <1%"]
    given = pd.DataFrame({"g": ["A", "B", "C"], "v": [0.083, 0.041, 0.0004]})
    assert tips(hl.bars(given, "g", "v", percent=True)) == ["V by g: A, 8.3%", "V by g: B, 4.1%", "V by g: C, 0.04%"]


def test_a_missing_combination_has_no_tooltip_and_a_counted_one_is_zero():
    given = pd.DataFrame({"u": ["ICU", "Ward", "Ward"], "s": ["F", "F", "M"], "v": [3.0, 4.0, 5.0]})
    assert sorted(tips(hl.bars(given, "u", "v", by="s"))) == ["F: ICU, 3", "F: Ward, 4", "M: Ward, 5"]
    counted = pd.DataFrame({"u": ["A", "A", "B"], "s": ["x", "y", "x"]})
    assert "lowest: B · y (0)" in hl.bars(counted, "u", by="s").description


def test_shares_of_respondents_need_no_facet():
    data = pd.DataFrame({"id": [1, 1, 2, 3], "answer": ["A", "B", "A", "A"]})
    figure = hl.bars(data, "answer", respondents="id")
    assert "Highest: A (100%); lowest: B (33%)" in figure.description


def test_lying_bars_reach_billions(tmp_path):
    data = pd.DataFrame({"g": ["A", "B"], "v": [1.2e9, 2.4e9]})
    paths = hl.save(hl.bars(data, "g", "v", horizontal=True), tmp_path / "bars", formats=["svg"])
    assert paths[0].exists()


# Dot plot

def sites() -> pd.DataFrame:
    return pd.DataFrame({"site": ["North", "North", "East", "East"], "arm": ["A", "B", "A", "B"],
                         "rate": [0.41, 0.32, 0.27, 0.36], "size": [20, 15, 18, 8]})


def test_each_row_has_its_own_n():
    figure = hl.dotplot(sites(), "arm", "rate", n="size", facet="site")
    figure.figure.canvas.draw()
    shown = [shape["text"] for shape in figure.shapes if shape["kind"] == "text"]
    assert {"A (n = 20)", "B (n = 15)", "A (n = 18)", "B (n = 8)"} <= set(shown)


def test_min_n_looks_at_each_row():
    figure = hl.dotplot(sites(), "arm", "rate", n="size", facet="site", min_n=10)
    figure.figure.canvas.draw()
    shown = [shape["text"] for shape in figure.shapes if shape["kind"] == "text"]
    assert "Not shown (under 10): East · B." in figure.caption
    assert "B (n = 15)" in shown and "B (n = 8)" not in shown


# Clip captions

@pytest.mark.parametrize(("values", "limits", "clip", "percent", "expected"), [
    (range(1, 11), (-np.inf, 9.55), 0.95, False, "1 value above 9.6 not drawn"),
    (range(1, 11), (-np.inf, 7.5), (None, 7.5), False, "3 values above 7.5 not drawn"),
    ((12.5, 40.2, 71.9), (-np.inf, 30.25), (None, 30.25), False, "2 values above 30.25 not drawn"),
    ((2e-12, 5e-12, 9e-12), (-np.inf, 8.1e-12), 0.9, False, "1 value above 0.0000000000081 not drawn"),
    ((0.21, 0.35, 0.62), (0.25, 0.55), (0.25, 0.55), True, "2 values outside 25%–55% not drawn"),
])
def test_a_clip_caption_states_its_limit(values, limits, clip, percent, expected):
    values = np.array(list(values), dtype=float)
    assert clip_caption(values, limits, clip, False, "en", percent).startswith(expected)
    assert clip_caption(values, (-np.inf, np.inf), clip, False, "en", percent) is None


def test_a_clip_caption_counts_only_the_groups_drawn():
    data = values_frame({"a": [12.1, 12.9, 13.4, 14.8], "b": [12.5, 13.1, 13.9, 14.2], "c": [30.5, 31.2, 32.8, 33.1]})
    expected = "1 value above 14.5 not drawn"
    assert expected in hl.raincloud(data, "arm", "v", order=["a", "b"], clip=(None, 14.5)).caption
    days = data.assign(day=[1, 2, 3, 4] * 3)
    assert expected in hl.timeseries(days, "day", "v", by="arm", order=["a", "b"], clip=(None, 14.5)).caption


# Set decimals and series

def test_set_decimals_reach_every_number_of_a_raincloud():
    data = values_frame({"A": [12.1, 12.4, 12.6, 12.9, 13.1]})
    found = tips(hl.raincloud(data, "arm", "v", digits=0))
    assert "A: Median 13, IQR 12–13, n 5" in found[0] and found[1:] == ["A: 12", "A: 12", "A: 13", "A: 13", "A: 13"]


def test_set_decimals_reach_every_number_of_a_time_series():
    data = pd.DataFrame({"day": [1, 2, 3], "v": [12.1, 12.4, 12.6]})
    figure = hl.timeseries(data, "day", "v", window=1, digits=0)
    assert "From 12 (1) to 13 (3)" in figure.description
    assert tips(figure)[:3] == ["V over time: 1, 12", "V over time: 2, 12", "V over time: 3, 13"]


def test_a_flat_series_with_a_threshold_at_its_value_is_drawn():
    figure = hl.timeseries(pd.DataFrame({"day": [1, 2, 3, 4], "v": [0.3] * 4}), "day", "v", window=2, threshold=0.3)
    figure.figure.canvas.draw()
    assert figure.axes[0].get_ylim() == pytest.approx((0.2, 0.4))
    assert nice_breaks(13.0, 13.000000000000004) == nice_breaks(13.0, 13.0)


def test_a_threshold_is_written_as_given():
    data = pd.DataFrame({"day": [1, 2, 3, 4, 5], "v": [12.1, 12.4, 12.6, 12.9, 13.1]})
    header = hl.timeseries(data, "day", "v", threshold=12.5, stats=["share_above"]).headers[0]
    assert header.stats == (("≥ 12.5", "60%"),)
    shares = data.assign(v=data["v"] / 100)
    header = hl.timeseries(shares, "day", "v", threshold=0.125, percent=True, stats=["share_above"]).headers[0]
    assert header.stats == (("≥ 12.5%", "60%"),)


def test_clipped_series_keep_the_decimals_of_every_value():
    data = pd.DataFrame({"day": range(1, 9), "v": [13.0, 14.0, 15.0, 16.0, 13.0, 14.0, 15.0, 30.5]})
    header = hl.timeseries(data, "day", "v", clip=(None, 20), clip_stats=True, stats=["median"]).headers[0]
    assert header.stats == (("Median", "14.0"),)


def test_float_noise_does_not_take_the_half_from_a_median():
    data = values_frame({"A": [0.05 * 100, 0.06 * 100, 0.07 * 100, 0.08 * 100]})
    pairs = dict(map(tuple, spread_spec(data, "arm", "v")["rows"][0]["pairs"]))
    assert pairs["Median"] == "6.5"


def test_small_whole_percentages_keep_a_decimal_in_their_mean():
    data = values_frame({"A": [0.05, 0.06, 0.07, 0.08, 0.07]})
    pairs = dict(map(tuple, spread_spec(data, "arm", "v", percent=True, stats=("median", "mean"))["rows"][0]["pairs"]))
    assert pairs == {"Median": "7%", "Mean": "6.6%"}


# Grids and flows

def test_a_value_axis_writes_the_decimals_its_step_needs():
    def texts(breaks, percent):
        return [tick["text"] for tick in height_ticks(breaks, (breaks[0], breaks[-1]), 1.0, percent, "en")]
    assert texts([0.10, 0.125, 0.15, 0.175, 0.20], True) == ["10.0%", "12.5%", "15.0%", "17.5%", "20.0%"]
    assert texts([1.0, 1.25, 1.5, 1.75, 2.0], False) == ["1.00", "1.25", "1.50", "1.75", "2.00"]
    assert texts([0.0, 5.0, 10.0], False) == ["0", "5", "10"]


def test_grid_axes_write_places_as_given_or_round_ones():
    def ticks(values):
        return [tick["text"] for tick in inner_ticks(np.array(values), "en", lambda value: value)]
    assert ticks([1.25, 2.5, 3.75]) == ["1.25", "2.50", "3.75"]
    assert ticks([0.00125, 0.0025, 0.00375]) == ["0.002", "0.003"]
    assert ticks([0.333333, 0.666667, 1.0]) == ["0.4", "0.6", "0.8", "1.0"]
    assert place_texts(np.array([1e-10, 2e-10, 3e-10]), "en") == ["0.00000000010", "0.00000000020", "0.00000000030"]


def test_margins_of_cells_of_both_signs_keep_their_value():
    cells = np.array([[60.5, -41.2, 12.1], [-58.9, 42.4, -10.7]])
    assert margin_spec(np.abs(cells), "mean", False, "en", "heatmap")["texts"]["rows"] == ["38", "37"]
    signed = np.array([[60.5, -59.2, 0.1], [-60.1, 60.4, 0.2]])
    assert margin_spec(signed, "mean", False, "en", "heatmap")["texts"]["rows"] == ["0.47", "0.17"]


def test_a_small_flow_is_no_zero_at_its_node():
    data = pd.DataFrame({"s": ["m", "k", "v"], "t": ["k", "v", "m"], "n": [12.4, 13.1, 0.04]})
    layers = pd.DataFrame({"s": ["a", "b", "c"], "t": ["x", "y", "z"], "n": [12.4, 13.1, 0.04]})
    assert "c: 0.04" in tips(hl.sankey(layers, ["s", "t"], "n"))
    assert "v → m: 0.04" in tips(hl.arcs(data, "s", "t", "n"))


def test_an_arc_key_rounds_half_of_its_largest_link_up():
    from hairline.charts.arcs import arcs_spec
    spec = arcs_spec(pd.DataFrame({"s": ["A", "B"], "t": ["B", "C"], "v": [12.4, 13.1]}), "s", "t", "v")
    assert [entry["text"] for entry in spec["key"]] == ["6.6", "12.4", "13.1"]


def test_map_rings_are_written_as_given():
    figure = hl.map(center=(9.48, 51.31), center_name="Kassel", rings=[12.5, 25, 50])
    assert "12.5, 25, 50 km" in figure.description


# Study

@pytest.mark.filterwarnings("ignore:hairline. study")
def test_a_study_writes_set_decimals_everywhere():
    data = pd.DataFrame({"arm": ["A"] * 4 + ["B"] * 4, "pain": [1, 2, 3, 4, 2, 3, 4, 6]})
    found = hl.study(data, group="arm", digits={"pain": 0}).distribution("pain")
    assert "A 3 (2–3) and B 4 (3–5)" in found.text
    assert "A (3)" in found.figure.description
    with pytest.raises(ValueError, match="study: digits names each variable's decimals"):
        hl.study(data, group="arm", digits=0)


@pytest.mark.filterwarnings("ignore:hairline. study")
def test_a_profile_tile_and_its_table_agree():
    data = pd.DataFrame({"arm": ["A"] * 4 + ["B"] * 4 + ["C"] * 4,
                         "pain": [1, 2, 4, 5, 2, 3, 4, 6, 2.5, 3.5, 4.5, 1.5]})
    study = hl.study(data, group="arm", order=["A", "B"])
    header = study.profile().figure.headers[0]
    assert header.stats == (("Median (IQR)", study.describe().table["Overall"].iloc[1]),)


def test_a_profile_names_bins_apart():
    from hairline.study.profile_tiles import bin_text
    assert bin_text(10.75, 0.25, False, 0, "en") == "10.75 to under 11.00"
    assert bin_text(60, 5, True, 0, "en") == "60 to under 65"
    assert bin_text(3.5, 1, True, 0, "en") == "4"


@pytest.mark.filterwarnings("ignore:hairline. study")
def test_rows_without_a_date_do_not_decide_the_decimals():
    data = pd.DataFrame({"arm": ["A"] * 5, "day": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", None],
                         "pain": [3, 4, 4, 6, 2.5]})
    table = hl.study(data, group="arm").over_time("day", "pain").table
    assert table.iloc[0].tolist()[2:] == ["4.3 (1.3)", "4 (3.8–4.5)"]


# Tables

def test_a_table_takes_decimals_for_some_columns():
    data = pd.DataFrame({"hb": [12.1, 13.4], "bmi": [22.1, 25.6]})
    assert table_spec(data, digits={"hb": 0})["rows"] == [["12", "22.1"], ["13", "25.6"]]
