# Small-multiple time series with two levels of detail; mirrors the Python timeseries().

# Trailing mean of the values present in each window, as in the Python package; NA where a window has none.
rolling_mean <- function(values, window) {
  vapply(seq_along(values), function(index) {
    present <- values[max(1, index - window + 1):index]
    present <- present[!is.na(present)]
    if (length(present)) mean(present) else NA_real_
  }, numeric(1))
}

check_window <- function(window) {
  if (!is.numeric(window) || length(window) != 1 || is.na(window) || window < 1 || window != round(window)) {
    stop(sprintf("hairline: timeseries: window must be a whole number of 1 or more; got %s",
                 paste(format(window), collapse = ", ")), call. = FALSE)
  }
}

# The threshold as given: 12.5, not 13, which other values would reach.
threshold_text <- function(threshold, percent) {
  if (percent) return(hl_format_percent(threshold, given_places(threshold * 100)))
  hl_format_number(threshold, given_places(threshold))
}

# Rows with a place on the x axis: numbers and dates as they are, text as the dates (2025, 2025-01, 2025-01-31,
# 2025-01-31T10:00) or numbers it writes. Other text has no order the chart could know, so it is refused; rows without
# an x are left out with a warning. As Python's with_axis_values().
with_axis_values <- function(data, x) {
  placed <- data[!is.na(data[[x]]), , drop = FALSE]
  if (!nrow(placed)) stop(sprintf("hairline: timeseries: '%s' is missing in every row", x), call. = FALSE)
  if (nrow(placed) < nrow(data)) {
    warning(sprintf("hairline: timeseries: %d of %d rows have no '%s' and are left out", nrow(data) - nrow(placed),
                    nrow(data), x), call. = FALSE)
  }
  if (is.character(placed[[x]]) || is.factor(placed[[x]])) placed[[x]] <- text_axis_values(placed[[x]], x)
  placed
}

text_axis_values <- function(values, x) {
  text <- trimws(as.character(values))
  dated <- !is.na(full_iso_text(text))
  if (all(dated)) return(study_iso_dates(text, x))
  numbers <- suppressWarnings(as.numeric(text))
  if (!anyNA(numbers)) return(numbers)
  stop(sprintf(paste("hairline: timeseries: '%s' has '%s', which is neither a number nor an ISO date (2025-01-31);",
                     "convert it first, e.g. as.Date(data$%s, format = \"%%d.%%m.%%Y\")"), x,
               text[!dated & is.na(numbers)][1], x), call. = FALSE)
}

# Several rows at one x are averaged for the rolling mean, which is what the reader sees first.
warn_repeated <- function(data, x) {
  repeated <- max(table(data$.group, as.numeric(data$.x)))
  if (repeated > 1) {
    warning(sprintf(paste("hairline: timeseries: up to %d rows share one '%s'; the rolling mean averages them first.",
                          "Use by = for a panel per group, or summary = to show their centre and spread"), repeated, x),
            call. = FALSE)
  }
}

# The trailing mean at each row's x: rows that share one are averaged first, so it does not depend on their order.
rolling_at <- function(xs, values, window) {
  places <- match(xs, unique(xs))
  means <- vapply(split(values, places), function(here) {
    if (all(is.na(here))) NA_real_ else mean(here, na.rm = TRUE)
  }, numeric(1))
  rolling_mean(unname(means), window)[places]
}

one_row_per_x <- function(rows) rows[!duplicated(rows[c(".group", ".x")]), , drop = FALSE]

prepared_series <- function(data, x, y, by, order, window) {
  groups <- chart_groups(data, by, order, "timeseries")
  if (!is.null(by)) data <- data[as.character(data[[by]]) %in% groups, , drop = FALSE]
  # A frame of its own (.x, .y, .group, .mean), so a data column with one of those names is never overwritten.
  frame <- data.frame(.x = data[[x]], .y = data[[y]],
                      .group = factor(if (is.null(by)) rep("", nrow(data)) else as.character(data[[by]]),
                                      levels = groups))
  frame <- frame[order(frame$.group, frame$.x, frame$.y), , drop = FALSE]
  frame$.mean <- unlist(lapply(split(frame, frame$.group), function(rows) rolling_at(rows$.x, rows$.y, window)),
                        use.names = FALSE)
  frame
}

