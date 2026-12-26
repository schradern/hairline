# Bar chart, mirroring the Python bars(): counts or sums per category, side by side or stacked, vertical or
# horizontal, values at the bar ends.

bar_table <- function(data, category, value, by, order, sort, groups = NULL, known = NULL) {
  if (!sort %in% c("value", "given")) {
    stop(sprintf("hairline: bars: sort '%s' must be 'value' or 'given'", sort), call. = FALSE)
  }
  check_labels(data, c(category, by), "bars")
  check_present(data, value, "bars")
  check_numeric(data, value, "bars")
  names <- ordered_names(data[[category]], order, "bars", category, known = known)
  groups <- groups %||% if (is.null(by)) "" else group_names(data[[by]])
  keys <- if (is.null(by)) as.character(data[[category]]) else
    combination_key(data[[category]], data[[by]])
  first <- !duplicated(keys)
  table <- data[first, c(category, by), drop = FALSE]
  table[[category]] <- as.character(table[[category]])
  # A cell whose values are all missing stays missing (no bar, label or tooltip); for sorting and percent totals it
  # counts as zero.
  table$.value <- as.numeric(tapply(data[[value]], factor(keys, levels = unique(keys)), function(values) {
    if (all(is.na(values))) NA_real_ else sum(values, na.rm = TRUE)
  }))
  # Categories left out of `order` are not drawn.
  table <- table[table[[category]] %in% names, , drop = FALSE]
  if (identical(sort, "value") && is.null(order)) {
    totals <- tapply(table$.value, table[[category]], sum, na.rm = TRUE)
    names <- names[order(-totals[names], seq_along(names))]
  }
  list(table = table, names = names, groups = groups)
}

# The `top` largest categories (by their totals) keep their order; the rest sum into one bar named `other`, drawn last.
# A category already named `other` joins the rest.
fold_top <- function(parts, top, other, category, by) {
  if (is.null(top) || length(parts$names) <= top) return(parts)
  table <- parts$table
  totals <- tapply(table$.value, factor(table[[category]], levels = parts$names), sum, na.rm = TRUE)
  totals[is.na(totals)] <- 0
  ranked <- parts$names[order(-totals[parts$names], seq_along(parts$names))][seq_len(top)]
  kept <- parts$names[parts$names %in% ranked & parts$names != other]
  table[[category]][!table[[category]] %in% kept] <- other
  keys <- if (is.null(by)) table[[category]] else combination_key(table[[category]], table[[by]])
  folded <- table[!duplicated(keys), , drop = FALSE]
  folded$.value <- as.numeric(tapply(table$.value, factor(keys, levels = unique(keys)), function(values) {
    if (all(is.na(values))) NA_real_ else sum(values, na.rm = TRUE)
  }))
  list(table = folded, names = c(kept, other), groups = parts$groups)
}

check_top <- function(top, scales) {
  whole <- is.numeric(top) && length(top) == 1 && is.finite(top) && top >= 1 && top == round(top)
  if (!is.null(top) && !whole) {
    stop(sprintf("hairline: bars: top must be a whole number of 1 or more; got %s",
                 paste(format(top), collapse = ", ")), call. = FALSE)
  }
  if (!scales %in% c("free", "shared")) {
    stop(sprintf("hairline: bars: scales '%s' must be one of free, shared", scales), call. = FALSE)
  }
}

# Each category's total across the groups: the n a share chart would otherwise lose.
category_n <- function(parts, category) {
  totals <- tapply(parts$table$.value, factor(parts$table[[category]], levels = parts$names), sum, na.rm = TRUE)
  totals[is.na(totals)] <- 0
  stats::setNames(as.numeric(totals), parts$names)
}

# Per facet: its table (the smallest categories folded into `other`), category order, labels and total.
facet_panels <- function(data, category, value, by, facet, order, sort, groups, options) {
  facets <- if (is.null(facet)) "" else group_names(data[[facet]])
  # `order` may name a category one facet lacks: it is checked against the categories of all of them.
  known <- group_names(data[[category]])
  lapply(facets, function(name) {
    rows <- if (is.null(facet)) data else data[as.character(data[[facet]]) == name, , drop = FALSE]
    table <- bar_table(rows, category, value, by, order, sort, groups, known)
    if (!length(table$names)) {
      stop(sprintf("hairline: bars: order leaves no '%s' to draw in the panel '%s'; name one of its own (%s) %s",
                   category, name, paste(group_names(rows[[category]]), collapse = ", "), "or leave its rows out"),
           call. = FALSE)
    }
    parts <- fold_top(table, options$top, options$other, category, by)
    drawn <- rows[as.character(rows[[category]]) %in% table$names, , drop = FALSE]
    if (isTRUE(options$given_shares)) check_shares(drawn, category, value, by)
    parts$missing <- if (isTRUE(options$value_given)) {
      keys <- c(if (!is.null(facet)) list(rep(name, nrow(drawn))), list(drawn[[category]]),
                if (!is.null(by) && !options$stacked) list(drawn[[by]]))
      missing_cells(drawn[[value]], keys)
    }
    # An answer outside the ranking (an exclusive "none") goes last.
    if (identical(sort, "value")) parts$names <- c(setdiff(parts$names, options$context),
                                                   intersect(parts$names, options$context))
    counts <- if (is.null(options$answers)) category_n(parts, category) else answers_n(parts, rows, category)
    c(parts, list(facet = name, n = counts, total = sum(parts$table$.value, na.rm = TRUE), labels = parts$names))
  })
}

# The respondents behind each bar of a multiple-choice chart, as its n: the bars hold their shares. Bars folded into
# `other` add up answers, so a respondent may count twice in them. As Python's answers_n().
answers_n <- function(parts, rows, category) {
  found <- tapply(rows$.answers, as.character(rows[[category]]), sum)
  folded <- sum(found[!names(found) %in% parts$names])
  stats::setNames(vapply(parts$names, function(name) if (name %in% names(found)) found[[name]] else folded,
                         numeric(1)), parts$names)
}

