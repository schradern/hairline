# Input checks and data preparation shared by the chart functions.

# `columns` as a list keeps an argument given two names apart from two arguments.
check_columns <- function(data, columns) {
  check_frame(data)
  for (column in columns) {
    if (length(column) > 1) {
      stop(sprintf(paste("hairline: a column argument takes one column's name; got %s. To compare several columns,",
                         "stack them first, e.g. with tidyr::pivot_longer(), and name the two new columns"),
                   listed(as.character(column))), call. = FALSE)
    }
    if (!is.null(column) && !column %in% names(data)) {
      known <- paste(setdiff(names(data), attr(data, "hairline_counted")), collapse = ", ")
      stop(sprintf("hairline: column '%s' is not in the data; columns: %s", column, known), call. = FALSE)
    }
  }
}

check_frame <- function(data) {
  if (is.data.frame(data)) return(invisible())
  stop(sprintf("hairline: the data must be a data frame with one row per observation; got %s; %s", class(data)[1],
               if (inherits(data, "table")) "as.data.frame(data) makes one, with the counts in 'Freq'" else
                 "as.data.frame(data) or data.frame(...) makes one"), call. = FALSE)
}

# More than `keep` entries: the `keep - 1` largest stay in given order, the rest sum into `other` ("Other" in the
# locale). An entry already named `other` always joins the rest, so the chart never shows two of them.
fold_other <- function(labels, values, keep = 7, other = NULL) {
  other <- other %||% word("other")
  if (length(labels) <= keep) return(list(labels = labels, values = values))
  candidates <- which(labels != other)
  kept <- sort(candidates[order(-values[candidates], candidates)][seq_len(keep - 1)])
  list(labels = c(labels[kept], other), values = c(values[kept], sum(values[-kept])))
}

humanise <- function(name) {
  words <- trimws(gsub("[_.]", " ", name))
  paste0(toupper(substr(words, 1, 1)), substring(words, 2))
}

# Column names as words in a title: "ward", "ward and arm", "a, b and c" ("und" in de). As Python's joined().
joined <- function(names) {
  names <- gsub("_", " ", names)
  if (length(names) == 1) return(names)
  paste(paste(names[-length(names)], collapse = ", "), word("and"), names[length(names)])
}

# A default title in the session's locale: titled("by", value = "Stay", group = "ward") reads "Stay by ward". As
# Python's titled().
titled <- function(kind, ...) word(paste0("title_", kind), NULL, ...)

# A label inside a title, lower-cased where the locale writes nouns in lower case; a German noun keeps its capital.
lowered <- function(text) if (isTRUE(locale_symbols(NULL)$lowercase_labels)) tolower(text) else text

# Raw rows count one each when no value column is given; the count takes a name no data column has (Count, else
# Rows, else Row count, else numbered; in the locale), so it never overwrites one.
with_counts <- function(data, value) {
  if (!is.null(value)) return(list(data = data, value = value))
  count <- word("count_column")
  candidates <- c(count, word("count_rows"), word("count_row_count"), paste(count, seq_len(ncol(data)) + 1L))
  name <- candidates[!candidates %in% names(data)][1]
  data[[name]] <- rep(1, nrow(data))
  attr(data, "hairline_counted") <- name  # a message about the reader's columns leaves it out
  list(data = data, value = name)
}

formula_sides <- function(formula) {
  list(left = formula[[2]], right = if (length(formula) > 2) all.vars(formula[[3]]) else character())
}

# Every row names its group; a missing label would become a group called "NA" or lose its rows.
check_labels <- function(data, columns, chart) {
  for (column in columns) {
    missing <- which(is.na(data[[column]]))
    if (length(missing)) {
      stop(sprintf(paste("hairline: %s: '%s' is missing in row %d; every row needs a name there: fill it",
                         "(e.g. 'Unknown') or drop the row"), chart, column, missing[1]), call. = FALSE)
    }
  }
}

# Something to draw: at least one row with a value.
check_present <- function(data, column, chart) {
  if (!any(!is.na(data[[column]]))) {
    stop(sprintf("hairline: %s: no values to draw; '%s' is empty or missing in every row", chart, column),
         call. = FALSE)
  }
}

# percent = TRUE reads shares, so 45 would be 4,500 %: a median far above 1 is most likely percent already. A warning
# only, as an occupancy above 100 % is real.
warn_percent <- function(data, columns, chart) {
  for (column in columns) {
    middle <- stats::median(abs(as.numeric(data[[column]])), na.rm = TRUE)
    if (!is.na(middle) && middle > hl_tokens()$study$percent_median) {
      warning(sprintf(paste("hairline: %s: percent = TRUE reads '%s' as shares (0.12 is 12%%), but its median is %s;",
                            "divide it by 100, or leave out percent"), chart, column, format(middle, digits = 6)),
              call. = FALSE)
    }
  }
}

