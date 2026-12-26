# Interactive HTML, mirroring the Python interactive module: the static SVG plus targets for
# tooltips and series highlighting, drawn by the script shared with the Python package. Targets in pt from the top-left.

# Data layers that stay out of interactive targets (fit lines, density outlines, jittered points).
static_layer <- function(layer) {
  layer$hairline_static <- TRUE
  layer
}

interactive_numbers <- function(values, percent, digits = NULL) {
  if (percent) {
    digits <- digits %||% auto_digits(values * 100, coarse = TRUE)
    return(format_percents(snap_noise(values), digits))
  }
  digits <- digits %||% auto_digits(values)
  format_numbers(snap_noise(values), digits)
}

is_percent_scale <- function(scale) isTRUE(scale$hairline$percent)

# Values as their scale labels them: percentages on a share scale, with the scale's own digits, else the chart's
# (chart_digits()), else those the shared rule gives.
scale_numbers <- function(scale, values, digits = NULL) {
  if (isTRUE(scale$hairline$years)) return(sprintf("%.0f", values))
  interactive_numbers(values, is_percent_scale(scale), scale$hairline$digits %||% digits)
}

# The decimals a chart gave the numbers of panel `index`: `own` holds them (one for every panel, or one each) and
# whether they are those of percentages. NULL without them, and where the scale writes the other kind of number.
chart_digits <- function(own, index, scale) {
  if (is.null(own) || !identical(isTRUE(own$percent), is_percent_scale(scale))) return(NULL)
  digits <- rep_len(own$digits, index)[index]
  if (!is.na(digits)) digits
}

# ISO dates in the data's own time zone, with the clock time when any point has one (and its seconds when any has
# those), so hourly or second-apart points stay apart.
datetime_texts <- function(values, zone) {
  moments <- as.POSIXct(round(values), origin = "1970-01-01", tz = zone %||% "UTC")
  seconds <- any(format(moments, "%S") != "00")
  timed <- seconds || any(format(moments, "%H:%M") != "00:00")
  day <- locale_symbols(NULL)$date_format
  format(moments, if (seconds) paste(day, "%H:%M:%S") else if (timed) paste(day, "%H:%M") else day)
}

# Values for the data download, which a program reads: unrounded (12 digits), with a plain minus and point and no
# thousands separator; percentages on a share scale, whose column says so. As Python's download_numbers().
download_numbers <- function(values, percent = FALSE) {
  # Adding 0 turns a negative zero into 0.
  sprintf("%.12g", as.numeric(values) * (if (percent) 100 else 1) + 0)
}

# X values for the data download; empty where the tip's text (a category, a date, a time of day) is written.
x_numbers <- function(scale, values) {
  worded <- isTRUE(scale$hairline$time) || scale$is_discrete() ||
    inherits(scale, c("ScaleContinuousDate", "ScaleContinuousDatetime"))
  if (worded) return(rep("", length(values)))
  download_numbers(values, is_percent_scale(scale))
}

# What joins two values in a tooltip: a comma, or a semicolon where the comma is the decimal mark (de). As Python's
# pair_separator().
pair_separator <- function() locale_symbols(NULL)$pair_separator

# Hours since midnight as a time of day: 7.25 is "07:15", 25.5 is "01:30".
clock_text <- function(hours) {
  minutes <- round(as.numeric(hours) * 60) %% 1440
  sprintf("%02d:%02d", minutes %/% 60, minutes %% 60)
}

# X (or y) values as text: the time of day on a time-of-day scale, ISO dates on a date scale, category names on a
# discrete scale, else numbers.
axis_texts <- function(params, scale, values) {
  if (isTRUE(scale$hairline$time)) return(clock_text(values))
  if (scale$is_discrete()) {
    labels <- params$get_labels()
    return(vapply(round(values), function(position) {
      if (position >= 1 && position <= length(labels)) as.character(labels[[position]]) else ""
    }, character(1)))
  }
  if (inherits(scale, "ScaleContinuousDate")) {
    return(format(as.Date(values, origin = "1970-01-01"), locale_symbols(NULL)$date_format))
  }
  if (inherits(scale, "ScaleContinuousDatetime")) return(datetime_texts(values, scale$timezone))
  scale_numbers(scale, values)
}

colour_hex <- function(colour) tolower(substr(grDevices::rgb(t(grDevices::col2rgb(colour)), maxColorValue = 255), 1, 7))

