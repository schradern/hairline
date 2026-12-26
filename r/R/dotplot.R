# Dot plot with intervals, mirroring the Python dotplot(): sorted by value, labels on the left,
# the value on the right; drawn with the forest plot's geometry.

#' Dot plot with intervals
#'
#' One dot per row, largest at the top. With `low` and `high` each dot gets
#' its interval and the numbers on the right; `reference` adds a vertical line.
#'
#' @param data A data frame.
#' @param label,estimate Columns: row label and value.
#' @param low,high Interval columns, optional.
#' @param title,subtitle,caption Frame texts; the title defaults to the columns.
#' @param sort Sort by value, largest at the top.
#' @param ratio Values are ratios (log axis).
#' @param digits Decimals of the numbers; `NULL` gives two, or more for small or close values, and with `summary` lets
#'   the values' size and spread decide.
#' @param n Column holding each row's n, written after its label in the locale ("Medical (n = 1,010)").
#' @param percent `TRUE` draws shares (0.15) as percent (15), the heading naming the unit; `reference` is a share too.
#' @param order Row order instead of sorting by value.
#' @param facet Column whose values each get a block of rows under their name, each block sorted on its own.
#' @param show_n `FALSE` leaves the n out of the labels (it still counts for `min_n`).
#' @param summary Take the rows as values and draw one row per label (per block with `facet`): a centre, `"median"`
#'   or `"mean"`, with an interval that belongs to it, `"iqr"` or `"range"` with the median, `"sd"`, `"ci"` or
#'   `"range"` with the mean (`summary = c("mean", "ci")`). Each row's n is counted, written after its label and
#'   used by `min_n`; the heading names the measures and the axis takes the column's name.
#' @param compare With `summary`: columns with each row's difference against one label (`compare = "Medical"`) or
#'   the row above (`"adjacent"`), its 95% CI and p, within each block; the caption names the test (Welch's t-test
#'   with the mean, the Hodges-Lehmann shift and Wilcoxon rank-sum test with the median).
#' @param numbers Where the numbers go: beside the intervals while they keep their least width, else under each
#'   row (`"auto"`), always beside them (`"right"`), or always under each row (`"below"`).
#' @param interval What `low` and `high` are, for the heading: "95% CI" unless their columns are called q1 and q3 (or
#'   p25 and p75: "IQR") or min and max ("Range"); any other text is taken as given (`interval = "90% CI"`).
#' @inheritParams chart_option_params
#' @return A ggplot with the hairline frame.
#' @examples
#' rates <- data.frame(unit = c("Medical", "Surgical", "Cardiac"), mortality = c(0.13, 0.08, 0.06),
#'                     low = c(0.11, 0.07, 0.04), high = c(0.15, 0.10, 0.08))
#' hl_dotplot(rates, "unit", "mortality", "low", "high")
#' @export
hl_dotplot <- function(data, label, estimate, low = NULL, high = NULL, title = NULL, subtitle = NULL, caption = NULL,
                       sort = TRUE, ratio = FALSE, reference = NULL, digits = NULL, n = NULL, percent = FALSE,
                       order = NULL, min_n = NULL, x_title = NULL, highlight = NULL, facet = NULL, show_n = TRUE,
                       summary = NULL, compare = NULL, numbers = "auto", reference_legend = FALSE,
                       interval = NULL) {
  check_columns(data, list(label, estimate, low, high, n, facet))
  if (is.null(low) != is.null(high)) {
    stop(sprintf("hairline: dotplot: an interval needs both low and high; got only %s = '%s'",
                 if (is.null(low)) "high" else "low", low %||% high), call. = FALSE)
  }
  if (!is.null(interval) && is.null(low)) {
    stop("hairline: dotplot: interval names what low and high are; ",
         if (is.null(summary)) "give both columns with it" else "summary names its own", call. = FALSE)
  }
  if (isTRUE(percent)) {
    data <- dotplot_percent(data, c(estimate, low, high))
    reference <- percent_references(reference)
  }
  heading <- NULL
  shares <- FALSE
  automatic <- is.null(digits)
  raw <- data
  if (!is.null(compare) && is.null(summary)) {
    stop(paste("hairline: dotplot: compare needs summary =, so each row has the values it is compared on",
               "(summary = c(\"mean\", \"ci\"))"), call. = FALSE)
  }
  if (!is.null(summary)) {
    # Decimals as the other charts write a mean of these values: auto_digits(), one more for whole numbers and for a
    # share of yes and no.
    values <- suppressWarnings(as.numeric(data[[estimate]]))
    values <- values[!is.na(values)]
    scale <- if (isTRUE(percent)) 100 else 1
    shares <- are_shares(values / scale)
    if (automatic) {
      digits <- auto_digits(values, isTRUE(percent)) + if (shares || takes_halves(values, isTRUE(percent))) 1 else 0
    }
    found <- dotplot_summarised(data, label, estimate, list(low, high, n), facet, summary, if (shares) scale)
    data <- found$data
    low <- found$low
    high <- found$high
    n <- found$n
    heading <- found$heading
    x_title <- x_title %||% if (isTRUE(percent)) paste0(humanise(estimate), " (%)") else humanise(estimate)
  }
  has_interval <- !is.null(low) && !is.null(high)
  every_name <- unique(as.character(data[[label]]))
  valued <- dotplot_with_values(data, label, c(estimate, low, high), facet)
  kept <- dotplot_min_n(valued$data, label, n, min_n, facet)
  gone <- setdiff(every_name, as.character(kept$data[[label]]))
  order <- without_names(order, gone)
  highlight <- without_names(highlight, gone)
  arranged <- dotplot_faceted(kept$data, label, estimate, sort, order, facet)
  data <- arranged$data
  names <- as.character(data[[label]])
  compared <- dotplot_comparisons(raw, data, names, arranged$blocks, c(label, estimate, facet), compare, summary,
                                  dotplot_numbers(digits, automatic))
  data <- compared$data
  chosen <- checked_highlight(highlight, names, "dotplot")
  references <- legend_references(reference, reference_legend, "dotplot")
  if (!is.null(n)) check_numeric(data, n, "dotplot")
  if (!is.null(n) && isTRUE(show_n)) {
    # Each row its own n: with facets one name stands in several blocks.
    data[[label]] <- vapply(seq_along(names), function(row) {
      labels_with_n(names[row], stats::setNames(list(data[[n]][row]), names[row]))
    }, character(1))
  }
  if (!has_interval) {
    data$.low <- data[[estimate]]
    data$.high <- data[[estimate]]
    low <- ".low"
    high <- ".high"
  }
  name <- if (isTRUE(percent)) paste0(humanise(estimate), " (%)") else humanise(estimate)
  heading <- heading %||% if (has_interval) dotplot_interval_heading(name, interval, low, high) else name
  spec <- errors_named("dotplot", "forest", forest_spec(
    data, label, estimate, low, high, ratio = ratio, colour = lone_colour(), study_heading = humanise(label),
    effect_heading = heading, digits = digits, marker = "dot", interval = has_interval, null = NULL,
    references = option_references(references$reference, "dotplot"), axis_title = x_title,
    columns = compared$columns, numbers = check_numbers(numbers, "dotplot")
  ))
  spec$chart <- "dotplot"
  centre <- if (!is.null(summary)) check_paired(check_summary(summary, "dotplot"), "dotplot")$centre
  described <- dotplot_description(names, arranged$blocks, as.numeric(data[[estimate]]),
                                   digits %||% forest_default_digits(data, c(estimate, low, high)), percent, centre)
  if (length(chosen)) {
    for (index in seq_along(spec$rows)) {
      spec$rows[[index]]$color <- if (names[index] %in% chosen) spec$color else context_colour()
    }
  }
  if (length(arranged$blocks)) spec$rows <- dotplot_headings(spec$rows, arranged$blocks)
  plot <- ggplot2::ggplot() + ggplot2::geom_blank() +
    ggplot2::labs(title = title %||% titled("by", value = humanise(estimate), group = joined(label)),
                  subtitle = subtitle,
                  caption = with_caption(caption, c(valued$note, kept$note, shares_note(summary, shares),
                                                    compared$note)),
                  x = NULL, y = NULL) +
    theme_hairline(axes = FALSE)
  plot@meta$hairline_drawing <- function(box, measure, style) forest_drawing(spec, box, measure, style)
  plot@meta$hairline_fit_height <- TRUE
  plot@meta$hairline_description <- described
  plot@meta$hairline_reference_legend <- references$labels
  plot
}