# Decimals as a whole number of 0 or more; NULL leaves them to the values.
check_digits <- function(digits, chart) {
  whole <- is.numeric(digits) && length(digits) == 1 && is.finite(digits) && digits >= 0 && digits == round(digits)
  if (!is.null(digits) && !whole) {
    stop(sprintf("hairline: %s: digits must be a whole number of 0 or more; got %s", chart,
                 paste(format(digits), collapse = ", ")), call. = FALSE)
  }
}

# Groups as text: a factor's present levels in their order, otherwise in order of first appearance.
group_names <- function(values) {
  present <- unique(as.character(values[!is.na(values)]))
  if (is.factor(values)) return(levels(values)[levels(values) %in% present])
  present
}

# A chart built from another's parts (a dot plot from the forest's rows) reports their input errors under its own
# name, the one the caller typed.
errors_named <- function(chart, part, code) {
  prefix <- sprintf("hairline: %s:", part)
  tryCatch(code, error = function(error) {
    message <- conditionMessage(error)
    if (identical(chart, part) || !startsWith(message, prefix)) stop(error)
    stop(paste0("hairline: ", chart, ":", substring(message, nchar(prefix) + 1)), call. = FALSE)
  })
}

# The groups in `order`, which may only name groups in the data; with `complete`, the groups it leaves out follow in
# data order (flows need every node), otherwise they are left out. `known` gives the groups of the whole data when
# `values` are one facet's: a group the facet lacks is then skipped there rather than refused.
ordered_names <- function(values, order, chart, column, complete = FALSE, known = NULL) {
  names <- group_names(values)
  if (!length(order)) return(names)
  wanted <- as.character(order)
  repeated <- unique(wanted[duplicated(wanted)])
  if (length(repeated)) {
    stop(sprintf("hairline: %s: order names '%s' more than once; each group is drawn once", chart, repeated[1]),
         call. = FALSE)
  }
  valid <- known %||% names
  unknown <- setdiff(wanted, valid)
  if (length(unknown)) {
    stop(sprintf("hairline: %s: order names '%s', which is not a group in '%s'; groups: %s", chart, unknown[1],
                 column, paste(valid, collapse = ", ")), call. = FALSE)
  }
  wanted <- intersect(wanted, names)
  if (complete) c(wanted, setdiff(names, wanted)) else wanted
}

# The groups a chart draws: labels checked, then `order` or the data's own order.
chart_groups <- function(data, by, order, chart) {
  if (is.null(by)) return("")
  check_labels(data, by, chart)
  ordered_names(data[[by]], order, chart, by)
}

# Rows with a value, and the node names (those in `order` first, the rest in data order). Missing names, negative
# values and flows from a node to itself are refused: a ring or a baseline cannot draw a self-flow.
flow_rows <- function(data, source, target, value, chart, order) {
  check_columns(data, c(source, target, value))
  check_labels(data, c(source, target), chart)
  check_numeric(data, value, chart)
  rows <- data[!is.na(data[[value]]), , drop = FALSE]
  negative <- which(rows[[value]] < 0)
  if (length(negative)) {
    stop(sprintf("hairline: %s: %s \u2013 %s has a negative value (%s); flows need values of zero or more", chart,
                 rows[[source]][negative[1]], rows[[target]][negative[1]], format(rows[[value]][negative[1]])),
         call. = FALSE)
  }
  selves <- which(as.character(rows[[source]]) == as.character(rows[[target]]) & rows[[value]] > 0)
  if (length(selves)) {
    stop(sprintf(paste("hairline: %s: %s \u2192 %s flows to itself; %s draws flows between different",
                       "groups, so leave those rows out"), chart, rows[[source]][selves[1]], rows[[source]][selves[1]],
                 chart), call. = FALSE)
  }
  if (!any(rows[[value]] > 0)) {
    stop(sprintf("hairline: %s: no flows above zero to draw in '%s'", chart, value), call. = FALSE)
  }
  pairs <- as.vector(rbind(as.character(data[[source]]), as.character(data[[target]])))
  list(rows = rows, names = ordered_names(pairs, order, chart, paste0(source, "' or '", target), complete = TRUE))
}