# A band's or event's position on the x axis: a date (or ISO text) on a date or time axis, a number otherwise.
as_axis_value <- function(value, data_x, key) {
  shown <- if (is.character(value)) sprintf("'%s'", value) else paste(format(value), collapse = ", ")
  if (inherits(data_x, c("Date", "POSIXct"))) {
    parsed <- if (length(value) != 1 || is.numeric(value)) NA else tryCatch({
      if (inherits(data_x, "Date")) as.Date(value) else as.POSIXct(value, tz = attr(data_x, "tzone") %||% "")
    }, error = function(error) NA)
    if (is.na(parsed)) {
      stop(sprintf("hairline: timeseries: %s %s is not a date; the x axis holds dates, such as '2024-03-10'", key,
                   shown), call. = FALSE)
    }
    return(parsed)
  }
  if (!is.numeric(value) || length(value) != 1 || !is.finite(value)) {
    stop(sprintf("hairline: timeseries: %s %s is not a number; the x axis holds numbers", key, shown), call. = FALSE)
  }
  value
}

panel_frame <- function(values, panels, groups) {
  targets <- panels %||% groups
  data.frame(values[rep(1, length(targets)), , drop = FALSE], .group = factor(targets, levels = groups),
             row.names = NULL)
}

mark_layers <- function(bands, events, data_x, groups) {
  settings <- hl_settings()
  layers <- list()
  for (band in bands) {
    frame <- panel_frame(data.frame(xmin = as_axis_value(band$start, data_x, "band start"),
                                    xmax = as_axis_value(band$end, data_x, "band end")), band$panels, groups)
    band_layer <- ggplot2::geom_rect(data = frame, ggplot2::aes(xmin = .data$xmin, xmax = .data$xmax),
                                     ymin = -Inf, ymax = Inf, fill = settings$neutral$band, inherit.aes = FALSE)
    band_layer$hairline_decoration <- TRUE
    layers[[length(layers) + 1]] <- band_layer
  }
  width <- pt_to_linewidth(hl_tokens()$reference$width * settings$base_size)
  for (event in events) {
    frame <- panel_frame(data.frame(xintercept = as_axis_value(event$x, data_x, "event x")), event$panels, groups)
    layers[[length(layers) + 1]] <- ggplot2::geom_vline(data = frame, ggplot2::aes(xintercept = .data$xintercept),
                                                        colour = settings$neutral$muted, linetype = "13",
                                                        linewidth = width)
  }
  layers
}

series_layers <- function(data, x, y, raw, colours) {
  lines <- hl_tokens()$lines
  base <- hl_settings()$base_size
  layers <- list()
  if (raw) {
    raw_layer <- ggplot2::geom_line(ggplot2::aes(.data[[x]], .data[[y]], colour = .data$.group),
                                    linewidth = pt_to_linewidth(lines$secondary * base),
                                    alpha = lines$secondary_opacity)
    raw_layer$hairline_secondary <- TRUE
    layers[[1]] <- raw_layer
  }
  c(layers, list(ggplot2::geom_line(ggplot2::aes(.data[[x]], .data$.mean, colour = .data$.group), data = one_row_per_x,
                                    linewidth = pt_to_linewidth(lines$data * base)),
                 ggplot2::scale_colour_manual(values = colours, guide = "none")))
}

period_mean_layer <- function(data, y) {
  means <- stats::aggregate(data[[y]], list(.group = data$.group), mean, na.rm = TRUE)
  ggplot2::geom_hline(data = means, ggplot2::aes(yintercept = .data$x), colour = hl_settings()$neutral$muted,
                      linetype = "32",
                      linewidth = pt_to_linewidth(hl_tokens()$reference$width * hl_settings()$base_size))
}