# "Series: x, y", or the values alone for a plot without a series name or title.
tip_text <- function(name, values) if (nzchar(name)) paste0(name, ": ", values) else values

# The names of a tip's two values in the data download: the axis titles, x before y for points and lines, the
# category before the value for bars (on the vertical axis when they lie down); without a title, "x" for points'
# first value and the locale's words for a category and a value. A share's column says "(%)". As Python's
# value_columns().
value_columns <- function(parts, kind, context) {
  shares <- c(is_percent_scale(context$x_scale), is_percent_scale(context$y_scale))
  across <- if (is_text(parts$x_title)) parts$x_title else NULL
  up <- if (is_text(parts$y_title)) parts$y_title else NULL
  if (kind == "points") {
    return(list(percent_column(across %||% "x", shares[1]), percent_column(up %||% word("csv_value"), shares[2])))
  }
  if (kind == "bars_horizontal") {
    return(list(up %||% word("csv_category"), percent_column(across %||% word("csv_value"), shares[1])))
  }
  list(across %||% word("csv_category"), percent_column(up %||% word("csv_value"), shares[2]))
}

percent_column <- function(name, percent) {
  if (percent && !grepl("%", name, fixed = TRUE)) paste(name, "(%)") else name
}

# What the page needs to write the data download: its column words and button text in the plot's locale, the
# decimal mark, the separator (a semicolon where the comma is the decimal mark, as spreadsheets there expect) and the
# file's name, from the title. As Python's csv_options().
csv_options <- function(parts) {
  list(series = word("csv_series"), value = word("csv_value"), download = word("csv_download"),
       file = csv_file(parts$title), decimal = locale_symbols(NULL)$decimal,
       separator = if (locale_symbols(NULL)$decimal == ",") ";" else ",")
}

# "Admissions by sex.csv": the title without the characters a file name cannot hold, at most 80 of them; "data.csv"
# without a title. As Python's csv_file().
csv_file <- function(title) {
  name <- if (is_text(title)) gsub('[\\\\/:*?"<>|[:cntrl:]]+', "-", title) else ""
  trim <- function(text) gsub("^[ .-]+|[ .-]+$", "", text)
  name <- trim(substr(trim(name), 1, 80))
  paste0(if (nzchar(name)) name else "data", ".csv")
}

series_named <- function(colour, parts, index) {
  items <- Filter(function(item) !is.null(item$colour) && colour_hex(item$colour) == colour_hex(colour), parts$legend)
  if (length(items)) return(items[[1]]$label)
  header <- panel_header_for(parts, index)
  # A header that names the fit's numbers ("Linear fit") does not name the points drawn under it.
  named <- !is.null(header$name) && !identical(header$name, word("linear_fit", parts$settings$locale))
  (if (named) header$name else parts$title) %||% ""
}

# The panels in reading order (row by row), as the frame lays them out.
panel_order <- function(built) {
  layout <- built@layout$layout
  as.character(layout$PANEL[order(layout$ROW, layout$COL)])
}

panel_position <- function(built) {
  ordered <- panel_order(built)
  function(panel) match(as.character(panel), ordered)
}

data_to_pt <- function(box, params) {
  x_range <- params$x$continuous_range
  y_range <- params$y$continuous_range
  function(x, y) {
    cbind(box[1] + (x - x_range[1]) / diff(x_range) * box[3],
          box[2] + box[4] - (y - y_range[1]) / diff(y_range) * box[4])
  }
}

step_points <- function(x, y) {
  if (length(x) < 2) return(cbind(x, y))
  count <- length(x)
  # Each later point after a corner at its own x and the previous y; built at once, not grown point by point.
  unname(cbind(c(x[1], rep(x[-1], each = 2)), c(y[1], as.vector(rbind(y[-count], y[-1])))))
}

panel_context <- function(parts, plan, panel) {
  built <- parts$built
  layout <- built@layout$layout
  index <- panel_position(built)(panel)
  row <- layout[as.character(layout$PANEL) == as.character(panel), , drop = FALSE]
  box <- fitted_box(plan$layout$panels[[index]], parts$aspect)
  params <- built@layout$panel_params[[as.integer(panel)]]
  y_scale <- built@layout$panel_scales_y[[row$SCALE_Y[1]]]
  list(index = index, box = box, params = params, to_pt = data_to_pt(box, params),
       x_scale = built@layout$panel_scales_x[[row$SCALE_X[1]]], y_scale = y_scale,
       y_digits = chart_digits(parts$chart_digits, index, y_scale))
}