# The writers of a difference between rows, in the decimals of the rows' own estimates. As Python's dot_numbers().
dotplot_numbers <- function(digits, automatic) {
  writer <- function(places) function(value) hl_format_number(value, places)
  places <- digits %||% 2
  list(quantile = writer(places), mean = writer(places),
       closer = if (automatic) function(more, means) writer(places + more))
}

# With `compare`: each row's delta and p within its block as two text columns, the columns for the forest layout and
# the caption note naming the test; otherwise the rows as they are. As Python's dot_comparisons().
dotplot_comparisons <- function(raw, data, names, blocks, columns, compare, summary, numbers) {
  if (is.null(compare)) return(list(data = data, columns = character(), note = NULL))
  label <- columns[1]
  estimate <- columns[2]
  facet <- if (length(columns) > 2) columns[3]
  blocked <- if (length(blocks)) blocks else rep("", length(names))
  keys <- paste0(blocked, "\u001f", names)
  within <- if (is.null(facet)) rep("", nrow(raw)) else as.character(raw[[facet]])
  labels <- as.character(raw[[label]])
  values <- stats::setNames(lapply(seq_along(keys), function(index) {
    found <- suppressWarnings(as.numeric(raw[[estimate]][within == blocked[index] & labels == names[index]]))
    found[!is.na(found)]
  }), keys)
  rows <- lapply(seq_along(keys), function(index) list(name = keys[index], section = blocked[index], pairs = list()))
  compared <- section_comparisons(rows, values, compare, check_summary(summary, "dotplot"), numbers,
                                  "dotplot", stats::setNames(names, keys))
  data$.hairline_difference <- vapply(compared$rows, function(row) row$pairs[[1]][2], character(1))
  data$.hairline_p <- vapply(compared$rows, function(row) row$pairs[[2]][2], character(1))
  headings <- stats::setNames(c(".hairline_difference", ".hairline_p"),
                              c(word("interval", name = word("difference")), "p"))
  list(data = data, columns = headings, note = compared$note)
}