# Each category's label with its n. Amounts that are no counts (rates, costs in cents) have no n: `normalize` leaves
# it out, and `show_n` is refused. As Python's names_with_n().
names_with_n <- function(panels, explicit, value) {
  counts <- unlist(lapply(panels, `[[`, "n"))
  if (is_whole(counts)) {
    return(lapply(panels, function(parts) {
      parts$labels <- labels_with_n(parts$names, parts$n)
      parts
    }))
  }
  if (explicit) {
    stop(sprintf("hairline: bars: show_n writes counts, and '%s' holds amounts that are none (%s); leave show_n out",
                 value, format(unname(counts[counts != round(counts)][1]))), call. = FALSE)
  }
  panels
}

# What the bars are shares of: their category's total ("category") for stacked bars, rows counted in groups and
# `normalize`; the panel's total ("panel") where a category is one bar; or nothing (NULL), as shares given in a value
# column are already what `percent` writes. As Python's share_base().
share_base <- function(percent, normalize, stacked, split, counted) {
  if (!(normalize || (percent && (stacked || counted)))) return(NULL)
  if (split) "category" else "panel"
}

# Float noise allowed above a share of 1.
share_tolerance <- 1e-9

# Shares given in a value column are drawn as they are: one per bar, and none above 1. As Python's check_shares().
check_shares <- function(rows, category, value, by) {
  known <- rows[!is.na(rows[[value]]), , drop = FALSE]
  if (!nrow(known)) return(invisible())
  keys <- unique(c(category, by))
  labels <- do.call(paste, c(lapply(keys, function(key) as.character(known[[key]])), sep = " \u00b7 "))
  counts <- table(factor(labels, levels = unique(labels)))
  if (max(counts) > 1) {
    stop(sprintf(paste("hairline: bars: percent = TRUE draws one share per bar, and '%s' has %d rows in '%s', which",
                       "would be added up; give each bar's share, e.g. aggregate(%s ~ %s, data, mean)"),
                 names(counts)[which.max(counts)], max(counts), value, value, paste(keys, collapse = " + ")),
         call. = FALSE)
  }
  above <- which(known[[value]] > 1 + share_tolerance)
  if (length(above)) {
    stop(sprintf(paste("hairline: bars: percent = TRUE draws shares from 0 to 1, and '%s' has %s in '%s'; use",
                       "normalize = TRUE to draw amounts as shares of their total, or divide percentages by 100"),
                 known[[category]][above[1]], format(known[[value]][above[1]]), value), call. = FALSE)
  }
}

# Stacked percent bars fill up to 100 %, so given shares that add up to less (or more) are drawn larger (or smaller)
# than given, which the reader of the data should know. As Python's warn_incomplete_shares().
warn_incomplete_shares <- function(data, category, facet, value) {
  amounts <- data[[value]]
  if (!length(amounts) || anyNA(amounts) || max(amounts) > 1 + share_tolerance || all(amounts %% 1 == 0)) {
    return(invisible())
  }
  names <- do.call(paste, c(lapply(c(facet, category), function(key) as.character(data[[key]])), sep = " \u00b7 "))
  totals <- tapply(amounts, factor(names, levels = unique(names)), sum)
  off <- totals[abs(totals - 1) > hl_tokens()$bars$share_gap]
  if (length(off)) {
    warning(sprintf(paste("hairline: bars: the shares of '%s' add up to %.2f, not 1; a stacked percent bar shows them",
                          "as parts of that sum. Add the missing part as a group of its own, or use stacked = FALSE",
                          "to draw the shares as given"), names(off)[1], off[1]), call. = FALSE)
  }
}

bars_horizontal <- function(names) {
  rules <- hl_tokens()$bars
  length(names) > rules$horizontal_count || max(nchar(names)) > rules$horizontal_length
}

# Upright bars need every category name, and every value over its bar, to fit the room a category gets across the
# plot (the figure's width less its margins and the y labels, about as wide as the widest value), with
# `bars.label_space` x the base size between neighbours; otherwise the bars lie down.
fits_upright <- function(names, values, bars_per_slot, width_pt, settings) {
  tokens <- hl_tokens()
  base <- settings$base_size
  measure <- measure_for(settings)
  widest <- max(c(0, vapply(values, measure, numeric(1), role = "label")))
  plot <- width_pt - 2 * tokens$spacing$margin * base - widest - tokens$spacing$y_labels_plot * base
  slot <- plot / (length(names) - 1 + 2 * tokens$bars$category_pad)
  space <- tokens$bars$label_space * base
  max(vapply(names, measure, numeric(1), role = "label")) <= slot - space && widest <= slot / bars_per_slot - space
}

# The value texts upright bars would carry over their ends: every bar's, or each stack's total.
upright_values <- function(frame, stacked, labels, percent) {
  if (!labels || (stacked && percent)) return(character())
  if (!stacked) return(frame$label[!is.na(frame$value)])
  totals <- settled(tapply(frame$value, frame$category, sum), tapply(abs(frame$value), frame$category, sum))
  vapply(totals[!is.na(totals)], bar_label, character(1), percent = FALSE, digits = attr(frame, "digits"),
         unit = attr(frame, "unit"))
}

# A bar's value: a percentage, or the data's own decimals (0.12 stays 0.12, counts stay whole), in the chart's unit
# when its numbers are that large (see bar_numbers()). One that would read as zero keeps the decimals that show it. As
# Python's value_text().
bar_label <- function(value, percent, digits, unit = NULL) {
  if (is.na(value)) return("")
  if (percent) return(part_text(value, digits))
  value <- snap_noise(value)
  format_compact(value, places_showing(abs(value) / (if (is.null(unit)) 1 else unit$scale), digits), unit)
}

