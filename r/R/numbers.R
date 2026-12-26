# Locale-aware number formatting shared with the Python package.

locale_symbols <- function(locale) {
  locales <- hl_tokens()$locales
  locale <- locale %||% (hl_settings()$locale %||% hl_tokens()$default_locale)
  if (!locale %in% names(locales)) {
    stop(sprintf("hairline: unknown locale '%s'; available locales: %s", locale,
                 paste(sort(names(locales)), collapse = ", ")), call. = FALSE)
  }
  locales[[locale]]
}

group_thousands <- function(integer_part, separator) {
  groups <- character()
  while (nchar(integer_part) > 3) {
    groups <- c(substring(integer_part, nchar(integer_part) - 2), groups)
    integer_part <- substring(integer_part, 1, nchar(integer_part) - 3)
  }
  paste(c(integer_part, groups), collapse = separator)
}
rounding_tolerance <- 1e-9
snap_digits <- 10
snap_significant <- 6
significant_digits <- 15
# Float noise of a computed whole number, as a share of it (0.35 * 60 is 20.999999999999996).
whole_noise <- 1e-12
# Decimals of a number written as it was given (a dose of 0.125).
given_digits <- 3
missing_text <- "\u2013"

# `magnitude` (zero or more) with `digits` decimals, halves rounded up in decimal. The value is read to the 15
# significant digits a double holds, so float noise beyond them does not decide (8.649999999999999 is 8.65, the
# stored 8.645 is a half) and exact values stay exact at any size (1,000,000,000 and 999,999,999,999.4). Digits past
# the fifteenth read as zeros, as in the Python package.
fixed_text <- function(magnitude, digits) {
  parts <- strsplit(sprintf("%.*e", significant_digits - 1L, magnitude), "e", fixed = TRUE)[[1]]
  mantissa <- sub(".", "", parts[1], fixed = TRUE)
  keep <- as.integer(parts[2]) + 1L + digits
  units <- if (keep >= significant_digits) {
    paste0(mantissa, strrep("0", keep - significant_digits))
  } else if (keep < 0) {
    "0"
  } else {
    kept <- if (keep > 0) as.numeric(substr(mantissa, 1, keep)) else 0
    up <- as.integer(substr(mantissa, keep + 1L, keep + 1L)) >= 5
    sprintf("%.0f", kept + up)
  }
  units <- sub("^0+(?=[0-9])", "", units, perl = TRUE)
  if (digits == 0) return(units)
  units <- paste0(strrep("0", max(0, digits + 1 - nchar(units))), units)
  paste0(substr(units, 1, nchar(units) - digits), ".", substring(units, nchar(units) - digits + 1))
}


# Decimals for a quantile: of small whole numbers (below 10, where whole numbers get no decimals by
# study.digit_steps), one that falls between two of them keeps one more: a median score of 2.5, not 3. Larger ones
# round as usual (an age quartile of 55.5 reads 56).
quantile_places <- function(value, digits, whole) {
  snapped <- round(value, 10)
  small <- abs(snapped) < hl_tokens()$study$digit_steps$min[1]
  if (whole && small && snapped != round(snapped)) digits + 1 else digits
}

#' Format numbers, percentages and intervals
#'
#' Fixed decimals, locale separators (`"en"` or `"de"`) and a true minus sign.
#'
#' @param value,share,estimate,low,high Numbers; `share` is a proportion (0.614 for 61.4 %).
#' @param digits Decimal places.
#' @param locale `"en"`, `"de"`, or `NULL` for the active setting.
#' @return A character string.
#' @examples
#' hl_format_number(1234.5, 1)
#' hl_format_number(-0.25, 2, locale = "de")
#' hl_format_percent(0.125, 1)
#' hl_format_interval(0.62, 0.41, 0.94)
#' @export
hl_format_number <- function(value, digits = 1, locale = NULL) {
  if (length(value) != 1) {
    stop(sprintf("hairline: hl_format_number formats one number; got %d (use vapply() for several)", length(value)),
         call. = FALSE)
  }
  symbols <- locale_symbols(locale)
  if (is.na(value)) return(missing_text)
  if (is.infinite(value)) return(paste0(if (value < 0) symbols$minus else "", "\u221e"))
  text <- fixed_text(abs(value), as.integer(digits))
  parts <- strsplit(text, ".", fixed = TRUE)[[1]]
  body <- group_thousands(parts[1], symbols$thousands)
  if (length(parts) > 1) body <- paste0(body, symbols$decimal, parts[2])
  is_negative <- value < 0 && grepl("[1-9]", text)
  paste0(if (is_negative) symbols$minus else "", body)
}