# One row per label (per block and label with `facet`), in the order labels first appear: the centre as the
# estimate, the interval's ends and n; with the columns to read them from and the heading naming them. As Python's
# summarised().
dotplot_summarised <- function(data, label, estimate, given, facet, summary, yes) {
  marks <- check_paired(check_summary(summary, "dotplot"), "dotplot")
  if (any(!vapply(given, is.null, logical(1)))) {
    stop(paste("hairline: dotplot: summary computes each row's centre, interval and n from the values; leave out",
               "low, high and n"), call. = FALSE)
  }
  check_labels(data, c(label, facet), "dotplot")
  check_numeric(data, estimate, "dotplot")
  keys <- if (is.null(facet)) as.character(data[[label]]) else
    paste(as.character(data[[facet]]), as.character(data[[label]]), sep = "\r")
  rows <- lapply(unique(keys), function(key) {
    part <- data[keys == key, , drop = FALSE]
    values <- as.numeric(stats::na.omit(part[[estimate]]))
    if (!length(values)) return(NULL)
    found <- if (is.null(yes)) summary_values(values) else dotplot_share_summary(values, yes)
    name <- as.character(part[[label]][1])
    if (!is.null(marks$interval) && marks$interval %in% c("sd", "ci") &&
        !is.finite(interval_of(found, marks$interval)[1])) {
      stop(sprintf("hairline: dotplot: '%s' has one value, and an %s needs two or more; min_n = 2 leaves such rows out",
                   name, toupper(marks$interval)), call. = FALSE)
    }
    ends <- if (is.null(marks$interval)) rep(found[[marks$centre]], 2) else interval_of(found, marks$interval)
    row <- data.frame(name, found[[marks$centre]], ends[1], ends[2], found$n)
    names(row) <- c(label, estimate, ".hairline_low", ".hairline_high", ".hairline_n")
    if (!is.null(facet)) row[[facet]] <- part[[facet]][1]
    row
  })
  heading <- if (is.null(marks$interval)) word(marks$centre) else
    word("summary_heading", centre = word(marks$centre), interval = word(summary_legend_words[[marks$interval]]))
  list(data = do.call(rbind, Filter(Negate(is.null), rows)),
       low = if (!is.null(marks$interval)) ".hairline_low", high = if (!is.null(marks$interval)) ".hairline_high",
       n = ".hairline_n", heading = heading)
}

# The rows' names for a caption: "East \u00b7 B" where facets repeat a label. As Python's row_names().
dotplot_row_names <- function(data, label, facet) {
  names <- as.character(data[[label]])
  if (is.null(facet) || !length(names)) names else paste(as.character(data[[facet]]), names, sep = " \u00b7 ")
}

# Rows with a value in every one of `columns` (the estimate and its limits) and the caption note naming the others: a
# row without one has no place on the axis. No row with values is an error. As Python's rows_with_values().
dotplot_with_values <- function(data, label, columns, facet = NULL) {
  present <- stats::complete.cases(data[, columns, drop = FALSE])
  if (!any(present)) {
    stop(sprintf("hairline: dotplot: no values to draw; every row misses its '%s' or a limit", columns[1]),
         call. = FALSE)
  }
  missing <- dotplot_row_names(data[!present, , drop = FALSE], label, facet)
  list(data = data[present, , drop = FALSE],
       note = if (length(missing)) word("not_shown_missing", items = listed(missing)))
}

# `order` or `highlight` without the names whose every row is left out; they name real rows, so a typo is still
# refused.
without_names <- function(names, left_out) {
  if (is.null(names) || !length(left_out)) return(names)
  kept <- names[!as.character(names) %in% left_out]
  if (length(kept)) kept else NULL
}