# Many or long labels (as drawn, with their n) lie down, and so do labels too wide for upright bars at the width of
# `size` (the host's column, else the preset's width), shared by the panel columns; one decision for every panel.
bars_lie_down <- function(panels, category, by, options, size, columns = 1) {
  if (any(vapply(panels, function(parts) bars_horizontal(parts$labels), logical(1)))) return(TRUE)
  figure <- default_figure(size)
  !all(vapply(panels, function(parts) {
    values <- upright_values(bar_frame(parts, category, by, FALSE, options), options$stacked, options$labels,
                             options$percent)
    fits_upright(parts$labels, values, if (options$stacked) 1 else length(parts$groups), figure$width_pt / columns,
                 figure$settings)
  }, logical(1)))
}

# Decimals and unit of the values on the bars: the data's own decimals, or, from 10^9 on, one short-scale unit for
# the chart (1.2 tn, 0.8 tn) with `numbers.compact_digits` decimals. Parts of a whole are written in whole percent;
# shares given as values keep their own decimals (8.3%). Panels that share the value axis (`shared_values`, the values
# of all of them) share their decimals.
bar_numbers <- function(table, category, options) {
  deciding <- options$shared_values %||% table$.value
  if (options$percent) {
    shares <- snap_noise(deciding * 100)
    return(list(digits = if (isTRUE(options$given_shares)) auto_digits(shares, coarse = TRUE) else 0, unit = NULL))
  }
  values <- c(table$.value, if (options$stacked) tapply(table$.value, table[[category]], sum))
  unit <- number_unit(values)
  if (is.null(unit)) list(digits = auto_digits(deciding), unit = NULL) else
    list(digits = hl_tokens()$numbers$compact_digits, unit = unit)
}

# Shares are parts of a whole: a negative part would draw below zero and push the others past 100 %, and with a part
# missing the others would fill its place.
check_parts <- function(table, category, by, value) {
  negative <- which(table$.value < 0)
  if (length(negative)) {
    stop(sprintf("hairline: bars: percent needs values of zero or more; '%s' has %s", table[[category]][negative[1]],
                 format(table$.value[negative[1]])), call. = FALSE)
  }
  missing <- which(is.na(table$.value))
  if (length(missing)) {
    part <- if (!is.null(by) && by != category) sprintf(", '%s'", table[[by]][missing[1]]) else ""
    stop(sprintf(paste("hairline: bars: '%s' is missing for '%s'%s, so the shares of the others would be too large;",
                       "fill the value in, or leave those rows out"), value, table[[category]][missing[1]], part),
         call. = FALSE)
  }
}

# The table with its values as shares of each category's total, or of the panel's; as they are without `divide`.
shares_of <- function(table, category, by, options) {
  if (is.null(options$divide)) return(table)
  check_parts(table, category, by, options$value)
  totals <- if (options$divide == "panel") rep(sum(table$.value), nrow(table)) else
    stats::ave(table$.value, table[[category]], FUN = sum)
  empty <- table[[category]][!(totals > 0)]
  if (length(empty)) {
    stop(sprintf(paste("hairline: bars: percent needs a total above zero in every category; '%s' totals %s,",
                       "so its shares are undefined"), empty[1], format(totals[!(totals > 0)][1])), call. = FALSE)
  }
  table$.value <- table$.value / totals
  table
}

# Every combination of category and group for bars side by side, so each keeps its place: one the data lacks is a count
# of zero, or, with a value column, no bar (a missing value). As Python's bar_values().
completed_cells <- function(table, parts, category, by, options) {
  if (is.null(by) || options$stacked || by == category) return(table)
  cells <- expand.grid(group = parts$groups, name = parts$names, stringsAsFactors = FALSE)
  found <- match(combination_key(cells$name, cells$group), combination_key(table[[category]], table[[by]]))
  completed <- data.frame(cells$name, cells$group, table$.value[found])
  names(completed) <- c(category, by, ".value")
  if (!isTRUE(options$value_given)) completed$.value[is.na(found)] <- 0
  completed
}

# One panel's bars. `options` holds stacked, percent, divide, value_given and given_shares.
bar_frame <- function(parts, category, by, horizontal, options) {
  numbers <- bar_numbers(parts$table, category, options)
  table <- completed_cells(shares_of(parts$table, category, by, options), parts, category, by, options)
  levels <- if (horizontal) rev(parts$names) else parts$names
  frame <- data.frame(category = factor(table[[category]], levels = levels),
                      group = factor(if (is.null(by)) "" else as.character(table[[by]]), levels = parts$groups),
                      value = table$.value,
                      label = vapply(table$.value, bar_label, character(1), percent = options$percent,
                                     digits = numbers$digits, unit = numbers$unit))
  frame$.name <- as.character(table[[category]])
  attr(frame, "digits") <- numbers$digits
  attr(frame, "unit") <- numbers$unit
  # A bar without a value keeps its place beside the others (completed_cells()); elsewhere it takes none.
  if (options$stacked || is.null(by) || by == category) frame <- frame[!is.na(frame$value), , drop = FALSE]
  frame
}

bar_value_mapping <- function(horizontal) {
  if (horizontal) {
    ggplot2::aes(.data$value, .data$category, label = .data$label, group = .data$group)
  } else {
    ggplot2::aes(.data$category, .data$value, label = .data$label, group = .data$group)
  }
}

bar_text <- function(mapping, frame, position, colour, settings, ...) {
  ggplot2::geom_text(mapping, data = frame, position = position, colour = colour, family = settings$font,
                     size = role_size(settings, "label") / ggplot2::.pt, ...)
}