# Missing values get no tip; ggplot leaves them out of the drawn line too.
# The stretches of a line between missing values, where ggplot breaks it: row numbers per stretch.
finite_runs <- function(rows) {
  finite <- which(is.finite(rows$x) & is.finite(rows$y))
  unname(split(finite, cumsum(c(1, diff(finite) > 1))))
}

line_targets <- function(data, geom, parts, plan, scaled, series = NULL) {
  if (!any(is.finite(data$x) & is.finite(data$y))) return(list())
  groups <- split(data, list(data$PANEL, data$group), drop = TRUE)
  groups <- Filter(function(rows) any(is.finite(rows$x) & is.finite(rows$y)), groups)
  lapply(groups, function(rows) {
    context <- panel_context(parts, plan, rows$PANEL[1])
    runs <- finite_runs(rows)
    paths <- lapply(runs, function(run) {
      if (geom == "GeomStep") step_points(rows$x[run], rows$y[run]) else cbind(rows$x[run], rows$y[run])
    })
    rows <- rows[unlist(runs), , drop = FALSE]
    name <- series %||% series_named(rows$colour[1], parts, context$index)
    width <- rows$linewidth[1] * ggplot2::.pt * 0.75 * if (scaled) line_scale(context$box[3]) else 1
    list(name = name, color = colour_hex(rows$colour[1]), columns = value_columns(parts, "points", context),
         marks = lapply(paths, function(path) list(line = context$to_pt(path[, 1], path[, 2]), width = width)),
         tips = point_tips(rows, context, name))
  })
}

# A tip per point: its text, its two values as written, and as the data download writes them. As Python's
# point_tips().
point_tips <- function(rows, context, name) {
  at <- context$to_pt(rows$x, rows$y)
  xs <- axis_texts(context$params$x, context$x_scale, rows$x)
  ys <- scale_numbers(context$y_scale, rows$y, context$y_digits)
  raw_xs <- x_numbers(context$x_scale, rows$x)
  raw_ys <- download_numbers(rows$y, is_percent_scale(context$y_scale))
  lapply(seq_len(nrow(rows)), function(index) {
    list(at = at[index, ], text = tip_text(name, paste0(xs[index], pair_separator(), ys[index])),
         values = list(xs[index], ys[index]), raw = list(raw_xs[index], raw_ys[index]))
  })
}

point_targets <- function(data, parts, plan) {
  data <- data[data$shape %in% c(16, 19) & is.finite(data$x) & is.finite(data$y), , drop = FALSE]
  if (!nrow(data)) return(list())
  lapply(split(data, list(data$PANEL, data$colour), drop = TRUE), function(rows) {
    context <- panel_context(parts, plan, rows$PANEL[1])
    name <- series_named(rows$colour[1], parts, context$index)
    at <- context$to_pt(rows$x, rows$y)
    radius <- rows$size[1] * ggplot2::.pt * 0.75 / 2
    list(name = name, color = colour_hex(rows$colour[1]), columns = value_columns(parts, "points", context),
         marks = lapply(seq_len(nrow(rows)), function(index) list(dot = at[index, ], r = radius)),
         tips = point_tips(rows, context, name))
  })
}

# The bars' values as their labels write them (in `digits`, the chart's decimals), a small one with the decimals that
# show it. Percentages keep the finer decimals of the shared rule, but never read 0% or 100% for a part that is
# neither. As Python's bar_texts().
bar_texts <- function(scale, values, digits) {
  if (!is.null(scale$hairline$digits) || is.null(digits)) return(scale_numbers(scale, values))
  if (is_percent_scale(scale)) {
    digits <- max(digits, auto_digits(values * 100, coarse = TRUE))
    return(vapply(values, part_text, character(1), digits = digits))
  }
  vapply(values, function(value) interactive_numbers(value, FALSE, places_showing(value, digits)), character(1))
}