timeseries_legend <- function(raw, period_mean, bands, raw_label, mean_label, threshold_legend, marks = NULL) {
  neutral <- hl_settings()$neutral
  items <- if (raw) list(list(kind = "thin", colour = neutral$ink, label = raw_label)) else list()
  centre <- if (is.null(marks)) list(list(kind = "line", colour = neutral$ink, label = mean_label))
  items <- c(items, centre %||% summary_series_legend(marks))
  if (period_mean) {
    items[[length(items) + 1]] <- list(kind = "dash", colour = neutral$muted, label = word("period_mean"))
  }
  if (!is.null(threshold_legend)) {
    items[[length(items) + 1]] <- list(kind = "dash", colour = hl_tokens()$reference$color, label = threshold_legend)
  }
  if (length(bands) && !is.null(bands[[1]]$label)) {
    items[[length(items) + 1]] <- list(kind = "band", colour = neutral$band, label = bands[[1]]$label)
  }
  hl_legend(items)
}

headers_for <- function(plot, data, y, stats, percent, threshold, share_label, key, key_panels, qualifiers, title,
                        digits = NULL, every = data[[y]]) {
  shares <- are_shares(every)
  labels <- c(share_above = share_label, stats::setNames(vapply(stat_names, stat_label, character(1)), stat_names))
  for (name in levels(data$.group)) {
    emphasise <- !is.null(key) && (is.null(key_panels) || name %in% key_panels)
    values <- data[[y]][data$.group == name]
    plot <- plot + hl_panel_header(panel = if (nzchar(name)) name, name = if (nzchar(name)) name else title,
                                   qualifier = if (nzchar(name)) qualifiers[[name]],
                                   stats = panel_stats(values, stats, percent, threshold, share_label, shares, digits,
                                                       every),
                                   key = if (emphasise) unname(labels[key] %||% key) else NULL)
  }
  plot
}

# An incomplete period on the x axis: a year ("2021") or a date on a date axis, a number otherwise; it reaches to the
# next year, day or number.
partial_span <- function(key, values) {
  if (!inherits(values, c("Date", "POSIXct"))) {
    start <- as.numeric(key)
    if (is.na(start)) stop(sprintf("hairline: timeseries: partial names '%s', which is not an x value", key),
                           call. = FALSE)
    return(c(start - 0.5, start + 0.5))
  }
  dated <- inherits(values, "Date")
  as_moment <- function(text) if (dated) as.Date(text) else as.POSIXct(text, tz = attr(values, "tzone") %||% "UTC")
  if (grepl("^[0-9]{4}$", key)) return(c(as_moment(paste0(key, "-01-01")),
                                         as_moment(paste0(as.integer(key) + 1, "-01-01"))))
  start <- as_moment(key)
  if (is.na(start)) stop(sprintf("hairline: timeseries: partial names '%s', which is not a date", key), call. = FALSE)
  c(start, start + if (dated) 1 else 86400)
}

# Incomplete periods drawn lighter: a veil of the surface colour over the data there, as bars of an incomplete year
# are drawn lighter.
partial_layer <- function(partial, values) {
  if (!length(partial)) return(list())
  spans <- lapply(names(partial), partial_span, values = values)
  frame <- data.frame(xmin = do.call(c, lapply(spans, `[`, 1)), xmax = do.call(c, lapply(spans, `[`, 2)))
  list(static_layer(ggplot2::geom_rect(data = frame, ggplot2::aes(xmin = .data$xmin, xmax = .data$xmax),
                                       ymin = -Inf, ymax = Inf, fill = hl_settings()$neutral$surface,
                                       alpha = 1 - hl_tokens()$partial$opacity, colour = NA, inherit.aes = FALSE)))
}