# A bar's value past its end, set off by the bars' label gap in pt as in Python (an offset in points, not a share of
# the label's own size, which moved long labels further out): above a column with the bottom of its line (the
# font's descender below the baseline) the gap above the end, right of a bar with its line centred on the bar; for a
# bar below zero the mirror image, below its end or left of it.
# The value over a bar's end, or below it for a bar below zero; `frame` holds the values in `value`.
bar_value_text <- function(mapping, frame, position, horizontal, settings, ...) {
  size <- role_size(settings, "label")
  line <- line_extent(settings$font)
  gap <- hl_tokens()$bars$label_gap * size
  above <- if (horizontal) c(gap, -size * (line$ascent - line$descent) / 2) else c(0, gap + size * line$descent)
  below <- if (horizontal) c(-gap, above[2]) else c(0, -gap - size * line$ascent)
  if (horizontal) mapping$hjust <- quote(ifelse(.data$value < 0, 1, 0))
  mapping$negative <- quote(.data$value < 0)
  ggplot2::layer(geom = offset_text_geom, stat = "identity", position = position, data = frame, mapping = mapping,
                 inherit.aes = FALSE, show.legend = FALSE,
                 params = c(list(colour = settings$neutral$muted, family = settings$font, size = size / ggplot2::.pt,
                                 vjust = 0, offset_pt = above, offset_below_pt = below, na.rm = TRUE),
                            if (!horizontal) list(hjust = 0.5), list(...)))
}

# Text moved by a fixed distance in pt (x, y) from where its data puts it, like matplotlib's "offset points"; the
# labels of bars below zero by a distance of their own.
offset_text_geom <- ggplot2::ggproto("GeomOffsetText", ggplot2::GeomText,
  default_aes = utils::modifyList(ggplot2::GeomText$default_aes, list(negative = FALSE)),
  parameters = function(self, extra = FALSE) c(ggplot2::GeomText$parameters(extra), "offset_pt", "offset_below_pt"),
  draw_panel = function(self, data, panel_params, coord, ..., offset_pt = c(0, 0), offset_below_pt = offset_pt) {
    grob <- ggplot2::ggproto_parent(ggplot2::GeomText, self)$draw_panel(data, panel_params, coord, ...)
    below <- data$negative %in% TRUE
    grob$x <- grob$x + grid::unit(ifelse(below, offset_below_pt[1], offset_pt[1]), "bigpts")
    grob$y <- grob$y + grid::unit(ifelse(below, offset_below_pt[2], offset_pt[2]), "bigpts")
    grob
  }
)

# A line's reach above and below the baseline in em, as matplotlib lays out a line of text: the family's ascender
# and descender, read from its own font.
line_extent <- function(family) {
  known <- hairline_state$line_extents[[family]]
  if (!is.null(known)) return(known)
  font <- systemfonts::font_info(family, size = 1000)
  extent <- list(ascent = font$max_ascend[1] / 1000, descent = -font$max_descend[1] / 1000)
  hairline_state$line_extents[[family]] <- extent
  extent
}

stacked_text_layers <- function(frame, colours, horizontal, percent) {
  settings <- hl_settings()
  # The segments' own values are inside labels (stacked_inside()), shown where their segment holds them.
  layers <- list()
  if (!percent) {
    ups <- tapply(pmax(frame$value, 0), frame$category, sum)
    downs <- tapply(pmin(frame$value, 0), frame$category, sum)
    present <- !is.na(ups)
    # The signed total at the end of the stack: past the positive segments, or the negative ones if none is positive.
    totals <- with_facet(data.frame(category = factor(names(ups)[present], levels = levels(frame$category)),
                                    value = ifelse(ups > 0, ups, downs)[present], group = "",
                                    label = vapply(settled(ups + downs, ups - downs)[present], bar_label,
                                                   character(1), percent = FALSE,
                                                   digits = attr(frame, "digits") %||% 0, unit = attr(frame, "unit"))),
                         frame)
    layers[[2]] <- bar_value_text(bar_value_mapping(horizontal), totals, "identity", horizontal, settings)
  }
  layers
}

# Groups side by side; horizontal bars run top-down in legend order.
bar_dodge <- function(horizontal) ggplot2::position_dodge(width = hl_tokens()$bars$width, reverse = horizontal)

# Room on the value axis for the labels at the bar ends: `bars.label_headroom` beyond them, or as far as the widest
# label needs beside a lying bar before it would leave the figure (`plot_width` pt wide, estimated). As Python's
# value_reach(). Shares of a whole end at 100 % (`cap`); a label past it may run into the margin.
bar_headroom <- function(frame, horizontal, percent, stacked, cap = Inf, plot_width = NULL) {
  if (stacked && percent) return(list())
  ends <- if (stacked) c(tapply(pmax(frame$value, 0), frame$category, sum),
                         tapply(pmin(frame$value, 0), frame$category, sum)) else frame$value
  low <- min(0, ends, na.rm = TRUE)
  high <- max(0, ends, na.rm = TRUE)
  texts <- if (stacked) upright_values(frame, TRUE, TRUE, FALSE) else frame$label
  reach <- bar_reach(low, high, texts, horizontal, plot_width)
  if (is.finite(cap)) reach[2] <- min(reach[2], max(cap, high))
  rows <- with_facet(data.frame(category = factor(levels(frame$category)[1], levels = levels(frame$category)),
                                value = reach), frame)
  mapping <- if (horizontal) ggplot2::aes(.data$value, .data$category) else ggplot2::aes(.data$category, .data$value)
  list(ggplot2::geom_blank(mapping, data = rows, inherit.aes = FALSE))
}

