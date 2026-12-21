import math

import numpy as np
import pytest

from hairline.numbers import format_p
from hairline.stats.distributions import chi2_sf, normal_cdf, t_cdf, t_quantile
from hairline.stats.tests import egger, linear_fit, logrank, pearson, rank_sum

R = 1e-9


def test_distributions_match_r():
    assert chi2_sf(3.84, 1) == pytest.approx(0.050043521248705, abs=R)
    assert chi2_sf(7.2, 3) == pytest.approx(0.065789052685071, abs=R)
    assert chi2_sf(0.5, 2) == pytest.approx(0.778800783071405, abs=R)
    assert t_cdf(2.1, 10) == pytest.approx(0.968961377898891, abs=R)
    assert t_cdf(-1.3, 4) == pytest.approx(0.131725798235612, abs=R)
    assert t_quantile(0.975, 10) == pytest.approx(2.22813885198627, abs=1e-8)
    assert t_quantile(0.975, 3) == pytest.approx(3.18244630528371, abs=1e-8)
    assert normal_cdf(-1.96) == pytest.approx(0.0249978951482204, abs=R)


def test_rank_sum_matches_wilcox_test():
    x = [1.2, 3.4, 2.2, 5.1, 4.4, 3.3, 2.0]
    y = [2.1, 2.9, 4.4, 6.0, 5.5, 5.1, 3.3, 7.0]
    # R 4.6: wilcox.test(x, y), exact given the ties (3.3, 4.4 and 5.1 are in both samples)
    assert rank_sum(x, y) == pytest.approx(0.125874125874126, abs=R)


def test_logrank_matches_survdiff():
    time = [1, 2, 2, 3, 4, 5, 6, 6, 7, 8]
    event = [1, 1, 0, 1, 1, 0, 1, 1, 0, 1]
    group = ["a", "b"] * 5
    result = logrank(time, event, group)
    assert result["chisq"] == pytest.approx(0.0121684570776689, abs=R)
    assert result["p"] == pytest.approx(0.912162948160635, abs=R)


def test_linear_fit_and_correlation_match_r():
    x, y = [1, 2, 3, 4, 5, 6], [1.1, 1.9, 3.2, 3.8, 5.3, 5.9]
    fit = linear_fit(x, y)
    assert fit["intercept"] == pytest.approx(0.0533333333333325, abs=R)
    assert fit["slope"] == pytest.approx(0.994285714285714, abs=R)
    assert fit["slope_se"] == pytest.approx(0.0524761040531654, abs=R)
    r, p = pearson(x, y)
    assert r == pytest.approx(0.994475156168787, abs=R) and p == pytest.approx(4.57015291503983e-05, rel=1e-6)


def test_egger_detects_asymmetry():
    estimate = [0.2, 0.35, 0.5, 0.9, 1.3]
    se = [0.05, 0.1, 0.2, 0.35, 0.5]
    assert egger(estimate, se) < 0.05


def test_p_values_are_formatted_for_reading():
    assert format_p(0.0004) == "p < 0.001"
    assert format_p(0.0123) == "p = 0.012"
    assert format_p(0.5) == "p = 0.50"
    assert format_p(0.0123, "de") == "p = 0,012"


def test_rank_sum_is_exact_for_small_samples_without_ties():
    from hairline.stats.rank_sum import rank_sum_counts, rank_sum_interval_rank
    from hairline.stats.tests import rank_sum_test
    # R: wilcox.test(c(1, 2), c(3, 4)); wilcox.test(1:6, 7:9); wilcox.test(1:5, 6:11)
    assert rank_sum([1, 2], [3, 4]) == pytest.approx(1 / 3, abs=R)
    assert rank_sum(range(1, 7), range(7, 10)) == pytest.approx(0.0238095238095238, abs=R)
    assert rank_sum(range(1, 6), range(6, 12)) == pytest.approx(0.00432900432900433, abs=R)
    assert rank_sum([1, 2], [3, 4]) == rank_sum([3, 4], [1, 2])
    assert rank_sum_test([3, 4], [1, 2])["statistic"] == 4
    # the number of orderings per W adds up to choose(m + n, m), in whole numbers
    assert sum(rank_sum_counts(49, 49)) == math.comb(98, 49)
    # R: qwilcox(0.025, 8, 7) is 11; 2 and 2 values have no 95 % interval
    assert rank_sum_interval_rank(8, 7) == 11 and rank_sum_interval_rank(2, 2) == 0


def test_rank_sum_is_exact_given_ties():
    """R 4.6: wilcox.test(..., conf.int = TRUE) on small samples with ties."""
    from hairline.charts.comparisons import shift
    assert rank_sum([1, 2, 2, 3], [2, 5, 6]) == pytest.approx(8 / 35, abs=R)
    assert rank_sum([2, 5, 6], [1, 2, 2, 3]) == pytest.approx(8 / 35, abs=R)
    assert rank_sum([11, 12, 12], [12, 12, 12]) == 1
    found = shift(np.array([3.0, 5, 5, 6, 8, 9, 9, 11]), np.array([1.0, 2, 2, 4, 5, 5, 7]))
    assert (found["p"], found["low"], found["high"]) == pytest.approx((0.0245532245532247, 1, 6), abs=R)
    small = shift(np.array([1.0, 2, 2, 3]), np.array([2.0, 5, 6]))
    assert np.isnan(small["low"]) and np.isnan(small["high"])


def test_rank_sum_keeps_the_normal_approximation_for_large_samples():
    # R: wilcox.test(0:49, 50:52, exact = FALSE); 50 values in one group take the approximation
    assert rank_sum(range(50), range(50, 53)) == pytest.approx(0.0041372051894536, abs=R)
