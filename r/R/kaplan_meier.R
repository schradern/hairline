# Kaplan–Meier curves, mirroring the Python kaplan_meier(): step curves with bands and censor
# ticks, medians and user statistics in the panel header, the number at risk under the x-axis.

km_from_fit <- function(fit) {
  strata <- if (is.null(fit$strata)) stats::setNames(length(fit$time), "") else fit$strata
  ends <- cumsum(strata)
  lapply(seq_along(strata), function(index) {
    rows <- (ends[index] - strata[index] + 1):ends[index]
    list(name = sub("^[^=]*=", "", names(strata)[index]), total = fit$n[index],
         level = fit$conf.int %||% km_usual_level,
         delayed = km_delayed_entry(fit$n.risk[rows], fit$n.event[rows], fit$n.censor[rows], fit$n[index]),
         table = data.frame(time = fit$time[rows], at_risk = fit$n.risk[rows], events = fit$n.event[rows],
                            censored = fit$n.censor[rows], survival = fit$surv[rows],
                            # a fit without intervals (conf.type = "none") draws its curve without a band
                            low = if (is.null(fit$lower)) NA_real_ else fit$lower[rows],
                            high = if (is.null(fit$upper)) NA_real_ else fit$upper[rows]))
  })
}

# Whether people entered after time 0 (start-stop data): the number at risk then grows between times, or starts below
# the group's size. A survfit keeps no entry times, so the number at risk between its times is not known.
km_delayed_entry <- function(at_risk, events, censored, total) {
  expected <- c(total, utils::head(at_risk - events - censored, -1))
  any(at_risk > expected + sqrt(.Machine$double.eps)) || at_risk[1] < total - sqrt(.Machine$double.eps)
}

km_from_data <- function(data, time, event, by, order) {
  if (is.null(time) || is.null(event)) {
    stop("hairline: kaplan_meier: name the time and event columns (time = ..., event = ...), or pass a survfit",
         call. = FALSE)
  }
  check_columns(data, list(time, event, by))
  check_numeric(data, time, "kaplan_meier")
  if (!is.numeric(data[[event]]) && !is.logical(data[[event]])) {
    stop(sprintf("hairline: kaplan_meier: '%s' holds %s values; code events as 1 (event) and 0 (censored)", event,
                 class(data[[event]])[1]), call. = FALSE)
  }
  groups <- chart_groups(data, by, order, "kaplan_meier")
  lapply(groups, function(name) {
    rows <- if (is.null(by)) data else data[as.character(data[[by]]) == name, , drop = FALSE]
    list(name = name, total = nrow(rows), table = km_estimate(rows[[time]], rows[[event]]))
  })
}

km_at_risk <- function(table, total, moments) {
  vapply(moments, function(moment) {
    later <- table$at_risk[table$time >= moment]
    if (length(later)) later[1] else 0
  }, numeric(1))
}

stepped <- function(x, y) {
  count <- length(x)
  if (count < 2) return(list(x = x, y = y))
  list(x = c(x[1], rep(x[-1], each = 2)), y = c(rep(y[-count], each = 2), y[count]))
}

km_layer_data <- function(estimates) {
  curves <- bands <- censored <- list()
  for (estimate in estimates) {
    table <- estimate$table
    curves[[length(curves) + 1]] <- data.frame(time = c(0, table$time), survival = c(1, table$survival),
                                               group = estimate$name)
    banded <- table[!is.na(table$low) & !is.na(table$high), , drop = FALSE]
    low <- stepped(c(0, banded$time), c(1, banded$low))
    high <- stepped(c(0, banded$time), c(1, banded$high))
    bands[[length(bands) + 1]] <- data.frame(time = low$x, low = low$y, high = high$y, group = estimate$name)
    marks <- table[table$censored > 0, , drop = FALSE]
    censored[[length(censored) + 1]] <- data.frame(time = marks$time, survival = marks$survival,
                                                   group = rep(estimate$name, nrow(marks)))
  }
  levels <- vapply(estimates, `[[`, character(1), "name")
  lapply(list(curves = do.call(rbind, curves), bands = do.call(rbind, bands), censored = do.call(rbind, censored)),
         function(frame) transform(frame, group = factor(frame$group, levels = levels)))
}