bar_reach <- function(low, high, texts, horizontal, plot_width) {
  tokens <- hl_tokens()
  settings <- plot_width$settings
  reach <- c(low, high) * (1 + tokens$bars$label_headroom)
  if (!horizontal || is.null(plot_width) || !length(texts)) return(reach)
  measure <- measure_for(settings)
  need <- max(vapply(texts, measure, numeric(1), role = "label")) +
    tokens$bars$label_gap * role_size(settings, "label")
  # Past the largest value a label may run into half the figure's margin.
  rooms <- c(if (low < 0) need else 0,
             if (high > 0) max(need - tokens$spacing$margin * settings$base_size / 2, 0) else 0)
  if (plot_width$width <= sum(rooms)) return(reach)
  pitch <- (high - low) / (plot_width$width - sum(rooms))
  c(min(reach[1], low - rooms[1] * pitch), max(reach[2], high + rooms[2] * pitch))
}

# A panel's plot width before the layout, as estimated_plot_width() has it, and the settings it is measured with: the
# figure's width less its margins, the gaps between columns, the category labels and the n column.
bar_plot_width <- function(size, columns, panels, column) {
  figure <- default_figure(size)
  spacing <- hl_tokens()$spacing
  base <- figure$settings$base_size
  measure <- measure_for(figure$settings)
  widest <- function(texts) max(0, vapply(texts, measure, numeric(1), role = "label"))
  usable <- figure$width_pt - 2 * spacing$margin * base
  width <- (usable - (columns - 1) * spacing$panel_columns * base) / columns -
    widest(unlist(lapply(panels, `[[`, "labels"))) - spacing$y_labels_plot * base
  if (column) {
    numbers <- vapply(unlist(lapply(panels, `[[`, "n")), hl_format_number, character(1), digits = 0)
    width <- width - widest(paste("n", numbers)) - spacing$y_labels_plot * base
  }
  list(width = width, settings = figure$settings)
}

# A layer's own rows carry the facet of the frame they were computed from.
with_facet <- function(rows, frame) {
  if (".facet" %in% names(frame)) rows$.facet <- rep(frame$.facet[1], nrow(rows))
  rows
}

# Space before the first and after the last category, as in Python; `labels` maps a category to the text drawn
# (with its n, or without the facet the category is keyed by).
bar_category_scale <- function(horizontal, labels = NULL) {
  expand <- ggplot2::expansion(add = hl_tokens()$bars$category_pad)
  shown <- if (is.null(labels)) ggplot2::waiver() else function(breaks) unname(labels[as.character(breaks)])
  if (horizontal) ggplot2::scale_y_discrete(expand = expand, labels = shown) else
    ggplot2::scale_x_discrete(expand = expand, labels = shown)
}

# The fill colours and their legend labels: each group's own name, or with `color_by` its coarser value.
bar_fill_scale <- function(colours, series) {
  shown <- length(unique(unname(colours))) > 1 || (is.null(series) && length(colours) > 1)
  labels <- if (is.null(series)) ggplot2::waiver() else unname(series[names(colours)])
  ggplot2::scale_fill_manual(values = colours, breaks = names(colours), labels = labels,
                             guide = if (shown) "legend" else "none")
}

# The decimals of a panel's labels, for its tooltips; NA with a unit (1.2 tn), where a tooltip writes the full number.
bar_tip_digits <- function(frame) if (is.null(attr(frame, "unit"))) attr(frame, "digits") else NA_real_

bar_layers <- function(frames, colours, horizontal, stacked, labels, percent, series = NULL, partial = FALSE,
                       context = character(), cap = Inf, plot_width = NULL) {
  rules <- hl_tokens()$bars
  settings <- hl_settings()
  frame <- if (length(frames) == 1) frames[[1]] else do.call(rbind, frames)
  position <- if (stacked) ggplot2::position_stack(reverse = TRUE) else bar_dodge(horizontal)
  mapping <- if (horizontal) ggplot2::aes(.data$value, .data$category, fill = .data$group) else
    ggplot2::aes(.data$category, .data$value, fill = .data$group)
  if (partial) mapping$alpha <- quote(.data$.alpha)
  edge <- if (stacked) list(colour = settings$neutral$surface, linewidth = pt_to_linewidth(rules$gap_pt / 2)) else
    list(colour = NA)
  receding <- frame$.name %in% context
  if (any(receding)) {
    mapping$alpha <- quote(.data$.alpha)
    frame$.alpha[receding] <- 0
  }
  bars <- do.call(ggplot2::geom_col, c(list(mapping, data = frame, position = position, na.rm = TRUE,
                                            width = rules$width * 0.92, orientation = if (horizontal) "y" else "x"),
                                       edge))
  bars$hairline_digits <- list(percent = percent, digits = vapply(frames, bar_tip_digits, numeric(1)))
  layers <- list(bars, bar_fill_scale(colours, series))
  if (any(receding)) layers[[length(layers) + 1]] <- ggplot2::scale_alpha_identity()
  if (any(receding)) layers <- c(layers, list(context_layer(frame[receding, , drop = FALSE], mapping, position,
                                                            horizontal, edge)))
  if (partial) layers[[length(layers) + 1]] <- ggplot2::scale_alpha_identity()
  if (!labels) return(layers)
  if (stacked) {
    texts <- lapply(frames, function(one) {
      c(stacked_text_layers(one, colours, horizontal, percent),
        bar_headroom(one, horizontal, percent, TRUE, plot_width = plot_width))
    })
    return(c(layers, unlist(texts, recursive = FALSE)))
  }
  c(layers, unlist(lapply(frames, bar_headroom, horizontal = horizontal, percent = percent, stacked = FALSE,
                          cap = cap, plot_width = plot_width), recursive = FALSE),
    list(bar_value_text(bar_value_mapping(horizontal), frame, bar_dodge(horizontal), horizontal, settings)))
}

# "Count by unit", or "Count by unit and sex" when bars are split by a second column.
bars_title <- function(value, category, by) {
  groups <- if (!is.null(by) && !identical(by, category)) c(category, by) else category
  titled("by", value = humanise(value), group = joined(groups))
}

