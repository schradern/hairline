"""Locale-aware number formatting shared with the R package."""

from __future__ import annotations

import math
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal, localcontext

from hairline.tokens import load_tokens


def locale_symbols(locale: str | None) -> dict:
    tokens = load_tokens()
    if locale is None:
        from hairline.settings import current_locale
        locale = current_locale()
    if locale not in tokens["locales"]:
        known = ", ".join(sorted(tokens["locales"]))
        raise ValueError(f"hairline: unknown locale {locale!r}; available locales: {known}")
    return tokens["locales"][locale]


def group_thousands(integer_part: str, separator: str) -> str:
    groups = []
    while len(integer_part) > 3:
        integer_part, tail = integer_part[:-3], integer_part[-3:]
        groups.insert(0, tail)
    return separator.join([integer_part, *groups])


ROUNDING_TOLERANCE = 1e-9
SNAP_DIGITS = 10
SNAP_SIGNIFICANT = 6
SIGNIFICANT = 15
# Float noise of a computed whole number, as a share of it (0.35 * 60 is 20.999999999999996).
GIVEN_DIGITS = 3
WHOLE_NOISE = 1e-12
MISSING = "–"


def fixed_text(magnitude: float, digits: int) -> str:
    """`magnitude` (zero or more) with `digits` decimals, halves rounded up in decimal. The value is read to the 15
    significant digits a double holds, so float noise beyond them does not decide (8.649999999999999 is 8.65, the
    stored 8.645 is a half) and exact values stay exact at any size (1,000,000,000 and 999,999,999,999.4). Digits
    past the fifteenth read as zeros, as in R and the Python package alike."""
    exact = Decimal(f"{magnitude:.{SIGNIFICANT - 1}e}")
    with localcontext() as context:
        context.prec = max(context.prec, SIGNIFICANT + digits + max(0, exact.adjusted()) + 2)
        return f"{exact.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP):f}"


def format_number(value: float, digits: int = 1, locale: str | None = None) -> str:
    """Format with fixed decimals (halves up), locale separators and a true minus sign (U+2212); a missing value
    reads as an en dash and an infinite one as ∞."""
    symbols = locale_symbols(locale)
    if math.isnan(value):
        return MISSING
    if math.isinf(value):
        return ("" if value > 0 else symbols["minus"]) + "∞"
    text = fixed_text(abs(value), digits)
    integer_part, _, fraction = text.partition(".")
    body = group_thousands(integer_part, symbols["thousands"]) + (symbols["decimal"] + fraction if fraction else "")
    is_negative = value < 0 and any(character not in "0." for character in text)
    return (symbols["minus"] if is_negative else "") + body


def number_unit(values, locale: str | None = None) -> tuple[float, str] | None:
    """The short-scale unit (bn, tn, ...) to write numbers as large as these in: the largest the locale has that
    the largest finite value reaches, once it has `numbers.compact_from` digits' worth (10^9); None below that."""
    largest = max((abs(float(value)) for value in values if math.isfinite(float(value))), default=0.0)
    if largest < 10.0 ** load_tokens()["numbers"]["compact_from"]:
        return None
    units = [unit for unit in locale_symbols(locale)["magnitudes"] if largest >= 10.0 ** unit["power"]]
    if not units:
        return None
    return 10.0 ** units[-1]["power"], units[-1]["suffix"]


def format_compact(value: float, digits: int, unit: tuple[float, str] | None, locale: str | None = None) -> str:
    """`value` in `unit` ('1.2 tn', '1,2 Bio.'), where a full number would run past an axis or a bar; zero, and
    any value when there is no unit, as format_number() writes it."""
    if unit is None or value == 0 or not math.isfinite(value):
        return format_number(value, digits, locale)
    scale, suffix = unit
    return f"{format_number(value / scale, digits, locale)}\u00a0{suffix}"