# Measurements are numbers; text or dates in a value column get a message rather than a failed calculation.
check_numeric <- function(data, columns, chart) {
  for (column in columns) {
    if (!is.numeric(data[[column]]) || inherits(data[[column]], c("Date", "POSIXt", "difftime"))) {
      stop(sprintf("hairline: %s: '%s' holds %s values; it needs numbers%s", chart, column,
                   class(data[[column]])[1], decimal_comma_hint(data[[column]])), call. = FALSE)
    }
    check_finite(data, column, chart)
  }
}

# How to read a column whose text is numbers with a decimal comma ("12,4"); empty for other text.
decimal_comma_hint <- function(values) {
  texts <- as.character(values[!is.na(values)])
  commas <- grepl("^\\s*[-\u2212]?[0-9]+,[0-9]+\\s*$", texts)
  if (!length(texts) || mean(commas) <= 0.5) return("")
  sprintf(". They are written with a decimal comma ('%s'): read the file with read.csv2() or dec = \",\"",
          texts[commas][1])
}

# An infinite value has no place on an axis, in a sum or a share; missing values are left out elsewhere.
check_finite <- function(data, column, chart) {
  values <- data[[column]]
  if (!is.numeric(values) || inherits(values, c("Date", "POSIXt", "difftime"))) return(invisible())
  infinite <- which(is.infinite(values))
  if (length(infinite)) {
    stop(sprintf("hairline: %s: '%s' is infinite in row %d; correct the value or leave the row out", chart, column,
                 infinite[1]), call. = FALSE)
  }
}

# A key per combination of labels that no two different combinations share, whatever characters the labels hold:
# each label with its length in front ("1:A2:BC" for A and BC). Vectorised over rows.
combination_key <- function(...) {
  parts <- lapply(list(...), as.character)
  do.call(paste0, lapply(parts, function(part) paste0(nchar(part, type = "chars"), ":", part)))
}

# Names for a caption: the first few, and how many more there are. As Python's name_list().
name_list <- function(names) {
  shown <- hl_tokens()$study$caption_names
  if (length(names) <= shown + 1) return(listed(names))
  word("more_names", names = listed(names[seq_len(shown)]), n = length(names) - shown)
}

# What missing values keep off a chart, for its caption, from a data frame of `name`, `missing` and `rows` per mark:
# marks without any value are not shown, and those that sum or describe only some of their rows are incomplete. As
# Python's missing_notes().
missing_notes <- function(cells) {
  if (is.null(cells) || !nrow(cells)) return(NULL)
  empty <- cells$name[cells$missing > 0 & cells$missing == cells$rows]
  partly <- cells[cells$missing > 0 & cells$missing < cells$rows, , drop = FALSE]
  items <- vapply(seq_len(nrow(partly)), function(row) {
    word("incomplete_item", name = partly$name[row], missing = hl_format_number(partly$missing[row], 0),
         n = hl_format_number(partly$rows[row], 0))
  }, character(1))
  with_caption(NULL, c(if (length(empty)) word("not_shown_missing", items = name_list(empty)),
                       if (length(items)) word("incomplete", items = name_list(items))))
}

# `name`, `missing` and `rows` per combination of `keys`, in order of first appearance: "2025 \u00b7 Unit A". As
# Python's missing_cells().
missing_cells <- function(values, keys, between = " \u00b7 ") {
  keys <- lapply(keys, as.character)
  names <- vapply(seq_along(values), function(row) {
    paste(unique(vapply(keys, `[`, character(1), row)), collapse = between)
  }, character(1))
  cells <- factor(names, levels = unique(names))
  data.frame(name = levels(cells), missing = as.numeric(tapply(is.na(values), cells, sum)),
             rows = as.numeric(table(cells)))
}

# The groups (a named list) that have a value, and the caption note naming the others. As Python's
# groups_with_values().
groups_with_values <- function(groups, chart, value) {
  empty <- lengths(groups) == 0
  if (all(empty)) {
    stop(sprintf("hairline: %s: no values to draw; '%s' is empty or missing in every row", chart, value), call. = FALSE)
  }
  list(groups = groups[!empty], note = names_missing(names(groups)[empty]))
}

names_missing <- function(names) {
  if (length(names)) missing_notes(data.frame(name = names, missing = 1, rows = 1))
}

# The caption note naming slices without a value, and those that add up only some of their rows.
slices_missing <- function(data, levels, value) {
  missing_notes(missing_cells(data[[value]], lapply(levels, function(level) data[[level]])))
}

flows_missing <- function(data, columns, value) {
  missing_notes(missing_cells(data[[value]], lapply(columns, function(column) data[[column]]), " \u2192 "))
}