# One frame per panel. Facets key each category by its facet (each panel has its own categories and their n), so
# `labels` maps the keys back to the text drawn; incomplete periods get their lighter opacity.
bar_frames <- function(panels, category, by, horizontal, options) {
  facet <- options$facet
  partial <- options$partial
  faceted <- !is.null(facet)
  labels <- character()
  opacity <- hl_tokens()$partial$opacity
  frames <- lapply(panels, function(parts) {
    frame <- bar_frame(parts, category, by, horizontal, options)
    keys <- if (faceted) paste0(parts$facet, "\037", parts$names) else parts$names
    labels[keys] <<- parts$labels
    levels <- if (horizontal) rev(keys) else keys
    frame$category <- factor(keys[match(frame$.name, parts$names)], levels = levels)
    if (faceted) frame$.facet <- factor(rep(parts$facet, nrow(frame)), levels = vapply(panels, `[[`, "", "facet"))
    frame$.alpha <- ifelse(frame$.name %in% names(partial), opacity, 1)
    frame
  })
  relabelled <- faceted || any(labels != names(labels))
  list(frames = frames, labels = if (relabelled) labels)
}

# Facets share the value axis when `scales` is shared; the category axis is each panel's own.
bar_facet_scales <- function(scales, horizontal) {
  if (scales == "shared") return(if (horizontal) "free_y" else "free_x")
  "free"
}

# Each facet's name and its total, or its n: the respondents of a multiple-choice panel, else its total count. Shares
# given as values have neither.
bar_facet_headers <- function(panels, header = "total", respondent_n = list(), given_shares = FALSE,
                              shared_values = NULL) {
  lapply(panels, function(parts) {
    stat <- if (given_shares) {
      NULL
    } else if (header == "n" || length(respondent_n)) {
      stats::setNames(hl_format_number(respondent_n[[parts$facet]] %||% parts$total, 0), "n")
    } else {
      total <- settled(parts$total, sum(abs(parts$table$.value), na.rm = TRUE))
      digits <- places_showing(total, auto_digits(shared_values %||% parts$table$.value))
      stats::setNames(hl_format_number(total, digits), word("total"))
    }
    hl_panel_header(panel = parts$facet, stats = stat)
  })
}

# The groups' colours (one per value of `color_by`, when given) and the legend label each stands for.
bar_colours <- function(data, by, groups, color_by, colors, dimension) {
  if (is.null(by)) return(list(colours = stats::setNames(single_colour(colors, "bars"), ""), series = NULL))
  if (is.null(color_by)) return(list(colours = colours_for(groups, colors, dimension), series = NULL))
  series <- coarse_groups(data, by, color_by, "bars")[groups]
  palette <- colours_for(unique(unname(series)), colors, dimension)
  list(colours = stats::setNames(unname(palette[series]), groups), series = stats::setNames(unname(series), groups))
}