# Censor ticks as vertical strokes of a set length and width in pt, like Python's "|" marker. A "|" glyph would take
# its stroke width from the font, not from the token.
censor_tick_geom <- ggplot2::ggproto("GeomCensorTick", ggplot2::Geom,
  required_aes = c("x", "y"),
  default_aes = ggplot2::aes(colour = "black", alpha = 1),
  draw_key = ggplot2::draw_key_blank,
  draw_panel = function(data, panel_params, coord, length_pt, width_pt) {
    points <- coord$transform(data, panel_params)
    half <- grid::unit(length_pt / 2, "bigpts")
    grid::segmentsGrob(x0 = grid::unit(points$x, "native"), x1 = grid::unit(points$x, "native"),
                       y0 = grid::unit(points$y, "native") - half, y1 = grid::unit(points$y, "native") + half,
                       gp = grid::gpar(col = ggplot2::alpha(points$colour, points$alpha), lwd = width_pt / 0.75,
                                       lineend = "butt"))
  }
)

km_layers <- function(layers, colours, median_line) {
  rules <- hl_tokens()$survival
  base <- hl_settings()$base_size
  width <- pt_to_linewidth(hl_tokens()$lines$data * base)
  band <- ggplot2::geom_ribbon(data = layers$bands, ggplot2::aes(.data$time, ymin = .data$low, ymax = .data$high,
                                                                 fill = .data$group, group = .data$group),
                               alpha = rules$band_opacity, inherit.aes = FALSE)
  curve <- ggplot2::geom_step(data = layers$curves, ggplot2::aes(.data$time, .data$survival, colour = .data$group),
                              linewidth = width, direction = "hv", inherit.aes = FALSE)
  ticks <- ggplot2::layer(geom = censor_tick_geom, stat = "identity", position = "identity", data = layers$censored,
                          mapping = ggplot2::aes(.data$time, .data$survival, colour = .data$group),
                          params = list(length_pt = rules$censor_tick * base, width_pt = rules$censor_width * base),
                          inherit.aes = FALSE, show.legend = FALSE)
  range <- ggplot2::geom_blank(data = data.frame(time = 0, survival = c(0, 1)),
                               ggplot2::aes(.data$time, .data$survival), inherit.aes = FALSE)
  result <- list(band, curve, ticks, range, ggplot2::scale_colour_manual(values = colours),
                 ggplot2::scale_fill_manual(values = colours, guide = "none"))
  if (!median_line) return(result)
  c(result, list(ggplot2::geom_hline(yintercept = 0.5, colour = hl_tokens()$reference$color, linetype = "13",
                                     linewidth = pt_to_linewidth(hl_tokens()$reference$width * base))))
}

