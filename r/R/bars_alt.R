# The description of a bar chart for its alt text: its highest and lowest bars, as their labels write them. Mirrors
# the Python package's charts/bars_alt.py.

# A bar's name from its parts (its panel, its category and its group), each once (a facet by the groups names them
# once): "Surgery · ICU · 2025", as the captions name a facet's rows. The separator is written here, not kept in a
# constant, so it stays UTF-8 whatever locale the package was installed in.
bar_alt_name <- function(parts) paste(unique(parts), collapse = " \u00b7 ")

# The sum of the values; missing when none has one.
bar_alt_amount <- function(values) {
  known <- values[!is.na(values)]
  if (length(known)) settled(sum(known), sum(abs(known))) else NA_real_
}

# Each bar of a panel as a row of `name`, `value` and `text` (the value as written), in reading order: category,
# then group. A stack without shares is one bar, its total, as its label above it.
bar_alt_entries <- function(parts, category, by, groups, options, faceted) {
  table <- parts$table
  numbers <- bar_numbers(table, category, options)
  write <- function(amount, percent) bar_label(amount, percent, numbers$digits, numbers$unit)
  labels <- as.character(table[[category]])
  members <- if (is.null(by)) NULL else as.character(table[[by]])
  prefix <- if (faceted) as.character(parts$facet) else character()
  entries <- list()
  entry <- function(name, amount, percent) {
    list(name = bar_alt_name(name), value = amount, text = write(amount, percent))
  }
  for (name in parts$names) {
    rows <- labels %in% name
    if (options$stacked && is.null(options$divide)) {
      entries[[length(entries) + 1]] <- entry(c(prefix, name), bar_alt_amount(table$.value[rows]), FALSE)
      next
    }
    total <- bar_alt_amount(if (identical(options$divide, "category")) table$.value[rows] else table$.value)
    for (group in groups) {
      cell <- if (is.null(by)) rows else rows & members %in% group
      # A combination counted rows lack is a bar of zero; elsewhere it has none (completed_cells()).
      if (!any(cell) && (isTRUE(options$value_given) || options$stacked || identical(by, category))) next
      amount <- if (any(cell)) bar_alt_amount(table$.value[cell]) / (if (is.null(options$divide)) 1 else total) else 0
      entries[[length(entries) + 1]] <- entry(c(prefix, name, if (!is.null(by)) group), amount, options$percent)
    }
  }
  entries
}

# "Bar chart. Highest: …; lowest: …." over every panel. As Python's bars_description().
bars_description <- function(panels, category, by, groups, options, faceted) {
  entries <- unlist(lapply(panels, bar_alt_entries, category = category, by = by, groups = groups, options = options,
                           faceted = faceted), recursive = FALSE)
  values <- vapply(entries, function(entry) as.numeric(entry$value), numeric(1))
  alt_described("kind_bars", alt_extremes(vapply(entries, `[[`, "", "name"), values,
                                          vapply(entries, `[[`, "", "text")))
}