#' Bar chart
#'
#' Bars per category; without `value` the rows are counted. Long or many
#' labels turn the bars horizontal; a single series is sorted by value unless
#' `order` or `sort = "given"` says otherwise. Values sit at the bar ends.
#'
#' @param data A data frame.
#' @param category Column with the categories.
#' @param value Column with the amounts; `NULL` counts rows.
#' @param by Grouping column; groups side by side, or stacked with `stacked = TRUE`.
#' @param title,subtitle,caption Frame texts; the title defaults to the columns.
#' @param stacked Stack the groups.
#' @param percent Write the bars as percentages. Rows that are counted, and stacked bars, become shares: of each
#'   category's total with `by`, else of the panel's total. Values given for bars alone or side by side are taken as
#'   shares already (0.083 reads 8.3%), one row per bar.
#' @param horizontal Force horizontal (`TRUE`) or vertical (`FALSE`) bars. By default many or long labels lie
#'   down, and so do labels too wide for upright bars at the width of `size`.
#' @param sort `"value"` or `"given"`; default by value, except for groups side by side.
#' @param order Category order.
#' @param labels Print the values: at the bar ends, or inside stacked segments with the totals at the ends.
#' @param colors Named colours for this chart only, e.g. `c(Male = "#0a6ddd")`; they override the colour set
#'   for the number of groups and are not remembered for other charts.
#'   A ramp name such as `"blues"` colours ordered groups light to dark, in the chart's order.
#' @param size Size preset the bars are laid out for, as in [hl_save()] (`NULL`: `"onehalf"`): its width decides
#'   between upright and lying bars, and [hl_save()] uses it unless given another size.
#' @param facet Column to draw one panel per value of, each with its own value axis (`scales = "free"`) or one
#'   shared axis (`scales = "shared"`), the facet's name and total in its panel header.
#' @param scales `"free"` or `"shared"` value axes across facets.
#' @param panel_columns Panel columns for facets (default: up to 2).
#' @param columns Old name of `panel_columns`; it works until hairline 0.7, with a warning.
#' @param top Keep the `top` largest categories per panel and fold the rest into one bar named `other`.
#' @param other Name of the folded bar (default: the locale's "Other").
#' @param partial Incomplete periods and what they hold, e.g. `c("2021" = "2 months")`: drawn lighter and named in
#'   the caption, in the locale.
#' @param show_n Write each category's n after its label (`TRUE`), or in a column right of the bars
#'   (`"column"`); colours and `order` keep keying on the bare name.
#' @param normalize Draw shares, given values too: of each category's total with `by`, else of the panel's total,
#'   with the n kept in the labels.
#' @param color_by Colour the groups of `by` by a coarser column, whose values the legend lists.
#' @param dimension What the groups are, so their colours keep off the slots another dimension holds (see
#'   [hl_scope()]).
#' @param context Categories drawn in the context grey (an exclusive "none" answer), last when sorted by value.
#' @param header `"total"` or `"n"`: what each facet's panel header gives beside its name.
#' @param inside `"name"` writes each stacked segment's name and value inside it, in greys by position, so rows may
#'   hold different answers and no legend is needed.
#' @param respondents Column naming the respondent of each multiple-choice answer (one row per answer): each
#'   respondent counts once per answer, as a share of the panel's respondents; the caption says several answers
#'   were possible.
#' @inheritParams chart_option_params
#' @return A ggplot with the hairline frame.
#' @examples
#' admissions <- data.frame(
#'   diagnosis = c("Sepsis", "Sepsis", "Trauma", "Cardiac", "Cardiac", "Cardiac"),
#'   sex = c("Female", "Male", "Male", "Female", "Male", "Male"))
#' hl_bars(admissions, "diagnosis")
#' hl_bars(admissions, "diagnosis", by = "sex", stacked = TRUE)
#' cases <- data.frame(year = rep(2021:2023, 2), group = rep(c("Large", "Small"), each = 3),
#'                     cases = c(120, 900, 950, 4, 30, 28))
#' hl_bars(cases, "year", "cases", facet = "group", sort = "given", partial = c("2021" = "2 months"))
#' @export
hl_bars <- function(data, category, value = NULL, by = NULL, title = NULL, subtitle = NULL, caption = NULL,
                    stacked = FALSE, percent = FALSE, horizontal = NULL, sort = NULL, order = NULL, labels = TRUE,
                    colors = NULL, size = NULL, facet = NULL, scales = "free", columns = NULL, top = NULL,
                    other = NULL, partial = NULL, show_n = FALSE, normalize = FALSE, color_by = NULL,
                    dimension = NULL, context = NULL, header = "total", inside = NULL, respondents = NULL,
                    min_n = NULL, x_title = NULL, y_title = NULL, reference = NULL, highlight = NULL,
                    key_title = NULL, reference_legend = FALSE,
                    panel_columns = NULL) {
  columns <- renamed_argument("bars", "columns", "panel_columns", columns, panel_columns)
  if (!is.null(size)) check_size_preset(size)
  check_columns(data, list(category, value, by, facet, color_by, respondents))
  if (!(isTRUE(labels) || isFALSE(labels))) {
    stop(sprintf(paste("hairline: bars: labels must be TRUE or FALSE (the values at the bars); got %s. To rename",
                       "categories, recode the column '%s' first, e.g. with factor(..., labels =)"), class(labels)[1],
                 category), call. = FALSE)
  }
  value_given <- !is.null(value)
  kept <- without_small_categories(data, category, min_n, "bars")
  data <- kept$data
  respondent_n <- list()
  if (!is.null(respondents)) {
    check_respondents(value, by, percent || normalize)
    shared <- respondent_shares(data, category, facet, respondents)
    data <- shared$data
    value <- ".share"
    respondent_n <- shared$n
  }
  counted <- with_counts(data, value)
  stacked <- stacked && !is.null(by)
  divide <- share_base(percent, normalize, stacked, !is.null(by) && by != category,
                       !value_given && is.null(respondents))
  given_shares <- percent && value_given && is.null(divide)
  if (percent && value_given && !normalize && identical(divide, "category")) {
    warn_incomplete_shares(counted$data, category, facet, value)
  }
  percent <- percent || normalize || !is.null(respondents)
  if (!is.null(color_by) && is.null(by)) {
    stop("hairline: bars: color_by needs by =, the groups it colours", call. = FALSE)
  }
  check_bar_survey(show_n, header, inside, context, by, stacked, facet)
  check_labels(counted$data, c(by, facet), "bars")
  check_top(top, scales)
  groups <- if (is.null(by)) "" else group_names(counted$data[[by]])
  column <- identical(show_n, "column")
  options <- list(top = top, other = other %||% word("other"), context = as.character(context), stacked = stacked,
                  value_given = value_given, given_shares = given_shares, answers = respondents)
  if (is.null(sort) && is.null(order) && numbered(counted$data[[category]])) {
    # Years and other numbered categories keep their own order, lowest first, as on any axis.
    shown <- unique(as.character(stats::na.omit(counted$data[[category]])))
    order <- shown[order(as.numeric(shown))]
  }
  panels <- facet_panels(counted$data, category, counted$value, by, facet, order,
                         sort %||% if (is.null(by) || stacked) "value" else "given", groups, options)
  if (column || isTRUE(show_n) || normalize) {
    named <- names_with_n(panels, column || isTRUE(show_n), counted$value)
    if (!column) panels <- named
  }
  every <- unique(unlist(lapply(panels, `[[`, "names")))
  check_partial(partial, every, "bars")
  check_context(as.character(context), every)
  columns <- columns %||% if (is.null(facet)) 1 else min(length(panels), 2)
  if ((column || !is.null(inside)) && isFALSE(horizontal)) {
    stop("hairline: bars: show_n = 'column' and inside = 'name' need horizontal bars", call. = FALSE)
  }
  if (column || !is.null(inside)) horizontal <- TRUE
  shown <- list(stacked = stacked, labels = labels, percent = percent, divide = divide, value = counted$value,
                value_given = value_given, given_shares = given_shares,
                shared_values = if (!is.null(facet) && scales == "shared") {
                  unlist(lapply(panels, function(parts) parts$table$.value))
                })
  if (is.null(horizontal)) {
    horizontal <- bars_lie_down(panels, category, by, shown, size %||% "onehalf", columns)
    # Titles name what an axis shows, so bars hairline turns take their titles along.
    if (horizontal) {
      swapped <- x_title
      x_title <- y_title
      y_title <- swapped
    }
  }
  caption <- with_caption(caption, partial_caption(partial), if (!is.null(respondents)) word("several_answers"),
                          c(kept$note, missing_notes(do.call(rbind, lapply(panels, `[[`, "missing")))))
  drawn <- c(shown, list(horizontal = horizontal, partial = partial, facet = facet, context = as.character(context),
                         inside = inside, cap = if (percent && !given_shares) 1 else Inf,
                         plot_width = bar_plot_width(size %||% "onehalf", columns, panels, column),
                         coloured = bar_colours(counted$data, by, groups, color_by, colors, dimension)))
  plot <- bar_plot(panels, counted, category, by, drawn) +
    ggplot2::labs(title = title %||% bars_title(counted$value, category, by), subtitle = subtitle, caption = caption,
                  x = NULL, y = NULL) + theme_hairline() +
    # Value labels may reach past the last break, as in Python, where they are never clipped.
    ggplot2::coord_cartesian(clip = "off")
  if (!is.null(facet)) {
    plot <- plot + ggplot2::facet_wrap(ggplot2::vars(.data$.facet), ncol = columns,
                                       scales = bar_facet_scales(scales, horizontal))
    headers <- bar_facet_headers(panels, header, respondent_n, given_shares, shown$shared_values)
    for (entry in headers) plot <- plot + entry
  }
  if (percent) {
    plot <- plot + if (horizontal) scale_x_hairline(percent = TRUE) else scale_y_hairline(percent = TRUE)
  } else if (is_whole(stats::na.omit(unlist(lapply(panels, function(panel) panel$table$.value))))) {
    plot <- plot + hairline_position_scale(if (horizontal) "x" else "y", FALSE, NULL, NULL, whole = TRUE)
  }
  if (column) plot@meta$hairline_side_numbers <- bar_side_numbers(panels)
  if (labels && horizontal && !stacked && is.null(inside)) {
    plot@meta$hairline_min_plot <- max(plot@meta$hairline_min_plot %||% 0,
                                       bars_side_by_side_room(panels, groups, columns, hl_settings()))
  }
  plot@meta$hairline_size <- size
  series <- if (is.null(by)) character() else unique(unname(drawn$coloured$series %||% groups))
  plot <- chart_options(plot, "bars", series, x_title = x_title, y_title = y_title, reference = reference,
                        reference_legend = reference_legend,
                        reference_axis = if (horizontal) "x" else "y", highlight = highlight, key_title = key_title)
  plot@meta$hairline_description <- bars_description(panels, category, by, groups,
                                                     shown, !is.null(facet))
  plot
}