bar_targets <- function(data, parts, plan, digits = NULL) {
  # A combination without a value has no bar, and so no tooltip and no row in the data download.
  drawn <- is.finite(data$xmin) & is.finite(data$xmax) & is.finite(data$ymin) & is.finite(data$ymax)
  data <- data[drawn, , drop = FALSE]
  if (!nrow(data)) return(list())
  lapply(split(data, list(data$PANEL, data$fill), drop = TRUE), function(rows) {
    context <- panel_context(parts, plan, rows$PANEL[1])
    horizontal <- isTRUE(rows$flipped_aes[1])
    name <- series_named(rows$fill[1], parts, context$index)
    top_left <- context$to_pt(rows$xmin, rows$ymax)
    bottom_right <- context$to_pt(rows$xmax, rows$ymin)
    # A bar's value with its sign: a bar (or stacked segment) that lies below zero is negative.
    values <- if (horizontal) ifelse(rows$xmax <= 0, rows$xmin - rows$xmax, rows$xmax - rows$xmin) else
      ifelse(rows$ymax <= 0, rows$ymin - rows$ymax, rows$ymax - rows$ymin)
    value_scale <- if (horizontal) context$x_scale else context$y_scale
    texts <- bar_texts(value_scale, values, chart_digits(digits, context$index, value_scale))
    raw <- download_numbers(values, is_percent_scale(value_scale))
    categories <- if (horizontal) axis_texts(context$params$y, context$y_scale, (rows$ymin + rows$ymax) / 2) else
      axis_texts(context$params$x, context$x_scale, (rows$xmin + rows$xmax) / 2)
    lefts <- pmin(top_left[, 1], bottom_right[, 1])
    tops <- pmin(top_left[, 2], bottom_right[, 2])
    widths <- abs(bottom_right[, 1] - top_left[, 1])
    heights <- abs(bottom_right[, 2] - top_left[, 2])
    list(name = name, color = colour_hex(rows$fill[1]),
         columns = value_columns(parts, if (horizontal) "bars_horizontal" else "bars", context),
         marks = lapply(seq_len(nrow(rows)), function(index) {
           list(rect = c(lefts[index], tops[index], widths[index], heights[index]))
         }),
         tips = lapply(seq_len(nrow(rows)), function(index) {
           list(at = c(lefts[index] + widths[index] / 2, tops[index]),
                text = tip_text(name, paste0(categories[index], pair_separator(), texts[index])),
                values = list(categories[index], texts[index]), raw = list("", raw[index]))
         }))
  })
}

layer_targets <- function(parts, plan, index) {
  layer <- parts$built@plot@layers[[index]]
  data <- parts$built@data[[index]]
  skipped <- isTRUE(layer$hairline_static) || isTRUE(layer$hairline_fixed) || isTRUE(layer$hairline_secondary)
  if (skipped || !nrow(data)) return(list())
  geom <- class(layer$geom)[1]
  if (geom %in% c("GeomLine", "GeomPath", "GeomStep")) {
    return(unname(line_targets(data, geom, parts, plan, TRUE, layer$hairline_series)))
  }
  if (geom == "GeomPoint") return(unname(point_targets(data, parts, plan)))
  if (geom == "GeomCol") return(unname(bar_targets(data, parts, plan, layer$hairline_digits)))
  list()
}

drawn_targets <- function(shapes) {
  found <- list()
  for (shape in shapes) {
    if (is.null(shape$series)) next
    entry <- found[[shape$series]] %||% list(name = shape$series, color = shape$fill %||% shape$color,
                                             marks = list(), tips = list())
    # A shape that is only hovered (a PRISMA box under its text) is not drawn over the veil.
    hit <- if (isTRUE(shape$hover_only)) list(hit = TRUE) else list()
    if (shape$kind == "polygon") {
      entry$marks[[length(entry$marks) + 1]] <- c(list(polygon = shape_points(shape), alpha = shape$alpha %||% 1),
                                                  hit)
    } else if (shape$kind == "line") {
      entry$marks[[length(entry$marks) + 1]] <- c(list(line = shape_points(shape), width = shape$width), hit)
    }
    if (!is.null(shape$tip)) entry$tips[[length(entry$tips) + 1]] <- list(at = shape$tip_at, text = shape$tip)
    found[[shape$series]] <- entry
  }
  unname(found)
}

