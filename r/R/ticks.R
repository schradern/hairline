# Tick positions shared with the Python package: 3 to 6 'nice' breaks; the data may pass the outer
# breaks by at most 10 % of the break range, and zero is preferred when the data starts near it.

# A range this small beside its values is float noise: a flat series, not one that rises.
range_noise <- 1e-12

# The range, or, where every value is the same, a quarter of the value on either side. As Python's padded_range().
padded_range <- function(low, high) {
  if (high - low > range_noise * max(abs(low), abs(high))) return(c(low, high))
  pad <- if (low != 0) abs(low) * 0.25 else 1
  c(low - pad, high + pad)
}

break_variants <- function(low, high, step, rules, wants_zero) {
  start <- floor(low / step + 1e-9) * step
  end <- ceiling(high / step - 1e-9) * step
  options <- list()
  for (first in c(start, start + step)) {
    for (last in c(end, end - step)) {
      extent <- last - first
      faces_zero <- wants_zero && ((low >= 0 && first > low + 1e-12) || (high <= 0 && last < high - 1e-12))
      if (extent > 0 && !faces_zero && first - low <= rules$overshoot_low * extent + 1e-12 &&
            high - last <= rules$overshoot_high * extent + 1e-12) {
        options[[length(options) + 1]] <- c(first, last)
      }
    }
  }
  unique(options)
}

misfit <- function(low, high, start, end, wants_zero) {
  floor_value <- if (wants_zero && low > 0) min(low, 0) else low
  ceiling_value <- if (wants_zero && high < 0) max(high, 0) else high
  empty <- max(0, floor_value - start) + max(0, end - ceiling_value)
  overshoot <- max(0, start - low) + max(0, high - end)
  round(max(empty, overshoot) / (end - start), 9)
}

near_zero <- function(low, high) {
  (low <= 0 && 0 <= high) || (low > 0 && low <= 0.5 * high) || (high < 0 && high >= 0.5 * low)
}

key_less <- function(key, other) {
  for (index in seq_along(key)) {
    if (key[index] != other[index]) return(key[index] < other[index])
  }
  FALSE
}

# Ticks an axis aims for on a panel of its own (fewer on a narrow plot or in a grid of panels).
ticks_target <- 5

nice_breaks <- function(low, high, target = ticks_target, whole = FALSE) {
  if (low > high) {
    stop(sprintf("hairline: nice_breaks got low %s is above high %s; pass the range in order",
                 format(low), format(high)), call. = FALSE)
  }
  rules <- hl_tokens()$ticks
  range <- padded_range(low, high)
  magnitude <- floor(log10(range[2] - range[1]))
  wants_zero <- near_zero(range[1], range[2])
  best <- NULL
  for (exponent in (magnitude - 1):(magnitude + 1)) {
    for (multiplier in rules$multipliers) {
      step <- multiplier * 10^exponent
      if (whole && (step < 1 || step != round(step))) next
      for (option in break_variants(range[1], range[2], step, rules, wants_zero)) {
        count <- round((option[2] - option[1]) / step) + 1
        if (count < rules$min || count > rules$max) next
        misses_zero <- wants_zero && !(option[1] <= 0 && 0 <= option[2])
        fit <- misfit(range[1], range[2], option[1], option[2], wants_zero)
        key <- c(abs(count - target), as.numeric(misses_zero), fit, option[2] - option[1], -step)
        if (is.null(best) || key_less(key, best$key)) best <- list(key = key, start = option[1], step = step,
                                                                   count = count)
      }
    }
  }
  if (is.null(best) && whole) return(seq(floor(range[1]), ceiling(range[2])))
  signif(best$start + (seq_len(best$count) - 1) * best$step, 10)
}

# The breaks, widened to any data that passes them. `margin` (a share of the break range) keeps marks with a size,
# such as points, whole: data within it of an outer break widens the axis by it. As Python's axis_limits().
axis_limits <- function(low, high, breaks, margin = 0) {
  pad <- margin * (breaks[length(breaks)] - breaks[1])
  c(min(low - pad, breaks[1]), max(high + pad, breaks[length(breaks)]))
}

# Ticks by day and by clock are counted from this Monday, so weeks start on Mondays and hours at midnight. Moments are
# seconds since 1970 in the axis' own clock, read as UTC.
first_monday <- 4 * 86400
fewest_date_ticks <- 3
most_date_ticks <- 7