# Rows whose own `n` reaches `min_n`, and the caption note naming the others; `min_n` needs the n column. As Python's
# rows_with_min_n().
dotplot_min_n <- function(data, label, n, min_n, facet = NULL) {
  if (is.null(min_n)) return(list(data = data, note = NULL))
  if (is.null(n)) stop("hairline: dotplot: min_n needs n =, the column holding each row's n", call. = FALSE)
  check_numeric(data, n, "dotplot")
  counts <- as.integer(data[[n]])
  rows <- stats::setNames(lapply(counts, function(count) rep(1, count)), dotplot_row_names(data, label, facet))
  list(data = data[counts >= min_n, , drop = FALSE], note = drop_small(rows, min_n, "dotplot")$note)
}

# The rows in `order` when given, else largest first when sorted, else as given. As Python's ordered_rows().
dotplot_ordered <- function(data, label, estimate, sort, order) {
  if (!is.null(order)) {
    names <- ordered_names(data[[label]], order, "dotplot", label)
    return(data[match(names, as.character(data[[label]])), , drop = FALSE])
  }
  if (sort) data[order(-data[[estimate]], seq_len(nrow(data))), , drop = FALSE] else data
}

# The rows, block after block when faceted (each block ordered on its own), and each row's block. As Python's
# faceted_rows().
dotplot_faceted <- function(data, label, estimate, sort, order, facet) {
  if (is.null(facet)) return(list(data = dotplot_ordered(data, label, estimate, sort, order), blocks = character()))
  parts <- lapply(unique(as.character(data[[facet]])), function(block) {
    rows <- data[as.character(data[[facet]]) == block, , drop = FALSE]
    present <- as.character(order)[as.character(order) %in% as.character(rows[[label]])]
    dotplot_ordered(rows, label, estimate, sort, if (is.null(order)) NULL else present)
  })
  data <- do.call(rbind, parts)
  list(data = data, blocks = as.character(data[[facet]]))
}

# A heading row before the first row of each block. As Python's with_headings().
dotplot_headings <- function(rows, blocks) {
  found <- list()
  for (index in seq_along(rows)) {
    if (index == 1 || blocks[index] != blocks[index - 1]) {
      found[[length(found) + 1]] <- list(heading = blocks[index], study = blocks[index],
                                         cells = rep(list(""), length(rows[[index]]$cells)),
                                         effect_text = "", weight_text = "")
    }
    found[[length(found) + 1]] <- rows[[index]]
  }
  found
}

# References are shares, as the values are: 0.1 is the line at 10%. One above 1 was written in percent before 0.7 and
# is taken so until then, with a warning. As Python's percent_references().
percent_references <- function(reference) {
  if (is.null(reference)) return(NULL)
  option_references(reference, "dotplot")
  old <- unname(reference[abs(reference) > 1])
  if (length(old)) {
    warn_deprecated("dotplot", "reference", sprintf(
      paste("with percent = TRUE a reference is a share, as the values are: write %s for %s%%; values above 1 stop",
            "working in hairline %s"), format(old[1] / 100), format(old[1]), deprecation_removed_in))
  }
  reference[] <- ifelse(abs(reference) > 1, reference, snap_noise(reference * 100))
  reference
}

# Shares as percent: each named column x 100.
dotplot_percent <- function(data, columns) {
  check_numeric(data, columns, "dotplot")
  warn_percent(data, columns[1], "dotplot")
  for (column in columns) data[[column]] <- data[[column]] * 100
  data
}

# summary_values() of yes and no, with a yes of 1 or of 100 (percent). As Python's share_summary().
dotplot_share_summary <- function(values, yes) {
  found <- summary_values(values / yes, shares = TRUE)
  numbers <- setdiff(names(found), "n")
  found[numbers] <- lapply(found[numbers], function(value) value * yes)
  found
}

# Column names that say what an interval is, compared without case, spaces and signs.
dotplot_interval_columns <- c("q1 q3" = "iqr", "p25 p75" = "iqr", "q25 q75" = "iqr", "min max" = "range",
                              "minimum maximum" = "range")

# "Rate (%) [95% CI]": the interval as named, as its columns say, else a 95% CI. As Python's interval_heading().
dotplot_interval_heading <- function(name, interval, low, high) {
  plain <- paste(gsub("[^[:alnum:]]", "", tolower(c(low, high))), collapse = " ")
  if (is.null(interval) && plain %in% names(dotplot_interval_columns)) {
    interval <- word(dotplot_interval_columns[[plain]])
  }
  if (is.null(interval)) word("interval", name = name) else word("summary_heading", centre = name, interval = interval)
}