#' Kaplan–Meier curves
#'
#' Step curves per group with 95 % bands (Greenwood, log scale; or a fit's own
#' intervals, whose level the caption names when it is another) and censor
#' ticks, a dotted 50 % line, medians and your statistics in the panel
#' header, and the number at risk under the x-axis aligned to its ticks. A
#' figure whose frame would leave the curves less than 8 x the base size high
#' (a narrow figure with a number-at-risk table) grows taller.
#'
#' @param data A data frame, or a `survival::survfit` object.
#' @param time,event Columns with follow-up time and event (1 = event, 0 = censored); unused for `survfit`.
#'   `time` may also be a formula `Surv(time, event) ~ group`.
#' @param by Grouping column; one curve per group.
#' @param title,subtitle,caption Frame texts.
#' @param x_title Axis title under the x-axis; `NULL` gives "Time" in the session's locale.
#' @param endpoint Panel header name, e.g. `"Overall survival"`; `NULL` gives "Survival" in the session's locale.
#' @param median_line Draw the dotted 50 % line.
#' @param stats Named character vector of key numbers, e.g. `c(HR = "0.64 [0.45, 0.91]")`.
#' @param at_risk Show the number at risk.
#' @param times Times for the number at risk; default the x-axis breaks.
#' @param order Group order; groups left out are neither drawn nor part of the log-rank test.
#' @param test Add the log-rank p to the key numbers when there are groups.
#' @param colors Named colours for this chart only, e.g. `c(Male = "#0a6ddd")`; they override the colour set
#'   for the number of groups and are not remembered for other charts.
#'   A ramp name such as `"blues"` colours ordered groups light to dark, in the chart's order.
#' @inheritParams chart_option_params
#' @return A ggplot with the hairline frame.
#' @examples
#' set.seed(1)
#' trial <- data.frame(months = round(stats::rexp(60, 0.06), 1), died = stats::rbinom(60, 1, 0.6),
#'                     arm = rep(c("Standard care", "Early mobilisation"), 30))
#' hl_kaplan_meier(trial, "months", "died", by = "arm", x_title = "Months since discharge")
#' @export
hl_kaplan_meier <- function(data, time = NULL, event = NULL, by = NULL, title = NULL, subtitle = NULL, caption = NULL,
                            x_title = NULL, endpoint = NULL, median_line = TRUE, stats = character(),
                            at_risk = TRUE, times = NULL, order = NULL, test = TRUE, colors = NULL, reference = NULL,
                            highlight = NULL, key_title = NULL, reference_legend = FALSE) {
  if (inherits(time, "formula")) {
    sides <- formula_sides(time)
    time <- as.character(sides$left[[2]])
    event <- as.character(sides$left[[3]])
    by <- if (length(sides$right)) sides$right[1] else NULL
  }
  endpoint <- endpoint %||% titled("survival")
  x_title <- x_title %||% word("km_time")
  title <- title %||% if (is.null(by)) endpoint else titled("by", value = endpoint, group = joined(by))
  estimates <- if (inherits(data, "survfit")) km_from_fit(data) else km_from_data(data, time, event, by, order)
  if (!length(estimates)) stop("hairline: kaplan_meier: no rows to draw", call. = FALSE)
  if (!inherits(data, "survfit") && !is.null(by) && test && !any(km_is_log_rank(names(stats)))) {
    shown <- if (length(order)) data[as.character(data[[by]]) %in% as.character(order), , drop = FALSE] else data
    test <- logrank_text(shown[[time]], shown[[event]], shown[[by]])
    if (!is.null(test)) stats <- c(stats, stats::setNames(test, word("km_log_rank")))
  }
  grouped <- !is.null(by) || length(estimates) > 1
  names <- vapply(estimates, function(estimate) if (nzchar(estimate$name)) estimate$name else endpoint, character(1))
  for (index in seq_along(estimates)) estimates[[index]]$name <- names[index]
  colours <- if (grouped) highlighted_colours(colours_for(names, colors), highlight, names, "kaplan_meier") else
    stats::setNames(single_colour(colors, "kaplan_meier"), names)
  max_time <- max(vapply(estimates, function(estimate) max(estimate$table$time), numeric(1)))
  moments <- times %||% nice_breaks(0, max_time)
  digits <- median_digits(lapply(estimates, `[[`, "table"))
  medians <- paste(vapply(estimates, function(estimate) {
    median <- km_median(estimate$table)
    if (is.null(median)) word("km_unreached") else hl_format_number(median, digits)
  }, character(1)), collapse = word("km_vs"))
  plot <- ggplot2::ggplot() + km_layers(km_layer_data(estimates), colours, median_line) +
    ggplot2::labs(title = title, subtitle = subtitle, x = x_title, y = NULL,
                  caption = with_caption(caption, km_band_note(estimates, chart = TRUE))) + theme_hairline() +
    scale_y_hairline(percent = TRUE) +
    hl_panel_header(name = endpoint, stats = c(stats::setNames(medians, word("median")), stats))
  if (!grouped) plot <- plot + hl_legend(list())
  if (at_risk && any(vapply(estimates, function(estimate) isTRUE(estimate$delayed), logical(1)))) {
    warning(paste("hairline: kaplan_meier: the fit has delayed entry, and a survfit keeps no entry times, so the",
                  "number at risk between its times is unknown and is left out"), call. = FALSE)
    at_risk <- FALSE
  }
  if (at_risk) {
    rows <- lapply(seq_along(estimates), function(index) {
      counts <- km_at_risk(estimates[[index]]$table, estimates[[index]]$total, moments)
      list(label = names[index], colour = unname(colours[index]), x = moments,
           text = vapply(counts, hl_format_number, character(1), digits = auto_digits(counts)))
    })
    plot@meta$hairline_table <- list(heading = word("km_at_risk"), rows = rows)
  }
  plot <- chart_options(plot, "kaplan_meier", names, reference = reference, reference_legend = reference_legend,
                        key_title = key_title)
  plot@meta$hairline_description <- kaplan_meier_description(estimates, grouped, stats)
  plot
}
