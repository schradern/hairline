# Funnel plot, mirroring the Python funnel(): effect against standard error with the error
# running down from 0, pseudo 95 % limits as a band, pooled line dashed, null line solid, Egger's test.

# A ratio axis covers the funnel's limits; beyond ratios of 10^+-10 the standard errors cannot be on the log scale
# of a plausible study (a model with separation gives such errors).
funnel_check_reach <- function(low, high, largest) {
  reach <- ratio_places * log(10)
  if (low >= -reach && high <= reach) return(invisible())
  stop(sprintf(paste("hairline: funnel: a standard error of %s puts the funnel's limits beyond ratios of 1e-%d and",
                     "1e%d; standard errors of ratios are on the log scale (check that study, e.g. a model with",
                     "separation)"), format(largest), ratio_places, ratio_places), call. = FALSE)
}

funnel_axes <- function(effects, errors, pooled, ratio) {
  reach <- hl_tokens()$funnel$z * max(errors)
  low <- min(effects, pooled - reach, 0)
  high <- max(effects, pooled + reach, 0)
  if (ratio) {
    funnel_check_reach(low, high, max(errors))
    breaks <- log_breaks(exp(low), exp(high), hl_tokens()$forest$max_ticks)
    labels <- vapply(breaks, function(value) hl_format_number(value, forest_decimals(value)), character(1))
    x_axis <- list(breaks = breaks, labels = labels, low = breaks[1], high = breaks[length(breaks)])
  } else {
    breaks <- nice_breaks(low, high)
    labels <- vapply(breaks, hl_format_number, character(1), digits = forest_decimals(breaks))
    x_axis <- list(breaks = breaks, labels = labels, low = min(low, breaks[1]),
                   high = max(high, breaks[length(breaks)]))
  }
  y_breaks <- nice_breaks(0, max(errors))
  y_axis <- list(breaks = y_breaks, labels = vapply(y_breaks, hl_format_number, character(1),
                                                    digits = forest_decimals(y_breaks)),
                 high = max(y_breaks[length(y_breaks)], max(errors)))
  list(x = x_axis, y = y_axis)
}

# Standard errors above zero and present estimates (above zero for ratios): pooling weighs by 1 / SE^2.
funnel_check_inputs <- function(estimates, errors, estimate, se, ratio) {
  if (!length(errors)) stop("hairline: funnel: no rows to draw", call. = FALSE)
  bad <- which(!is.finite(errors) | !(errors > 0))
  if (length(bad)) {
    stop(sprintf("hairline: funnel: '%s' is %s in row %d; standard errors must be above zero", se,
                 format(errors[bad[1]]), bad[1]), call. = FALSE)
  }
  bad <- which(!is.finite(estimates) | (ratio & estimates <= 0))
  if (length(bad)) {
    stop(sprintf("hairline: funnel: '%s' is %s in row %d; estimates must be %s", estimate, format(estimates[bad[1]]),
                 bad[1], if (ratio) "ratios above zero (or ratio = FALSE for differences)" else "numbers"),
         call. = FALSE)
  }
}

funnel_spec <- function(data, estimate, se, ratio = TRUE, pooled = NULL, x_title = NULL) {
  check_columns(data, list(estimate, se))
  check_numeric(data, c(estimate, se), "funnel")
  funnel_check_inputs(data[[estimate]], data[[se]], estimate, se, ratio)
  if (!is.null(pooled) && !(is.numeric(pooled) && length(pooled) == 1 && is.finite(pooled) && (!ratio || pooled > 0))) {
    stop(sprintf("hairline: funnel: pooled %s is not a ratio above zero; pass ratio = FALSE for differences",
                 format(pooled)), call. = FALSE)
  }
  effects <- if (ratio) log(data[[estimate]]) else data[[estimate]]
  errors <- data[[se]]
  weights <- 1 / errors^2
  centre <- if (is.null(pooled)) sum(weights * effects) / sum(weights) else if (ratio) log(pooled) else pooled
  axes <- funnel_axes(effects, errors, centre, ratio)
  list(points = lapply(seq_along(effects), function(index) c(effects[index], errors[index])), pooled = centre,
       ratio = ratio, null = 0, x_axis = axes$x, y_axis = axes$y, x_title = x_title %||% humanise(estimate),
       y_title = word("funnel_error"), color = lone_colour(), egger = egger_p(effects, errors))
}

# The plot's c(left, top, right, bottom): below it the x tick band and title the frame gives an axis chart.
# As Python's plot_area().
funnel_area <- function(spec, box, measure, style) {
  spacing <- hl_tokens()$spacing
  base <- style$base
  size <- style$sizes$label
  widest <- max(vapply(unlist(spec$y_axis$labels), measure, numeric(1), role = "label"))
  below <- spacing$x_tick_labels * size + spacing$x_title * base + (style$cap_height + style$descender) * size
  top <- box[2] + line_height(style, "label") + hl_tokens()$funnel$title_gap * base
  c(box[1] + widest + spacing$y_labels_plot * base, top, box[1] + box[3], box[2] + box[4] - below)
}

funnel_scales <- function(spec, area) {
  transform <- if (isTRUE(spec$ratio)) log else identity
  low <- transform(spec$x_axis$low)
  high <- transform(spec$x_axis$high)
  list(x = function(value) area[1] + (value - low) / (high - low) * (area[3] - area[1]),
       y = function(value) area[2] + value / spec$y_axis$high * (area[4] - area[2]))
}
