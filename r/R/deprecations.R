# Arguments on their way out: each still works until hairline 0.7, with a warning that names the way to write it now,
# once per session for each chart and argument (R repeats a warning on every call, unlike Python's warnings filter).
# As Python's deprecations.py.

deprecation_removed_in <- "0.7"

warn_deprecated <- function(chart, key, message) {
  id <- paste(chart, key)
  if (id %in% hairline_state$deprecations) return(invisible())
  hairline_state$deprecations <- c(hairline_state$deprecations, id)
  warning(structure(class = c("hairline_deprecation", "warning", "condition"),
                    list(message = sprintf("hairline: %s: %s", chart, message), call = NULL)))
}

# The value of an argument that has a new name: the new one, else the old one with a warning. Both at once is an
# error, as they would disagree.
renamed_argument <- function(chart, old, new, old_value, new_value) {
  if (is.null(old_value)) return(new_value)
  if (!is.null(new_value)) {
    stop(sprintf("hairline: %s: give %s = alone; %s = is its old name", chart, new, old), call. = FALSE)
  }
  warn_deprecated(chart, old, sprintf("%s = is now %s =; %s = stops working in hairline %s", old, new, old,
                                      deprecation_removed_in))
  old_value
}

# `show_n` as given; not given, the current default (no n) with a warning that it changes.
default_show_n <- function(chart, show_n) {
  if (!is.null(show_n)) return(isTRUE(show_n))
  warn_deprecated(chart, "show_n", sprintf(paste("from hairline %s it writes each group's n by default, as raincloud",
                                                 "and dot plot do; pass show_n = FALSE to keep this figure as it is,",
                                                 "or show_n = TRUE"), deprecation_removed_in))
  FALSE
}