as_clock <- function(seconds) as.POSIXct(seconds, origin = "1970-01-01", tz = "UTC")

# First days of months in [low, high] whose month is aligned to January in steps of `step`.
month_starts <- function(low, high, step) {
  first <- as.Date(format(as_clock(low), "%Y-%m-01"))
  days <- seq(first, as.Date(format(as_clock(high), "%Y-%m-01")), by = "month")
  days <- days[(as.integer(format(days, "%m")) - 1) %% step == 0]
  seconds <- as.numeric(days) * 86400
  seconds[seconds >= low & seconds <= high]
}

# Moments in [low, high] every `step` seconds, counted from a Monday's midnight.
even_moments <- function(low, high, step) {
  first <- ceiling((low - first_monday) / step)
  count <- floor((high - first_monday) / step) - first + 1
  if (count <= 0 || count > most_date_ticks) return(numeric())
  first_monday + (first + seq_len(count) - 1) * step
}

# The option with 3 to 7 ticks closest to `target` (ties: the later one, with the larger step).
closest_ticks <- function(options, target) {
  best <- NULL
  for (option in options) {
    if (length(option) < fewest_date_ticks || length(option) > most_date_ticks) next
    if (is.null(best) || abs(length(option) - target) <= abs(length(best) - target)) best <- option
  }
  best
}

# Ticks of a date axis: months aligned to January, years when those are too many, days when they are too few, and clock
# times for less than three days. `daily`: the data are whole days, which clock times would not serve. As Python's
# date_breaks().
date_breaks <- function(low, high, daily, target = 5) {
  rules <- hl_tokens()$ticks
  months <- lapply(rules$month_steps, month_starts, low = low, high = high)
  januaries <- months[[length(months)]]
  years <- as.integer(format(as_clock(januaries), "%Y"))
  options <- list(months, lapply(rules$year_steps, function(step) januaries[years %% step == 0]),
                  lapply(rules$day_steps * 86400, even_moments, low = low, high = high),
                  if (!daily) lapply(rules$second_steps, even_moments, low = low, high = high))
  for (steps in options) {
    found <- closest_ticks(steps, target)
    if (!is.null(found)) return(found)
  }
  days <- options[[3]][[1]]
  if (length(days)) days else low
}

# "2025" at January, otherwise the month's short name in the locale.
month_label <- function(days, locale = NULL) {
  months <- locale_symbols(locale)$months
  month <- as.integer(format(days, "%m"))
  ifelse(month == 1, format(days, "%Y"), months[month])
}

# "3 Mar", "3. M\u00e4r".
day_label <- function(days, locale = NULL) {
  words <- locale_symbols(locale)
  months <- words$months[as.integer(format(days, "%m"))]
  mapply(function(day, month) sub("{month}", month, sub("{day}", day, words$day_month, fixed = TRUE), fixed = TRUE),
         as.character(as.integer(format(days, "%d"))), months, USE.NAMES = FALSE)
}

# Month ticks as months (the year at January), day ticks as days, clock times with the day at midnight. As Python's
# date_labels().
date_labels <- function(seconds, locale = NULL) {
  labels <- rep(NA_character_, length(seconds))
  shown <- is.finite(seconds)
  moments <- as_clock(seconds[shown])
  if (!length(moments)) return(labels)
  midnight <- format(moments, "%H:%M:%S") == "00:00:00"
  labels[shown] <- if (length(moments) > 1 && all(midnight) && all(format(moments, "%d") == "01")) {
    month_label(moments, locale)
  } else {
    shape <- if (any(format(moments, "%S") != "00")) "%H:%M:%S" else "%H:%M"
    ifelse(midnight, day_label(moments, locale), format(moments, shape))
  }
  labels
}

# Whether an x axis' numbers are calendar years: whole, within 1900 to 2100, and more than one. A year is written
# without a thousands separator. As Python's are_years().
are_years <- function(values) {
  if (!is.numeric(values)) return(FALSE)
  values <- values[is.finite(values)]
  if (!length(values)) return(FALSE)
  limits <- hl_tokens()$ticks$year_range
  all(values == round(values)) && limits[1] <= min(values) && min(values) < max(values) && max(values) <= limits[2]
}