# The boxes charts registered as tooltip targets (plot@meta$hairline_hover: lanes cells, swimlane bars): one row per
# box with its panel, series name, colour, corners in data units and text.
hover_targets <- function(parts, plan) {
  hover <- parts$hover
  if (is.null(hover) || !nrow(hover)) return(list())
  lapply(seq_len(nrow(hover)), function(index) {
    row <- hover[index, ]
    box <- fitted_box(plan$layout$panels[[row$panel]], parts$aspect)
    x_range <- parts$x_ranges[[row$panel]]
    y_range <- parts$y_ranges[[row$panel]]
    xs <- box[1] + (c(row$x0, row$x1) - x_range[1]) / diff(x_range) * box[3]
    ys <- box[2] + box[4] - (c(row$y1, row$y0) - y_range[1]) / diff(y_range) * box[4]
    rect <- c(min(xs), min(ys), abs(diff(xs)), abs(diff(ys)))
    list(name = row$name, color = colour_hex(row$colour), marks = list(list(rect = rect)),
         tips = list(list(at = c(rect[1] + rect[3] / 2, rect[2]), text = row$text)))
  })
}

registered_style <- c("alpha", "width", "r", "color", "edge", "edge_width", "hit")

# A mark registered in plot@meta$hairline_targets, from the panel's data to pt; sizes and colours as given. As
# Python's registered_mark().
registered_mark <- function(mark, to_pt) {
  found <- mark[intersect(names(mark), registered_style)]
  if (!is.null(mark$rect)) {
    corners <- to_pt(mark$rect[c(1, 3)], mark$rect[c(4, 2)])
    found$rect <- c(min(corners[, 1]), min(corners[, 2]), abs(diff(corners[, 1])), abs(diff(corners[, 2])))
  }
  for (kind in c("polygon", "line")) {
    if (!is.null(mark[[kind]])) found[[kind]] <- to_pt(mark[[kind]][, 1], mark[[kind]][, 2])
  }
  for (kind in c("dot", "diamond")) {
    if (!is.null(mark[[kind]])) found[[kind]] <- as.vector(to_pt(mark[[kind]][1], mark[[kind]][2]))
  }
  found
}

# Tips as given, and values written as their scale labels them, after the series name ("Group: 12.3"); the values of
# one target share their digits, as Python's registered_tips().
registered_tips <- function(target, context) {
  texts <- vapply(target$tips, function(tip) tip$text %||% "", character(1))
  for (axis in c("x", "y")) {
    valued <- which(vapply(target$tips, function(tip) !is.null(tip$value) && identical(tip$axis %||% "y", axis),
                           logical(1)))
    if (!length(valued)) next
    scale <- if (axis == "x") context$x_scale else context$y_scale
    values <- vapply(target$tips[valued], `[[`, numeric(1), "value")
    texts[valued] <- tip_text(target$name, scale_numbers(scale, values, if (axis == "y") context$y_digits))
  }
  lapply(seq_along(target$tips), function(index) {
    at <- target$tips[[index]]$at
    list(at = as.vector(context$to_pt(at[1], at[2])), text = texts[index])
  })
}

# The series charts registered in plot@meta$hairline_targets (raincloud groups, ridges, study overview rows), each
# on its panel in reading order; as Python's registered_targets().
registered_targets <- function(parts, plan) {
  if (!length(parts$targets)) return(list())
  ordered <- panel_order(parts$built)
  lapply(parts$targets, function(target) {
    context <- panel_context(parts, plan, ordered[target$panel])
    list(name = target$name, color = colour_hex(target$colour),
         marks = lapply(target$marks, registered_mark, to_pt = context$to_pt),
         tips = registered_tips(target, context))
  })
}

merge_targets <- function(series) {
  merged <- list()
  for (entry in series) {
    # Keyed with a prefix: a list has no element named "", so two unnamed series would stay apart.
    key <- paste0("name:", entry$name)
    if (is.null(merged[[key]])) {
      merged[[key]] <- entry
    } else {
      merged[[key]]$marks <- c(merged[[key]]$marks, entry$marks)
      merged[[key]]$tips <- c(merged[[key]]$tips, entry$tips)
    }
  }
  unname(merged)
}

legend_targets <- function(parts, plan) {
  centers <- plan$layout$legend_row_centers
  line <- role_size(parts$settings, "label") * (1 + hl_tokens()$type$line_gap)
  lapply(Filter(function(entry) entry$row + 1 <= length(centers), plan$placed), function(entry) {
    list(name = entry$label, box = c(entry$x, centers[entry$row + 1] - line / 2, entry$right - entry$x, line))
  })
}

