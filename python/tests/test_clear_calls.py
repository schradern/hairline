"""A call that cannot work says what to change, and one that works in part says what it left out."""

import pandas as pd
import pytest
from drawn import caught, drawn_texts

import hairline as hl

PATIENTS = pd.DataFrame({"ward": ["A", "B"], "n": [3, 4], "days": [2.0, 5.0]})
PARTS = pd.DataFrame({"ward": ["x", "x", "y", "y"], "part": ["a", "b", "a", "b"], "n": [4, 6, 3, 5]})


@pytest.mark.parametrize(("data", "columns", "error", "message"), [
    (PATIENTS, (["ward", "n"],), ValueError, r"takes one column's name; got list ward, n.*data\.melt"),
    (PATIENTS["ward"].value_counts(), ("ward",), TypeError, r"be a pandas data frame.*got Series; use data\.reset"),
    ({"ward": ["A"]}, ("ward",), TypeError, "must be a pandas data frame.*got dict"),
    (PATIENTS.set_index("ward"), ("ward", "n"), ValueError, r"'ward' is the data's index, not a column; use "
                                                            r"data\.reset_index\(\)"),
    (PATIENTS, ("wrd",), ValueError, "wrd"),
])
def test_data_in_another_shape_is_told_how_to_change(data, columns, error, message):
    with pytest.raises(error, match=message):
        hl.bars(data, *columns)


def test_a_missing_column_lists_only_the_readers_own():
    with pytest.raises(ValueError, match="wrd") as raised:
        hl.donut(PATIENTS, "wrd")
    assert "days" in str(raised.value) and "Count" not in str(raised.value)


def test_decimal_commas_are_recognised():
    with pytest.raises(ValueError, match=r"written with a decimal comma \('1,2'\): read the file with decimal=\",\""):
        hl.raincloud(pd.DataFrame({"unit": ["A", "B"], "days": ["1,2", "3,4"]}), "unit", "days")


@pytest.mark.parametrize("chart", [hl.donut, hl.waffle])
def test_a_misspelled_order_names_the_groups(chart):
    with pytest.raises(ValueError, match="order names 'AA', which is not a group in 'ward'; groups: A, B"):
        chart(PATIENTS, "ward", "n", order=["AA", "B"])


def test_a_highlight_needs_groups():
    with pytest.raises(ValueError, match="highlight picks one of the groups, and this chart has none"):
        hl.bars(PATIENTS, "ward", "n", highlight="A")
    with pytest.raises(ValueError, match="highlight names 'c', which is not a group; groups: a, b"):
        hl.bars(PARTS, "ward", "n", by="part", highlight="c")


def test_colors_for_no_group_are_named():
    _, warned = caught(lambda: hl.bars(PARTS, "ward", "n", by="part", colors={"aa": "#0a6ddd"}))
    assert warned == ["hairline: colors names aa, none of which is a group here (a, b), so it changes nothing"]


def test_one_colour_colours_a_chart_without_groups():
    figure = hl.bars(PATIENTS, "ward", "n", colors="#a03e2d")
    figure.figure.canvas.draw()
    assert {patch.get_facecolor()[:3] for patch in figure.axes[0].patches} == {(160 / 255, 62 / 255, 45 / 255)}


def test_labels_is_a_switch():
    with pytest.raises(ValueError, match=r"labels must be True or False.*data\['ward'\]\.replace"):
        hl.bars(PATIENTS, "ward", "n", labels={"A": "Ward A"})


def test_forest_names_an_unknown_argument():
    trials = pd.DataFrame({"study": ["1", "2"], "estimate": [0.8, 0.9], "low": [0.6, 0.7], "high": [1.1, 1.2]})
    with pytest.raises(TypeError, match="hairline: forest: unknown argument 'effect'; .*effect_heading"):
        hl.forest(trials, effect="Hazard ratio")


def test_text_on_a_time_axis_says_how_to_read_it():
    with pytest.raises(ValueError, match=r"'month' has 'Jan', which is neither a number nor an ISO date.*to_datetime"):
        hl.timeseries(pd.DataFrame({"month": ["Jan", "Feb"], "n": [1, 2]}), "month", "n")


def test_a_likert_scale_read_from_the_answers_is_said_aloud():
    answers = pd.DataFrame({"question": ["Q"] * 4, "rating": [2, 3, 4, 4]})
    _, warned = caught(lambda: hl.likert(answers, "question", "rating"))
    assert "the scale is read from the answers, 2 to 4" in warned[0]
    assert caught(lambda: hl.likert(answers, "question", "rating", levels=range(1, 6)))[1] == []


def test_intervals_need_both_ends():
    stays = pd.DataFrame({"place": ["A", "A"], "start": ["2026-01-05 08:00"] * 2, "end": ["2026-01-05 10:00", None]})
    for draw in (lambda: hl.lanes(stays, "place", "start", "end"), lambda: hl.levels(stays, "start", end="end")):
        with pytest.raises(ValueError, match="row 2 has no 'end'"):
            draw()


def test_a_place_has_one_position():
    places = pd.DataFrame({"name": ["St. Mary", "St. Mary"], "lon": [13.4, 8.7], "lat": [52.5, 50.1], "n": [30, 40]})
    with pytest.raises(ValueError, match="St. Mary"):
        hl.map(points=places, value="n")
    with pytest.raises(ValueError, match="St. Mary"):
        hl.map(points=places.assign(lon=[13.4, None]), value="n")


def test_the_module_lists_its_public_names_only():
    assert set(dir(hl)) >= set(hl.__all__) and not {"pd", "np", "annotations"} & set(dir(hl))


def test_a_header_shows_for_a_series_without_groups():
    texts = drawn_texts(hl.timeseries(pd.DataFrame({"x": [1, 2, 3], "y": [1.0, 2, 9]}), "x", "y"))
    assert any(text.startswith("Mean") for text in texts)


@pytest.mark.parametrize(("measure", "words"), [(None, "no measure says whether these are ratios"),
                                                ("effect", "measure 'effect' does not say whether these are ratios")])
def test_effects_above_zero_ask_whether_they_are_ratios(measure, words):
    study, said = caught(lambda: hl.study(pd.DataFrame({"age": [61, 72, 55, 48]})))
    assert said == ["hairline: study: 1 warning; print the study to read it"]
    table = pd.DataFrame({"study": ["Age", "Sex"], "estimate": [1.4, 0.8], "low": [1.1, 0.5], "high": [1.8, 1.3]})
    result, warned = caught(lambda: study.effects(table, measure=measure))
    assert any(words in message for message in warned)
    assert result.numbers["scale"] == "difference"
    for ratio, scale in ((True, "ratio"), (False, "difference")):
        result, warned = caught(lambda: study.effects(table, measure=measure, ratio=ratio))  # noqa: B023
        assert not warned and result.numbers["scale"] == scale
