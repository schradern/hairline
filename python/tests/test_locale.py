"""Every text hairline writes itself follows the session's locale: titles, labels, keys, tooltips, study results and
the HTML export. A German session reads German throughout; the English texts are the same as before."""

import warnings

import numpy as np
import pandas as pd
import pytest

import hairline as hl
from hairline.interactive import figure_targets, page
from hairline.numbers import format_p


@pytest.fixture
def german():
    hl.use(brand=False, locale="de")
    yield
    hl.use(brand=False)


def trial():
    generator = np.random.default_rng(3)
    rows = []
    for arm, scale in (("A", 10.0), ("B", 16.0)):
        times = np.round(generator.exponential(scale, 60), 1)
        events = (generator.uniform(size=60) < 0.75).astype(int)
        rows += [{"arm": arm, "months": time, "died": event, "treated": arm == "A"}
                 for time, event in zip(times, events, strict=True)]
    return pd.DataFrame(rows)


def series_names(figure) -> list[str]:
    return [entry["name"] for entry in figure_targets(figure)["series"]]


def test_default_titles_join_names_in_the_locale(german):
    data = pd.DataFrame({"ward": ["ICU", "ICU", "Ward"], "arm": ["A", "B", "A"], "length_of_stay": [3, 5, 2]})
    assert hl.bars(data, "ward", "length_of_stay", by="arm").title == "Length of stay nach ward und arm"
    assert hl.bars(data, "ward").title == "Anzahl nach ward"
    dated = pd.DataFrame({"day": pd.date_range("2025-01-01", periods=10), "value": range(10)})
    assert hl.timeseries(dated, "day", "value").title == "Value im Zeitverlauf"
    assert hl.prisma({"identified": 10, "screened": 10, "included": 2}).title == "Studienauswahl"


def test_survival_labels_its_axis_header_and_table_in_the_locale(german):
    figure = hl.kaplan_meier(trial(), "months", "died", by="arm")
    assert figure.title == "Überleben nach arm"
    labels = [label for label, _ in figure.headers[0].stats]
    assert labels == ["Median", "Log-Rank"]
    assert " vs. " in figure.headers[0].stats[0][1]


def test_chart_keys_and_tooltips_in_the_locale(german):
    rob = pd.DataFrame({"study": ["S1", "S1", "S2", "S2"], "domain": ["D1", "D2", "D1", "D2"],
                        "judgement": ["low", "high", "some", "low"]})
    figure = hl.risk_of_bias(rob, "study", "domain", "judgement")
    assert [item.label for item in figure.legend_items] == ["Geringes Risiko", "Einige Bedenken", "Hohes Risiko"]
    assert figure.title == "Verzerrungsrisiko"
    prisma = hl.prisma({"identified": 120, "duplicates": 20, "screened": 100, "excluded": 70, "assessed": 30,
                        "excluded_reasons": {"Falsche Population": 8}, "included": 18})
    assert "Gesichtete Datensätze (n = 100)" in series_names(prisma)
    dated = pd.DataFrame({"day": pd.date_range("2025-01-01", periods=10), "value": np.arange(10) / 2})
    series = figure_targets(hl.timeseries(dated, "day", "value", window=3))["series"]
    tips = [tip["text"] for entry in series for tip in entry["tips"]]
    assert any("01.01.2025; 0" in text for text in tips)


def test_study_results_are_german_in_a_german_session(german):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        study = hl.study(trial(), group="arm", time="months", event="died", variables=["treated"],
                         labels={"arm": "Arm"})
    described = study.describe()
    assert list(described.table.columns) == ["Merkmal", "A", "B", "Gesamt"]
    assert "Ja" in described.table.iloc[:, 0].str.strip().tolist()
    assert described.text.startswith("120 Personen: 60 in A und 60 in B.")
    survival = study.survival()
    assert list(survival.table.columns) == ["Gruppe", "n", "Ereignisse", "Median"]
    assert survival.values["test"] == "Log-Rank" and survival.text.startswith("Median Months:")
    assert survival.figure.title == "Überleben nach Arm"


def test_export_names_the_page_language_and_undefined_tests(german):
    assert format_p(float("nan")) == "p nicht definiert"
    assert page("Titel", "<p></p>", locale="de").startswith('<!doctype html>\n<html lang="de">')


def test_english_texts_stay_as_they_were():
    data = pd.DataFrame({"ward": ["ICU", "Ward"], "arm": ["A", "B"], "length_of_stay": [3, 2]})
    assert hl.bars(data, "ward", "length_of_stay", by="arm").title == "Length of stay by ward and arm"
    figure = hl.kaplan_meier(trial(), "months", "died", by="arm")
    assert figure.title == "Survival by arm"
    assert [label for label, _ in figure.headers[0].stats] == ["Median", "Log-rank"]
    assert format_p(float("nan")) == "p not defined"