# The data layers' targets and the registered boxes; a composed figure (hl_rows()) collects them from each of its
# charts, laid out in the panels that chart took.
series_targets <- function(parts, plan) {
  if (!is.null(parts$members)) {
    return(unlist(lapply(parts$members, function(member) {
      member_plan <- plan
      member_plan$layout$panels <- plan$layout$panels[member$panels]
      series_targets(member$parts, member_plan)
    }), recursive = FALSE))
  }
  c(unlist(lapply(seq_along(parts$built@data), function(index) layer_targets(parts, plan, index)), recursive = FALSE),
    hover_targets(parts, plan), registered_targets(parts, plan))
}

plot_targets <- function(parts, plan) {
  series <- series_targets(parts, plan)
  settings <- parts$settings
  rules <- hl_tokens()$interactive
  style <- list(ink = settings$neutral$ink, surface = settings$neutral$surface, axis = settings$neutral$axis,
                font = settings$font, size = role_size(settings, "label"), veil = rules$veil, hit = rules$hit_pt)
  targets <- list(version = 1, width = plan$size[1], height = plan$size[2], style = style, csv = csv_options(parts),
                  panels = lapply(seq_along(parts$panels), function(index) {
                    fitted_box(plan$layout$panels[[index]], parts$aspect)
                  }),
                  series = merge_targets(c(series, drawn_targets(plan$shapes))), legend = legend_targets(parts, plan))
  # Every number to 0.01 pt, the coordinates of lines and outlines (matrices) too, as Python's rounded().
  targets <- rapply(targets, function(value) if (is.numeric(value)) round(value, 2) else value, how = "replace")
  if (is.null(parts$scene)) return(targets)
  c(targets, list(scenes = list(scene_target(parts, fitted_box(plan$layout$panels[[1]], parts$aspect)))))
}

# Decimals of a scene's cube coordinates: finer than the targets' pt, so the turned surface starts where the static
# one is drawn. As Python's SCENE_DIGITS.
scene_digits <- 5

# The surface's scene, its tooltip texts and the limits of turning it, for the script to draw it again from the
# reader's angle. As Python's scene_targets().
scene_target <- function(parts, box) {
  rules <- hl_tokens()$surface
  turning <- rules[c("elevation_limits", "turn_step", "tilt_step", "drag_degrees_per_pt")]
  measure <- measure_for(parts$settings)
  style <- drawing_style(parts$settings)
  scene <- surface_scene(parts$scene, measure, style)
  hint <- word("turn_hint", parts$settings$locale)
  rapply(c(list(panel = 0), scene, list(tips = parts$scene$tips, turning = turning, hint = hint),
           scene_pair_target(parts$scene, scene, box, measure, style)),
         function(value) round(value, scene_digits), classes = "numeric", how = "replace")
}

# For a surface with its heatmap beside it: the surface's own box, and the heatmap's box and cells as
# c(x, y, width, height, column, row) in pt. As Python's pair_targets().
scene_pair_target <- function(spec, scene, box, measure, style) {
  if (is.null(spec$flat)) return(list())
  layout <- surface_pair_layout(scene, heatmap_scene(spec$flat, measure, style), box)
  list(box = layout$box, flat = list(box = layout$flat_box, cells = layout$cells))
}

interactive_targets <- function(plot, size = NULL, width_mm = NULL, height_mm = NULL) {
  with_plot_settings(plot, {
    framed <- frame_plan(plot, size, width_mm, height_mm, "html export")
    plot_targets(framed$parts, framed$plan)
  })
}

# Evaluates `code` with the settings the plot was made with (its locale for tooltip numbers), so a later change of
# the session's settings does not reach a plot made before it.
with_plot_settings <- function(plot, code) {
  settings <- plot@meta$hairline_settings
  if (is.null(settings)) return(code)
  previous <- hairline_state$settings
  hairline_state$settings <- settings
  on.exit(hairline_state$settings <- previous)
  code
}

interactive_asset <- function(name) {
  paste(readLines(system.file("interactive", name, package = "hairline"), encoding = "UTF-8", warn = FALSE),
        collapse = "\n")
}

face_weights <- c(400, 500, 600)

