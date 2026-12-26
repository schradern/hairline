"""Figures show the numbers their data support: shares, missing values, intervals and the tests behind a p value."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from drawn import caught, drawn_texts

import hairline as hl
from hairline.charts.comparisons import shift
from hairline.stats.distributions import wilson_interval
from hairline.stats.pooling import pool

STATISTICS = json.loads((Path(__file__).parent / "fixtures" / "statistics.json").read_text())
SHARES = pd.DataFrame({"ward": ["x", "x", "y", "y"], "part": ["a", "b", "a", "b"], "share": [0.4, 0.6, 0.3, 0.5]})
RATES = pd.DataFrame({"unit": ["A", "B"], "rate": [0.21, 0.34]})


@pytest.mark.parametrize("case", STATISTICS["pooled"])
def test_pooling_matches_the_shared_fixture(case):
    found = pool(case["estimate"], case["low"], case["high"], case["method"], case["ratio"])
    for key in ("estimate", "low", "high", "tau2", "q", "p", "i2"):
        assert found[key] == pytest.approx(case["pooled"][key], abs=1e-9), key


def test_random_effects_agree_with_metafor():
    """metafor 4: rma(yi, sei) with REML, its default, on the same estimates and intervals."""
    ratios, differences = (next(case for case in STATISTICS["pooled"]
                                if case["method"] == "random" and case["ratio"] is ratio) for ratio in (True, False))
    pooled = ratios["pooled"]
    assert [round(pooled[key], 3) for key in ("estimate", "low", "high")] == [0.911, 0.677, 1.225]
    assert pooled["tau2"] == pytest.approx(0.0377, abs=5e-5)
    assert differences["pooled"]["tau2"] == pytest.approx(22.98959, abs=1e-4)
    assert differences["pooled"]["i2"] == pytest.approx(0.9384194, abs=1e-6)


@pytest.mark.parametrize("case", STATISTICS["wilson"])
def test_a_proportions_interval_stays_between_zero_and_one(case):
    low, high = wilson_interval(case["events"], case["count"])
    assert [low, high] == pytest.approx(case["interval"], abs=1e-9)
    assert 0 <= low <= case["events"] / case["count"] <= high <= 1


def test_the_shift_of_large_groups_is_the_median_of_every_difference():
    generator = np.random.default_rng(5)
    first, second = generator.normal(1, 2, 3300).round(2), generator.normal(0, 2, 3100).round(2)
    found = shift(first, second)
    assert found["estimate"] == pytest.approx(np.median(np.subtract.outer(first, second)), abs=1e-9)


def test_given_shares_are_written_as_given():
    assert {"21%", "34%"} <= set(drawn_texts(hl.bars(RATES, "unit", "rate", percent=True)))


def test_percent_bars_refuse_percentages_and_repeated_rows():
    with pytest.raises(ValueError, match="percent=True draws shares from 0 to 1, and 'A' has 21"):
        hl.bars(RATES.assign(rate=[21, 34]), "unit", "rate", percent=True)
    with pytest.raises(ValueError, match="'A' has 2 rows in 'rate', which would be added up"):
        hl.bars(pd.concat([RATES, RATES]), "unit", "rate", percent=True)


def test_stacked_shares_that_leave_a_gap_are_named():
    _, warned = caught(lambda: hl.bars(SHARES, "ward", "share", by="part", stacked=True, percent=True))
    assert len(warned) == 1 and "the shares of 'y' add up to 0.80, not 1" in warned[0]
    full = SHARES.assign(share=[0.4, 0.6, 0.33, 0.66])
    assert caught(lambda: hl.bars(full, "ward", "share", by="part", stacked=True, percent=True))[1] == []
    counts = SHARES.assign(share=[4, 6, 3, 5])
    assert caught(lambda: hl.bars(counts, "ward", "share", by="part", stacked=True, percent=True))[1] == []


def test_a_missing_part_is_not_filled_by_the_others():
    with pytest.raises(ValueError, match="'share' is missing for 'y', 'b', so the shares of the others"):
        hl.bars(SHARES.assign(share=[0.4, 0.6, 0.3, None]), "ward", "share", by="part", stacked=True, percent=True)


def test_a_percent_reference_is_a_share_like_the_values():
    def drawn(reference):
        return caught(lambda: hl.dotplot(RATES, "unit", "rate", percent=True, reference=reference))
    share, warned = drawn(0.3)
    old, warned_old = drawn(30)
    assert warned == [] and share.axes[0].get_xlim() == old.axes[0].get_xlim()
    assert "write 0.3 for 30%" in warned_old[0]


def test_values_far_above_one_are_questioned_as_percent():
    _, warned = caught(lambda: hl.dotplot(RATES.assign(rate=[45.0, 60.0]), "unit", "rate", percent=True))
    assert "percent=True reads 'rate' as shares (0.12 is 12%), but its median is 52.5" in warned[0]


def test_small_and_nearly_whole_parts_keep_their_side():
    texts = drawn_texts(hl.donut(pd.DataFrame({"route": ["Home", "Rare"], "n": [1000, 1]}), "route", "n"))
    assert {"<1%", ">99%"} <= set(texts) and not {"0%", "100%"} & set(texts)


PARTIAL = pd.DataFrame({"unit": ["ICU", "ICU", "Ward", "Ward"], "next": ["Home", "Home", "Home", "Away"],
                        "n": [5, np.nan, 3, 4]})


@pytest.mark.parametrize("draw", [
    lambda data: hl.bars(data, "unit", "n"), lambda data: hl.donut(data, "unit", "n"),
    lambda data: hl.waffle(data, "unit", "n"), lambda data: hl.partition(data, ["unit", "next"], "n"),
    lambda data: hl.sankey(data, ["unit", "next"], "n"), lambda data: hl.arcs(data, "unit", "next", "n")])
def test_a_total_names_the_values_it_lacks(draw):
    assert "ICU" in draw(PARTIAL).caption
    assert not draw(PARTIAL.dropna()).caption


@pytest.mark.parametrize("draw", [hl.raincloud, hl.spread, hl.ridgeline])
def test_a_group_without_values_is_named(draw):
    data = pd.DataFrame({"unit": ["a"] * 10 + ["b"] * 10 + ["c"] * 3, "days": [*range(20), None, None, None]})
    assert draw(data, "unit", "days", show_n=True).caption == "Not shown (no value): c."


def test_brackets_name_their_test_once():
    data = pd.DataFrame({"unit": np.repeat(list("ABC"), 10), "days": np.arange(30) % 7 + np.repeat([0, 1, 3], 10)})
    both = hl.raincloud(data, "unit", "days", comparisons="all").caption
    assert both == "p from the Wilcoxon rank-sum test. Not adjusted for multiple comparisons."
    one = hl.raincloud(data[data["unit"] < "C"], "unit", "days", comparisons="all").caption
    assert one == "p from the Wilcoxon rank-sum test."
    own = hl.raincloud(data, "unit", "days", comparisons=[("A", "B", "p = 0.1")]).caption
    assert not own


def test_survival_bands_name_a_level_other_than_95():
    from lifelines import KaplanMeierFitter
    months, died = [1, 2, 3, 4, 5, 6, 7, 8], [1, 0, 1, 1, 0, 1, 1, 0]
    plain, half, wide = (hl.kaplan_meier(KaplanMeierFitter(alpha=alpha).fit(months, died))
                         for alpha in (0.05, 0.5, 0.025))
    assert plain.caption is None and plain.description.endswith("Bands: 95% CI.")
    assert half.caption == "Bands: 50% CI." and wide.caption == "Bands: 97.5% CI."


def test_prisma_counts_reports_and_studies_apart():
    counts = {"identified": 110, "screened": 110, "excluded": 0, "assessed": 110, "excluded_reasons": {"a": 85},
              "reports": 25, "included": 20}
    assert caught(lambda: hl.prisma(counts))[1] == []
    assert caught(lambda: hl.prisma({**counts, "reports": 24}))[1] == [
        "hairline: prisma: reports 24 is not assessed 110 minus excluded 85"]
    assert "included 30 studies cannot come from only 25 reports" in caught(
        lambda: hl.prisma({**counts, "included": 30}))[1][0]


def test_correlations_from_fewer_rows_say_so():
    generator = np.random.default_rng(2)
    data = pd.DataFrame(generator.normal(size=(40, 3)), columns=["age", "lactate", "sofa"])
    data.loc[10:, "sofa"] = np.nan
    assert "of 40" in hl.correlation(data).caption
    assert "of 40" not in (hl.correlation(data.drop(columns="sofa")).caption or "")


def test_shown_decimals_can_be_set():
    data = pd.DataFrame({"arm": ["Iron"] * 5 + ["Placebo"] * 5,
                         "hb": [12.1, 12.4, 12.6, 12.9, 13.1, 11.2, 11.5, 11.6, 11.8, 12.0]})
    assert "12.6" in " ".join(drawn_texts(hl.raincloud(data, "arm", "hb", stats=("median",), digits=1)))
    assert "12.6" in hl.study(data, group="arm", variables=["hb"], digits={"hb": 1}).compare("hb").text
    with pytest.raises(ValueError, match="digits must be a whole number of 0 or more"):
        hl.raincloud(data, "arm", "hb", digits=-1)