def quantile_places(value: float, digits: int, whole: bool) -> int:
    """Decimals for a quantile: of small whole numbers (below 10, where whole numbers get no decimals by
    study.digit_steps), one that falls between two of them keeps one more: a median score of 2.5, not 3. Larger
    ones round as usual (an age quartile of 55.5 reads 56)."""
    snapped = round(float(value), 10)
    small = abs(snapped) < load_tokens()["study"]["digit_steps"][0]["min"]
    return digits + 1 if whole and small and snapped != round(snapped) else digits


def format_percent(share: float, digits: int = 1, locale: str | None = None) -> str:
    """Format a share (0.614) as a percentage ('61.4%' in en, '61,4 %' in de); a missing share reads as a dash."""
    symbols = locale_symbols(locale)
    if math.isnan(share):
        return MISSING
    return format_number(share * 100, digits, locale) + symbols["percent_space"] + "%"


def share_text(share: float, locale: str | None = None) -> str:
    """A part of a whole in whole percent: '63%', '<1%' for a part that would round to nothing and '>99%' for one
    that would round to all of it."""
    share = snap_noise(share)
    whole = 0 if math.isnan(share) else math.floor(share * 100 + 0.5)
    if 0 < share < 1 and whole in (0, 100):
        return ("<" if whole == 0 else ">") + format_percent(0.01 if whole == 0 else 0.99, 0, locale)
    return format_percent(share, 0, locale)


def part_text(share: float, digits: int, locale: str | None = None) -> str:
    """A share with `digits` decimals that never reads as nothing or all where it is neither: '<1%' and '>99%' in
    whole percent, else with the decimals that show it (0.04%, 99.97%)."""
    if not digits:
        return share_text(share, locale)
    share = snap_noise(share)
    for size in (share * 100, (1 - share) * 100 if 0 < share < 1 else 0.0):
        digits = places_showing(size, digits)
    return format_percent(share, digits, locale)


def format_interval(estimate: float, low: float, high: float, digits: int = 2, locale: str | None = None) -> str:
    """Format an estimate with its interval: '0.58 [0.41; 0.82]'."""
    parts = [format_number(value, digits, locale) for value in (estimate, low, high)]
    return f"{parts[0]} [{parts[1]}; {parts[2]}]"


def word(key: str, locale: str | None = None, **fields: object) -> str:
    """A caption word or sentence in the locale (tokens locales.<locale>.words), its `{fields}` filled in: the
    same texts in both packages, so a German figure never carries an English note."""
    return locale_symbols(locale)["words"][key].format(**fields)


def listed(items: Sequence[str]) -> str:
    """Items joined for a caption, comma-separated."""
    return ", ".join(items)


def count_text(count: int, locale: str | None = None) -> str:
    """'1 value' or '12 values' in the locale."""
    return word("value_one", locale) if count == 1 else word("value_many", locale, n=format_number(count, 0, locale))


def format_p(value: float, locale: str | None = None) -> str:
    """A p-value for reading: 'p < 0.001', three decimals below 0.1, two above; NaN (a test that all-equal values
    leave undefined) reads 'p not defined'."""
    if math.isnan(value):
        return word("p_undefined", locale)
    if value < 0.001:
        return f"p < {format_number(0.001, 3, locale)}"
    return f"p = {format_number(value, 3 if value < 0.1 else 2, locale)}"


def is_whole(values) -> bool:
    """Whether every value is a whole number, or one but for the float noise of the arithmetic behind it."""
    import numpy as np
    array = np.asarray(values, dtype=float)
    noise = np.minimum(10.0 ** -SNAP_DIGITS, np.abs(array) * WHOLE_NOISE)
    return bool(len(array)) and bool(np.all(np.abs(array - np.round(array)) <= noise))


def takes_halves(values, coarse: bool = False) -> bool:
    """Whether a mean of the values, and a median between two of them, keep one more decimal: those of whole numbers.
    Of whole percentages (`coarse`) only below 10%, where other percentages have a decimal too."""
    import numpy as np
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if not is_whole(array):
        return False
    return not coarse or 0 < float(np.median(np.abs(array))) < load_tokens()["study"]["digit_steps"][0]["min"]