bundled_font_files <- function() {
  weights <- c(Regular = 400, Medium = 500, SemiBold = 600)
  files <- hl_tokens()$interactive$fonts
  data.frame(path = vapply(files, function(file) system.file("fonts", file, package = "hairline"), character(1)),
             low = unname(weights[sub("\\..*$", "", sub("^[^-]*-", "", files))]),
             high = unname(weights[sub("\\..*$", "", sub("^[^-]*-", "", files))]))
}

# The files the system draws `family` with, per weight of the faces it has (one file may serve several); a
# collection (.ttc) cannot be embedded and is left to the reader's installed fonts, as is a family that is not
# installed.
installed_font_files <- function(family) {
  if (!font_available(family)) return(data.frame(path = character(), low = numeric(), high = numeric()))
  weights <- sort(unique(vapply(face_weights, face_weight, numeric(1), family = family)))
  paths <- systemfonts::match_fonts(family, weight = weights)$path
  usable <- grepl("\\.(ttf|otf)$", paths, ignore.case = TRUE, useBytes = TRUE)
  found <- unique(paths[usable])
  data.frame(path = found, low = vapply(found, function(path) min(weights[paths == path]), numeric(1)),
             high = vapply(found, function(path) max(weights[paths == path]), numeric(1)))
}

# The figure's font as data URIs under its own name, so the page renders with the font the layout was measured
# with: the bundled files for the bundled family, else the installed files of the requested one.
font_faces <- function(family) {
  files <- if (identical(family, hl_tokens()$font$family)) bundled_font_files() else installed_font_files(family)
  paste0(vapply(seq_len(nrow(files)), function(index) {
    path <- files$path[index]
    opentype <- grepl("\\.otf$", path, ignore.case = TRUE, useBytes = TRUE)
    weight <- if (files$low[index] == files$high[index]) files$low[index] else
      paste(files$low[index], files$high[index])
    data <- jsonlite::base64_enc(readBin(path, "raw", file.info(path)$size))
    sprintf("@font-face{font-family:'%s';font-weight:%s;src:url(data:%s;base64,%s) format('%s')}", family, weight,
            if (opentype) "font/otf" else "font/ttf", gsub("\n", "", data), if (opentype) "opentype" else "truetype")
  }, character(1)), collapse = "")
}

# What every figure on a page shares: the fonts, the styles, the reading rules and (for a surface) the scene script. A
# figure carries them itself, or a page of several (a report) carries them once for all. As Python's shared_assets().
shared_assets <- function(families, scenes) {
  faces <- paste(vapply(unique(families), font_faces, character(1)), collapse = "")
  scene_script <- if (scenes) paste0("<script>", interactive_asset("hairline-scene.js"), "</script>") else ""
  paste0("<style>", faces, interactive_asset("hairline.css"), "</style><script>",
         interactive_asset("hairline-reading.js"), "</script>", scene_script)
}

# One layout of the figure: its SVG, the overlay the script draws on and the tooltip's box.
view_html <- function(svg, targets, kind) {
  paste0('<div class="hairline-view hairline-', kind, '"><div class="hairline-stage">',
         substring(svg, regexpr("<svg", svg, fixed = TRUE)), '<svg class="hairline-overlay" viewBox="0 0 ',
         targets$width, " ", targets$height, '" xmlns="http://www.w3.org/2000/svg"></svg>',
         '<div class="hairline-tip"></div></div></div>')
}

# The phone layout's SVG with ids of its own, so its clip paths are not looked up in the full layout's.
own_ids <- function(svg) gsub("(\\bid=[\"']|url\\(#|href=[\"']#)", "\\1phone-", svg, perl = TRUE)

# One <figure>: static SVG, overlay, tooltip box, targets and script, and with `phone` (its svg and targets) the layout
# shown on a narrow screen. With `assets` it is self-contained (embeddable as is); without, the page gives
# shared_assets() once.
figure_html <- function(svg, targets, family, alt = "", assets = TRUE, phone = NULL) {
  views <- view_html(svg, targets, "full")
  if (!is.null(phone)) views <- paste0(views, view_html(own_ids(phone$svg), phone$targets, "phone"))
  rules <- hl_tokens()$phone
  targets$narrow <- list(below = rules$below_px, text = rules$least_text_px)
  targets$phone <- phone$targets
  style <- targets$style
  variables <- sprintf("--hl-ink:%s;--hl-surface:%s;--hl-axis:%s;--hl-font:'%s'", style$ink, style$surface,
                       style$axis, style$font)
  # "<" as \u003c: a label holding "</script" or "<!--<script" would otherwise end or swallow the script block.
  data <- gsub("<", "\\u003c", json_value(targets), fixed = TRUE)
  label <- gsub("<", "&lt;", gsub('"', "&quot;", gsub("&", "&amp;", alt, fixed = TRUE), fixed = TRUE), fixed = TRUE)
  own <- if (assets) shared_assets(family, length(targets$scenes) > 0) else ""
  paste0('<figure class="hairline-figure" style="', variables, '" aria-label="', label, '">', own, views,
         '<script type="application/json" class="hairline-targets">', data,
         "</script><script>", interactive_asset("hairline.js"), "</script></figure>")
}