#' Small-multiple time series with two levels of detail
#'
#' One panel per group: raw values as a thin line under a trailing rolling
#' mean in the group's entity colour, with key numbers in the panel headers,
#' and optional period mean, threshold, highlighted periods and events.
#'
#' @param data A data frame.
#' @param x,y,by Column names: time (numbers, dates or ISO text such as `"2025-01-31"`), value and the grouping
#'   (one panel per group).
#' @param title,subtitle,caption Frame texts.
#' @param window Rolling-mean window in values, not days (trailing, partial windows at the start): a gap in the
#'   dates does not end it, and rows that share an `x` are averaged into one value first.
#' @param raw Draw the raw values.
#' @param period_mean Draw each panel's mean as a dashed line.
#' @param percent Values are shares; label axis and key numbers as percentages.
#' @param threshold,threshold_label,threshold_legend Reference line, its label and legend entry.
#' @param stats Key numbers: any of `"mean"`, `"median"`, `"iqr"`, `"range"`, `"sd"`, `"ci"`, `"n"` and
#'   `"share_above"` (with `threshold`).
#' @param summary Summarise the values at each x instead of drawing them under a rolling mean: the centre as the
#'   line, its interval as a band in the series' colour (`c("median", "iqr")`, `c("mean", "ci")`,
#'   `c("mean", "sd")`; `"range"` with either), both named in the legend.
#' @param share_label Label of the `"share_above"` key number.
#' @param key,key_panels The key number to emphasise and the panels to emphasise it in.
#' @param highlight Panels to keep in colour; the others become context grey.
#' @param qualifiers Named list of qualifier texts per group, e.g. bed counts.
#' @param bands List of `list(start, end, label)` highlighted periods.
#' @param events List of `list(x, label)` event markers.
#' @param order Group order; defaults to the order of appearance.
#' @param raw_label,mean_label Legend labels of the two lines.
#' @param colors Named colours for this chart only, e.g. `c(Male = "#0a6ddd")`; they override the colour set
#'   for the number of groups and are not remembered for other charts.
#'   A ramp name such as `"blues"` colours ordered groups light to dark, in the chart's order.
#' @param partial Incomplete periods and what they hold, e.g. `c("2021" = "2 months")` (a year, a date or an x
#'   value): drawn lighter and named in the caption.
#' @param color_by Colour the panels by a coarser column.
#' @param dimension What the groups are, so their colours keep off the slots another dimension holds.
#' @param clip,clip_stats As in [hl_spread()]: values beyond the limit are not drawn and the caption says so; the
#'   key numbers use every value unless `clip_stats`.
#' @param digits Decimals of the key numbers, the tooltips and the alt text (a mean of whole numbers takes one more);
#'   by default the values' size and spread decide.
#' @inheritParams chart_option_params
#' @return A ggplot with the hairline frame; [hl_save()] writes it at the `"double"` size (174 mm) unless told
#'   otherwise, as the Python package does.
#' @examples
#' set.seed(1)
#' occupancy <- data.frame(date = rep(as.Date("2025-01-01") + 0:89, 2),
#'                         unit = rep(c("Unit A", "Unit B"), each = 90),
#'                         share = pmin(1, c(0.8 + stats::rnorm(90, 0, 0.05),
#'                                           0.7 + stats::rnorm(90, 0, 0.05))))
#' hl_timeseries(occupancy, "date", "share", by = "unit", percent = TRUE, threshold = 0.9,
#'               threshold_label = "90 %")
#' @export
hl_timeseries <- function(data, x, y, by = NULL, title = NULL, subtitle = NULL, caption = NULL, window = 7, raw = TRUE,
                          period_mean = FALSE, percent = FALSE, threshold = NULL, threshold_label = NULL,
                          threshold_legend = NULL, stats = c("mean", "median"), share_label = NULL, key = NULL,
                          key_panels = NULL, highlight = NULL, qualifiers = list(), bands = list(), events = list(),
                          order = NULL, raw_label = NULL, mean_label = NULL, colors = NULL, partial = NULL,
                          color_by = NULL, dimension = NULL, clip = NULL, clip_stats = FALSE, x_title = NULL,
                          y_title = NULL, reference = NULL, key_title = NULL, summary = NULL,
                          reference_legend = FALSE, digits = NULL) {
  check_digits(digits, "timeseries")
  check_columns(data, list(x, y, by, color_by))
  marks <- timeseries_summary(summary)
  if (length(partial) && is.null(names(partial))) {
    stop("hairline: timeseries: partial needs names, such as c(\"2021\" = \"2 months\")", call. = FALSE)
  }
  caption <- with_caption(caption, partial_caption(partial))
  source <- data
  title <- title %||% if (is.null(by)) titled("over_time", value = humanise(y)) else
    titled("by", value = humanise(y), group = joined(by))
  check_window(window)
  check_present(data, y, "timeseries")
  check_numeric(data, y, "timeseries")
  if (percent) warn_percent(data, y, "timeseries")
  data <- with_axis_values(data, x)
  counted <- prepared_series(data, x, y, by, order, window)
  # The values of the groups drawn, clipped ones included, decide the limits, the caption and the decimals.
  every <- counted$.y[!is.na(counted$.y)]
  limits <- clip_limits(every, clip, "timeseries")
  caption <- with_caption(caption, clip_caption(every, limits, clip, clip_stats, percent = percent))
  caption <- with_caption(caption, shares_note(list(marks, stats), are_shares(every)))
  if (is.null(marks)) warn_repeated(counted, x)
  data[[y]][!is.na(data[[y]]) & (data[[y]] < limits[1] | data[[y]] > limits[2])] <- NA
  data <- prepared_series(data, x, y, by, order, window)
  if (clip_stats) counted <- data
  x <- ".x"
  y <- ".y"
  colours <- if (is.null(by)) stats::setNames(single_colour(colors, "timeseries"), levels(data$.group)) else
    series_colours(levels(data$.group), source, by, color_by, colors, dimension, "timeseries")$palette
  share_label <- share_label %||% paste("\u2265", if (is.null(threshold)) "" else threshold_text(threshold, percent))
  # Set decimals reach the tooltips and the alt text too; what they write is a mean.
  mean_digits <- if (!is.null(digits)) digits + takes_halves(every * if (percent) 100 else 1, percent)
  plot <- ggplot2::ggplot(data) + mark_layers(bands, events, data[[x]], levels(data$.group))
  if (period_mean) plot <- plot + period_mean_layer(data, y)
  shown <- if (is.null(marks)) series_layers(data, x, y, raw, colours) else summary_series_layers(data, marks, colours)
  plot <- plot + shown + partial_layer(partial, data[[x]]) +
    ggplot2::facet_wrap(~.group, ncol = 1) +
    ggplot2::labs(title = title, subtitle = subtitle, caption = caption, x = NULL, y = NULL) + theme_hairline() +
    timeseries_legend(raw && is.null(marks), period_mean, bands, raw_label %||% word("raw_values"),
                      mean_label %||% word("rolling_mean", window = hl_format_number(window, 0)), threshold_legend,
                      marks)
  if (percent) plot <- plot + scale_y_hairline(percent = TRUE)
  if (!is.null(threshold)) plot <- plot + hl_reference(y = threshold, label = threshold_label)
  if (!is.null(highlight)) plot <- plot + hl_highlight(panels = highlight)
  notes <- lapply(events, function(event) {
    list(x = as_axis_value(event$x, data[[x]], "event x"), label = event$label, panels = event$panels)
  })
  plot@meta$hairline_notes <- Filter(function(note) !is.null(note$label), notes)
  plot <- headers_for(plot, counted, y, stats, percent, threshold, share_label, key, key_panels, qualifiers, title,
                      digits, every)
  # Panels in rows across the page, as the Python package's default size.
  plot@meta$hairline_size <- "double"
  plot <- chart_options(plot, "timeseries", x_title = x_title, y_title = y_title, reference = reference,
                        reference_legend = reference_legend,
                        key_title = key_title)
  groups <- levels(data$.group)
  lines <- lapply(groups, function(group) timeseries_alt_line(data[data$.group == group, , drop = FALSE], marks))
  plot@meta$hairline_description <- timeseries_description(groups, lines, percent, mean_digits)
  if (!is.null(digits)) plot@meta$hairline_chart_digits <- list(percent = percent, digits = mean_digits)
  plot
}
