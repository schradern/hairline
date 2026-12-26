"""Normal, chi-square and t distributions without SciPy (R's pnorm, pchisq, pt and qt give the same values)."""

from __future__ import annotations

import math
from statistics import NormalDist

ITERATIONS = 300
EPSILON = 1e-15
TINY = 1e-300


def normal_cdf(value: float) -> float:
    return 0.5 * math.erfc(-value / math.sqrt(2))


def gamma_upper(shape: float, value: float) -> float:
    """Regularised upper incomplete gamma Q(shape, value): series below shape + 1, continued fraction above. Both
    need about √shape steps near the peak, so large degrees of freedom get more of them."""
    if value <= 0:
        return 1.0
    log_front = shape * math.log(value) - value - math.lgamma(shape)
    steps = ITERATIONS + int(10 * math.sqrt(shape))
    if value < shape + 1:
        term = total = 1.0 / shape
        for step in range(1, steps):
            term *= value / (shape + step)
            total += term
            if abs(term) < abs(total) * EPSILON:
                break
        return 1.0 - total * math.exp(log_front)
    b, c, d = value + 1 - shape, 1 / TINY, 1 / (value + 1 - shape)
    result = d
    for step in range(1, steps):
        a, b = -step * (step - shape), b + 2
        d, c = 1 / (a * d + b if abs(a * d + b) > TINY else TINY), b + a / c if abs(b + a / c) > TINY else TINY
        result *= d * c
        if abs(d * c - 1) < EPSILON:
            break
    return result * math.exp(log_front)


def chi2_sf(value: float, df: float) -> float:
    return gamma_upper(df / 2, value / 2)


def beta_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (modified Lentz)."""
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > TINY else TINY)
    result = d
    for step in range(1, ITERATIONS):
        for numerator in (step * (b - step) * x / ((a + 2 * step - 1) * (a + 2 * step)),
                          -(a + step) * (a + b + step) * x / ((a + 2 * step) * (a + 2 * step + 1))):
            d = 1 + numerator * d
            d = 1 / (d if abs(d) > TINY else TINY)
            c = 1 + numerator / c
            c = c if abs(c) > TINY else TINY
            result *= d * c
        if abs(d * c - 1) < EPSILON:
            break
    return result


def beta_regularised(a: float, b: float, x: float) -> float:
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * beta_fraction(a, b, x) / a
    return 1 - front * beta_fraction(b, a, 1 - x) / b


def t_cdf(value: float, df: float) -> float:
    tail = 0.5 * beta_regularised(df / 2, 0.5, df / (df + value * value))
    return 1 - tail if value > 0 else tail


def t_two_sided(statistic: float, df: float) -> float:
    """The two-sided p of a t statistic, from the tail itself: 2 * (1 - t_cdf) loses it to rounding once the
    tail is below 1e-16 and returned exactly 0."""
    return beta_regularised(df / 2, 0.5, df / (df + statistic * statistic))


MAX_BRACKET = 1e300


def t_quantile(probability: float, df: float) -> float:
    """Inverse of t_cdf by bisection, on a bracket that doubles until it holds the probability (heavy tails at few
    degrees of freedom reach far: 31,821 for 0.99999 at df 1); accurate to well below 1e-10."""
    if not 0 < probability < 1:
        raise ValueError(f"hairline: t quantile needs a probability between 0 and 1; got {probability}")
    if probability < 0.5:
        return -t_quantile(1 - probability, df)
    low, high = 0.0, 1.0
    while t_cdf(high, df) < probability and high < MAX_BRACKET:
        low, high = high, high * 2
    for _ in range(ITERATIONS):
        middle = (low + high) / 2
        if t_cdf(middle, df) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def wilson_interval(events: float, count: int, level: float = 0.95) -> tuple[float, float]:
    """Wilson's score interval of a share: within 0 and 1, and of a width above zero without an event."""
    z = NormalDist().inv_cdf(1 - (1 - level) / 2)
    share, spread = events / count, z * z / count
    centre = (share + spread / 2) / (1 + spread)
    half = z * math.sqrt(share * (1 - share) / count + spread / (4 * count)) / (1 + spread)
    return 0.0 if events == 0 else centre - half, 1.0 if events == count else centre + half