def settled(total: float, size: float) -> float:
    """A sum without float noise: zero where its parts cancel but for the noise of adding them. `size` is the sum of
    the parts' magnitudes."""
    return 0.0 if abs(total) <= WHOLE_NOISE * size else snap_noise(total)


def places_for(size: float) -> int:
    """Decimals that give `size` (above zero) at least one unit in the last place."""
    return max(0, math.ceil(-math.log10(size) - ROUNDING_TOLERANCE))


def snap_noise(value: float) -> float:
    """`value` without float noise before it is formatted (R and numpy reach the same quantile by different
    arithmetic): rounded to ten decimals, or to more where those would round a small value away (1e-11)."""
    value = float(value)
    if not value or not math.isfinite(value):
        return value
    return round(value, max(SNAP_DIGITS, places_for(abs(value)) + SNAP_SIGNIFICANT))


def significant_places(value: float, least: int = 2) -> int:
    """Decimals that show `value` with two significant digits, at least `least` (a slope of 0.000407 is 0.00041,
    not 0.00), up to study.max_digits."""
    if not value or not math.isfinite(value):
        return least
    return capped_places(max(least, places_for(abs(value)) + 1), abs(value))


def places_showing(value: float, digits: int) -> int:
    """`digits`, or the decimals that show a value which would read as zero with them."""
    return places_for(abs(value)) if 0 < abs(value) < 0.5 * 10.0 ** -digits else digits


def given_places(value: float, most: int = GIVEN_DIGITS) -> int:
    """The fewest decimals that write a number as it was given (12.5, 25, 0.125), up to `most`; a smaller one keeps two
    significant digits."""
    value = snap_noise(value)
    if not value or not math.isfinite(value):
        return 0
    most = max(most, places_for(abs(value)) + 1)
    return next((places for places in range(most) if math.isclose(round(value, places), value, rel_tol=1e-9)), most)


def capped_places(places: int, magnitude: float) -> int:
    """`places` up to study.max_digits, unless the magnitude (above zero) needs that many to show at all: then two
    significant digits of it, so values near 1e-9 read 0.0000000012, not 0.000000."""
    most = load_tokens()["study"]["max_digits"]
    if magnitude > 0 and places_for(magnitude) >= most:
        return places_for(magnitude) + 1
    return min(places, most)


def auto_digits(values, coarse: bool = False) -> int:
    """Decimals for values and their quantiles: none for whole numbers (counts, scores), otherwise by the median
    magnitude: none from 10, one from 1, two below (tokens study.digit_steps). Values that lie close together, their
    interquartile range below 10 (study.close_spread), keep one: haemoglobin reads 12.7 and 13.3, not 13 twice, while
    ages in years stay whole. More where the interquartile range (or, without one, the magnitude) would round away, so
    1000.2 ± 0.1 and 0.0004 keep their digits, up to study.max_digits; values too small to show within it keep two
    significant digits. Percentages (from 0 to 100) and computed distances, `coarse`, stay whole from 10 unless they
    would round away. Means take one more for whole data."""
    import numpy as np
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if not len(array) or is_whole(array):
        return 0
    magnitude = float(np.median(np.abs(array)))
    rules = load_tokens()["study"]
    steps = rules["digit_steps"]
    digits = next((step["digits"] for step in steps if magnitude >= step["min"]), steps[-1]["digits"])
    low, high = np.quantile(array, [0.25, 0.75])
    spread = float(high - low) or float(array.max() - array.min())
    if spread < rules["close_spread"] * (1 - ROUNDING_TOLERANCE) and not coarse:
        digits = max(digits, rules["close_digits"])
    for size in (spread, magnitude):
        if size > 0:
            digits = max(digits, places_for(size))
    return capped_places(digits, magnitude)