# The short-scale unit (bn, tn, ...) to write numbers as large as these in: the largest the locale has that the
# largest finite value reaches, once it has `numbers.compact_from` digits' worth (10^9); NULL below that.
number_unit <- function(values, locale = NULL) {
  values <- abs(as.numeric(values))
  largest <- max(c(0, values[is.finite(values)]))
  if (largest < 10^hl_tokens()$numbers$compact_from) return(NULL)
  units <- locale_symbols(locale)$magnitudes
  reached <- which(largest >= 10^units$power)
  if (!length(reached)) return(NULL)
  last <- max(reached)
  list(scale = 10^units$power[last], suffix = units$suffix[last])
}

# `value` in `unit` ("1.2 tn", "1,2 Bio."), where a full number would run past an axis or a bar; zero, and any value
# when there is no unit, as hl_format_number() writes it.
format_compact <- function(value, digits, unit, locale = NULL) {
  if (is.null(unit) || is.na(value) || value == 0 || !is.finite(value)) return(hl_format_number(value, digits, locale))
  paste0(hl_format_number(value / unit$scale, digits, locale), "\u00a0", unit$suffix)
}

#' @rdname hl_format_number
#' @export
hl_format_percent <- function(share, digits = 1, locale = NULL) {
  if (is.na(share)) return(missing_text)
  paste0(hl_format_number(share * 100, digits, locale), locale_symbols(locale)$percent_space, "%")
}

# A part of a whole in whole percent: "63%", "<1%" for a part that would round to nothing and ">99%" for one that would
# round to all of it. As Python's share_text().
share_text <- function(share, locale = NULL) {
  if (is.na(share)) return(hl_format_percent(share, 0, locale))
  share <- snap_noise(share)
  whole <- floor(share * 100 + 0.5)
  if (share > 0 && share < 1 && whole %in% c(0, 100)) {
    return(paste0(if (whole == 0) "<" else ">", hl_format_percent(if (whole == 0) 0.01 else 0.99, 0, locale)))
  }
  hl_format_percent(share, 0, locale)
}

# A share with `digits` decimals that never reads as nothing or all where it is neither: "<1%" and ">99%" in whole
# percent, else with the decimals that show it (0.04%, 99.97%).
part_text <- function(share, digits, locale = NULL) {
  if (is.na(share) || digits == 0) return(share_text(share, locale))
  share <- snap_noise(share)
  rest <- if (share > 0 && share < 1) 1 - share else 0
  for (size in c(share, rest) * 100) digits <- places_showing(size, digits)
  hl_format_percent(share, digits, locale)
}

#' @rdname hl_format_number
#' @export
hl_format_interval <- function(estimate, low, high, digits = 2, locale = NULL) {
  if (length(estimate) != 1 || length(low) != 1 || length(high) != 1) {
    stop("hairline: hl_format_interval formats one estimate with its interval; use mapply() for several",
         call. = FALSE)
  }
  parts <- vapply(c(estimate, low, high), hl_format_number, character(1), digits = digits, locale = locale)
  sprintf("%s [%s; %s]", parts[1], parts[2], parts[3])
}

# Whether every value is a whole number, or one but for the float noise of the arithmetic behind it.
is_whole <- function(values) {
  length(values) > 0 && isTRUE(all(abs(values - round(values)) <= pmin(10^-snap_digits, abs(values) * whole_noise)))
}

# Whether a mean of the values, and a median between two of them, keep one more decimal: those of whole numbers. Of
# whole percentages (`coarse`) only below 10%, where other percentages have a decimal too.
takes_halves <- function(values, coarse = FALSE) {
  values <- values[is.finite(values)]
  if (!is_whole(values)) return(FALSE)
  magnitude <- stats::median(abs(values))
  !coarse || (magnitude > 0 && magnitude < hl_tokens()$study$digit_steps$min[1])
}