# The widest a figure is drawn on its own page, in px: past it, a large screen would only blow the text up.
page_width <- 1120

html_page <- function(title, fragment, surface = "#ffffff", locale = "en") {
  safe <- gsub("<", "&lt;", gsub("&", "&amp;", title %||% "", fixed = TRUE), fixed = TRUE)
  paste0('<!doctype html>\n<html lang="', locale, '"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1"><title>', safe,
         "</title><style>body{margin:0;padding:16px;background:", surface, "}body>.hairline-figure{max-width:",
         page_width, "px;margin:0 auto}@media(max-width:", hl_tokens()$phone$below_px,
         "px){body{padding:4px}}</style></head><body>", fragment, "</body></html>\n")
}

# The plot as HTML (`html`): its SVG with tooltips and series highlighting (see figure_html()), with the `surface`
# colour it was drawn on, its `font` and whether it has `scenes` (what shared_assets() needs for it). As Python's
# interactive_figure().
interactive_figure <- function(plot, size, size_mm, background, assets = TRUE, download = TRUE) {
  if (!requireNamespace("svglite", quietly = TRUE)) {
    stop("hairline: HTML export needs the 'svglite' package", call. = FALSE)
  }
  view <- drawn_view(plot, size, size_mm, background)
  targets <- view$targets
  if (!isTRUE(download)) targets$csv <- NULL
  phone <- phone_view(plot, size, size_mm, background, view$svg)
  list(html = figure_html(view$svg, targets, targets$style$font, figure_alt(plot), assets, phone),
       surface = targets$style$surface, font = targets$style$font, scenes = length(targets$scenes) > 0)
}

# The plot at `size_mm` as SVG (`svg`), and what the page's script needs over it (`targets`).
drawn_view <- function(plot, size, size_mm, background) {
  svg_path <- tempfile(fileext = ".svg")
  on.exit(unlink(svg_path))
  draw_to_device(format_device("svg", svg_path, size_mm, 72, background), plot)
  targets <- interactive_targets(plot, size, size_mm[1], size_mm[2])
  # The veil over the other series and the tooltip sit on the background the plot was saved with.
  if (!is.null(background) && !identical(background, "transparent")) targets$style$surface <- colour_hex(background)
  list(svg = paste(readLines(svg_path, encoding = "UTF-8", warn = FALSE), collapse = "\n"), targets = targets)
}

# The plot laid out for a phone (see phone.R); NULL where it has no such layout, or where its own `svg` is so large
# (tens of thousands of points) that a second one would make the page slow to load.
phone_view <- function(plot, size, size_mm, background, svg) {
  if (nchar(svg, "bytes") > hl_tokens()$phone$largest_svg_mb * 1e6) return(NULL)
  phone_mm <- phone_size_mm(plot, size_mm)
  if (is.null(phone_mm)) return(NULL)
  view <- suppressWarnings(drawn_view(plot, size, phone_mm, background))
  view$targets$csv <- NULL
  view
}

write_html <- function(plot, path, size, size_mm, background, download = TRUE) {
  if (!is.null(plot@meta$hairline_tabular)) {
    settings <- plot@meta$hairline_settings %||% hl_settings()
    writeLines(html_page(plot@labels$title, table_html(plot), settings$neutral$surface, settings$locale), path,
               useBytes = TRUE)
    return(invisible(path))
  }
  figure <- interactive_figure(plot, size, size_mm, background, download = download)
  locale <- (plot@meta$hairline_settings %||% hl_settings())$locale
  writeLines(html_page(plot@labels$title %||% "", figure$html, figure$surface, locale), path, useBytes = TRUE)
}