# Categories that are all numbers (years, 1, 2, ...), so their order is their own. As Python's numbered().
numbered <- function(values) {
  shown <- as.character(stats::na.omit(values))
  length(shown) > 0 && !anyNA(suppressWarnings(as.numeric(shown)))
}

# The bars of every panel (or, with `inside = "name"`, the named segments of one) on their category axis.
bar_plot <- function(panels, counted, category, by, options) {
  if (!is.null(options$inside)) {
    return(named_plot(ggplot2::ggplot(), panels[[1]], category, by, options))
  }
  built <- bar_frames(panels, category, by, options$horizontal, options)
  plot <- ggplot2::ggplot() +
    bar_layers(built$frames, options$coloured$colours, options$horizontal, options$stacked, options$labels,
               options$percent, options$coloured$series, length(options$partial) > 0, options$context,
               options$cap, options$plot_width) +
    bar_category_scale(options$horizontal, built$labels)
  if (options$stacked && options$labels) {
    plot@meta$hairline_inside <- stacked_inside(built$frames, options$coloured$colours, options$horizontal,
                                                options$percent)
  }
  plot
}

# Each segment's value inside it, a label the frame shows only where the segment holds it both ways (its length, less
# a pad either side, and its thickness). As Python's stacked_labels().
stacked_inside <- function(frames, colours, horizontal, percent) {
  rules <- hl_tokens()$bars
  style <- list(neutral = hl_settings()$neutral)
  entries <- list()
  for (panel in seq_along(frames)) {
    frame <- frames[[panel]]
    largest <- if (percent) 1 else max(tapply(pmax(frame$value, 0), frame$category, sum),
                                       tapply(pmax(-frame$value, 0), frame$category, sum), na.rm = TRUE)
    frame <- frame[order(frame$category, frame$group), , drop = FALSE]
    ups <- downs <- stats::setNames(numeric(nlevels(frame$category)), levels(frame$category))
    for (row in seq_len(nrow(frame))) {
      value <- frame$value[row]
      key <- as.character(frame$category[row])
      low <- if (value >= 0) ups[[key]] else downs[[key]]
      if (value >= 0) ups[[key]] <- low + value else downs[[key]] <- low + value
      if (value == 0 || abs(value) < rules$segment_min * largest) next
      entries[[length(entries) + 1]] <- list(panel = panel, start = min(low, low + value), end = max(low, low + value),
                                             at = as.integer(frame$category[row]), vertical = !horizontal,
                                             thickness = rules$width * 0.92, text = frame$label[row],
                                             colour = contrast_text(colours[[as.character(frame$group[row])]], style))
    }
  }
  entries
}

# The least plot height, in base sizes, at which the values beside horizontal bars side by side stand apart: each bar
# as tall as its value's cap height and descender with `ticks.label_rows_gap` between neighbours, as the y labels
# keep. One bar per row needs nothing more than its row's label. As Python's side_by_side_room().
bars_side_by_side_room <- function(panels, groups, columns, settings) {
  if (length(groups) < 2) return(0)
  tokens <- hl_tokens()
  metrics <- font_metrics()
  pitch <- role_size(settings, "label") * (metrics$cap_height + metrics$descender + tokens$ticks$label_rows_gap)
  bar <- tokens$bars$width / length(groups)
  span <- max(vapply(panels, function(panel) length(panel$names), numeric(1))) - 1 + 2 * tokens$bars$category_pad
  rows <- ceiling(length(panels) / columns)
  pitch * span / bar * rows / settings$base_size
}