# Sums without float noise: zero where their parts cancel but for the noise of adding them. `size` is the sum of the
# parts' magnitudes.
settled <- function(total, size) ifelse(abs(total) <= whole_noise * size, 0, snap_noise(total))

# Decimals that give `size` (above zero) at least one unit in the last place.
places_for <- function(size) max(0, ceiling(-log10(size) - rounding_tolerance))

# `values` without float noise before they are formatted (R and numpy reach the same quantile by different
# arithmetic): rounded to ten decimals, or to more where those would round a small value away (1e-11).
snap_noise <- function(values) {
  if (!length(values)) return(values)
  places <- rep(snap_digits, length(values))
  small <- is.finite(values) & values != 0
  places[small] <- pmax(snap_digits, pmax(0, ceiling(-log10(abs(values[small])) - rounding_tolerance)) +
                          snap_significant)
  round(values, places)
}

# Decimals that show `value` with two significant digits, at least `least` (a slope of 0.000407 is 0.00041, not
# 0.00), up to study.max_digits.
significant_places <- function(value, least = 2) {
  if (!is.finite(value) || value == 0) return(least)
  capped_places(max(least, places_for(abs(value)) + 1), abs(value))
}

# `digits`, or the decimals that show a value which would read as zero with them.
places_showing <- function(value, digits) {
  if (is.na(value) || value == 0 || abs(value) >= 0.5 * 10^-digits) digits else places_for(abs(value))
}

# The fewest decimals that write a number as it was given (12.5, 25, 0.125), up to `most`; a smaller one keeps two
# significant digits.
given_places <- function(value, most = given_digits) {
  value <- snap_noise(value)
  if (!is.finite(value) || value == 0) return(0)
  most <- max(most, places_for(abs(value)) + 1)
  for (places in seq_len(most) - 1) {
    if (abs(round(value, places) - value) <= rounding_tolerance * abs(value)) return(places)
  }
  most
}

# `places` up to study.max_digits, unless the magnitude (above zero) needs that many to show at all: then two
# significant digits of it, so values near 1e-9 read 0.0000000012, not 0.000000.
capped_places <- function(places, magnitude) {
  most <- hl_tokens()$study$max_digits
  if (magnitude > 0 && places_for(magnitude) >= most) return(places_for(magnitude) + 1)
  min(places, most)
}

# Decimals for values and their quantiles: none for whole numbers (counts, scores), otherwise by the median magnitude
# (tokens study.digit_steps). Values that lie close together, their interquartile range below 10 (study.close_spread),
# keep one: haemoglobin reads 12.7 and 13.3, not 13 twice, while ages in years stay whole. More where the
# interquartile range (or, without one, the magnitude) would round away, so 1000.2 +/- 0.1 and 0.0004 keep their
# digits, up to study.max_digits; values too small to show within it keep two significant digits. Percentages (from
# 0 to 100) and computed distances, `coarse`, stay whole from 10 unless they would round away. Means take one more for
# whole data.
auto_digits <- function(values, coarse = FALSE) {
  values <- values[is.finite(values)]
  if (!length(values) || is_whole(values)) return(0)
  magnitude <- stats::median(abs(values))
  rules <- hl_tokens()$study
  steps <- rules$digit_steps
  digits <- steps$digits[nrow(steps)]
  for (index in rev(seq_len(nrow(steps)))) if (magnitude >= steps$min[index]) digits <- steps$digits[index]
  limits <- stats::quantile(values, c(0.25, 0.75), names = FALSE)
  spread <- limits[2] - limits[1]
  if (spread == 0) spread <- max(values) - min(values)
  if (spread < rules$close_spread * (1 - rounding_tolerance) && !coarse) digits <- max(digits, rules$close_digits)
  for (size in c(spread, magnitude)) if (size > 0) digits <- max(digits, places_for(size))
  capped_places(digits, magnitude)
}

