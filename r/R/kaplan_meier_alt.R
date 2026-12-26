# The description of Kaplan–Meier curves for their alt text: each group's median as the panel header writes it, or
# where the curve stays above half, the share still without the event at its last time; and the log-rank p where the
# chart shows one, labelled as the panel header labels it. Mirrors the Python package's charts/kaplan_meier_alt.py.

# Header stats naming the log-rank test, in English or in the session's locale. As Python's is_log_rank().
km_is_log_rank <- function(labels) {
  startsWith(tolower(labels), "log-rank") | startsWith(tolower(labels), tolower(word("km_log_rank")))
}

# A curve's median, or "not reached (62% at 24)" with the survival at its last time. As Python's median_part().
km_alt_median <- function(table, digits, time_digits) {
  median <- km_median(table)
  if (!is.null(median)) return(hl_format_number(median, digits))
  last <- nrow(table)
  word("km_not_reached", share = hl_format_percent(table$survival[last], digits = 0),
       time = hl_format_number(table$time[last], time_digits))
}

km_usual_level <- 0.95

# "Bands: 95% CI.": the level of the intervals drawn (a fit can hold another than 95%); NULL without a band. The
# `chart` itself names a level only where it is not the usual one. As Python's band_note().
km_band_note <- function(estimates, chart = FALSE) {
  drawn <- Filter(function(estimate) any(is.finite(estimate$table$low)), estimates)
  levels <- sort(unique(vapply(drawn, function(estimate) round(estimate$level %||% km_usual_level, 6), numeric(1))),
                 decreasing = TRUE)
  if (!length(levels) || (chart && identical(levels, km_usual_level))) return(NULL)
  texts <- vapply(levels, function(level) {
    hl_format_percent(level, if (is_whole(level * 100)) 0 else 1)
  }, character(1))
  word("km_bands", level = paste(texts, collapse = " / "))
}

# "Kaplan–Meier curve. Median: ICU 9.1; Ward not reached (62% at 24). Log-rank: p = 0.003. Bands: 95% CI." Groups are
# named only where the chart has several; the p is the log-rank one among the panel header's numbers, with its label. As
# Python's kaplan_meier_description().
kaplan_meier_description <- function(estimates, grouped, stats) {
  tables <- lapply(estimates, `[[`, "table")
  digits <- median_digits(tables)
  times <- unlist(lapply(tables, `[[`, "time"))
  time_digits <- auto_digits(times[times > 0])
  medians <- vapply(estimates, function(estimate) {
    found <- km_alt_median(estimate$table, digits, time_digits)
    if (grouped) paste(estimate$name, found) else found
  }, character(1))
  tests <- stats[km_is_log_rank(names(stats) %||% rep("", length(stats)))]
  findings <- c(word("km_medians", medians = paste(medians, collapse = "; ")),
                if (length(tests)) word("km_test", label = names(tests)[1], value = tests[[1]]),
                km_band_note(estimates))
  alt_described("kind_kaplan_meier", paste(findings, collapse = " "))
}