# A caption word or sentence in the locale (tokens locales.<locale>.words), its `{fields}` filled in: the same texts
# in both packages, so a German figure never carries an English note.
word <- function(key, locale = NULL, ...) {
  text <- locale_symbols(locale)$words[[key]]
  if (is.null(text)) stop(sprintf("hairline: no locale word '%s'", key), call. = FALSE)
  fields <- list(...)
  for (name in names(fields)) text <- gsub(paste0("{", name, "}"), as.character(fields[[name]]), text, fixed = TRUE)
  text
}

# Items joined for a caption, comma-separated.
listed <- function(items) paste(items, collapse = ", ")

# "1 value" or "12 values" in the locale (count_text() in the Python package).
value_count_text <- function(count, locale = NULL) {
  if (count == 1) word("value_one", locale) else word("value_many", locale, n = hl_format_number(count, 0, locale))
}

# The fewest decimals that write `value` exactly (0.5, 25), up to the axis maximum.
exact_places <- function(value) {
  for (places in seq(0, max_axis_digits - 1)) if (abs(round(value, places) - value) <= 1e-12) return(places)
  max_axis_digits
}

# fixed_text() for many magnitudes at once: the same digits, from one sprintf() over all of them.
fixed_texts <- function(magnitudes, digits) {
  scientific <- sprintf("%.*e", significant_digits - 1L, magnitudes)
  mantissas <- sub(".", "", sub("e.*$", "", scientific), fixed = TRUE)
  keep <- as.integer(sub("^.*e", "", scientific)) + 1L + digits
  units <- character(length(magnitudes))
  long <- keep >= significant_digits
  units[long] <- paste0(mantissas[long], strrep("0", keep[long] - significant_digits))
  units[keep < 0] <- "0"
  middle <- !long & keep >= 0
  if (any(middle)) {
    kept <- ifelse(keep[middle] > 0, suppressWarnings(as.numeric(substr(mantissas[middle], 1, keep[middle]))), 0)
    up <- as.integer(substr(mantissas[middle], keep[middle] + 1L, keep[middle] + 1L)) >= 5
    units[middle] <- sprintf("%.0f", kept + up)
  }
  units <- sub("^0+(?=[0-9])", "", units, perl = TRUE)
  if (digits == 0) return(units)
  units <- paste0(strrep("0", pmax(0, digits + 1 - nchar(units))), units)
  paste0(substr(units, 1, nchar(units) - digits), ".", substring(units, nchar(units) - digits + 1))
}

# group_thousands() for many integer parts at once.
group_thousands_all <- function(integer_parts, separator) {
  if (!length(integer_parts)) return(character())
  vapply(integer_parts, group_thousands, character(1), separator = separator, USE.NAMES = FALSE)
}

# hl_format_number() for a vector: the same text for each value, written in one pass. Thousands are grouped per
# value only where a value has them.
format_numbers <- function(values, digits = 1, locale = NULL) {
  symbols <- locale_symbols(locale)
  texts <- rep(missing_text, length(values))
  infinite <- !is.na(values) & is.infinite(values)
  texts[infinite] <- paste0(ifelse(values[infinite] < 0, symbols$minus, ""), "\u221e")
  finite <- !is.na(values) & !infinite
  if (!any(finite)) return(texts)
  text <- fixed_texts(abs(values[finite]), as.integer(digits))
  point <- regexpr(".", text, fixed = TRUE)
  whole <- ifelse(point > 0, substr(text, 1, point - 1L), text)
  wide <- nchar(whole) > 3
  whole[wide] <- group_thousands_all(whole[wide], symbols$thousands)
  body <- ifelse(point > 0, paste0(whole, symbols$decimal, substring(text, point + 1L)), whole)
  negative <- values[finite] < 0 & grepl("[1-9]", text)
  texts[finite] <- paste0(ifelse(negative, symbols$minus, ""), body)
  texts
}

# hl_format_percent() for a vector of shares.
format_percents <- function(shares, digits = 1, locale = NULL) {
  texts <- paste0(format_numbers(shares * 100, digits, locale), locale_symbols(locale)$percent_space, "%")
  texts[is.na(shares)] <- missing_text
  texts
}
