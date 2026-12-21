# Charts drawn in pt (donut, partition bars, Sankey): shared shape lists rendered by the frame.
# A chart stores a function in plot@meta$hairline_drawing that receives the plot box, a text-measuring
# function and the style, and returns shapes: polygons, lines and texts in pt from the top-left corner.

drawing_style <- function(settings) {
  tokens <- hl_tokens()
  base <- settings$base_size
  list(base = base, sizes = lapply(stats::setNames(nm = names(tokens$type$roles)), role_size, settings = settings),
       line_gap = tokens$type$line_gap, cap_height = font_metrics()$cap_height, neutral = settings$neutral,
       swatch = tokens$spacing$legend_swatch_square, swatch_text = tokens$spacing$legend_swatch_text,
       leader_width = tokens$reference$width * base, data_width = tokens$lines$data * base,
       axis_width = tokens$lines$axis * base, grid = tokens$lines$grid * base, descender = font_metrics()$descender,
       ascender = font_metrics()$ascender)
}

measure_for <- function(settings) {
  function(text, role, weight = NULL) text_width_pt(text, role_style(settings, role, weight))
}

shape_grob <- function(shape, height, settings) {
  if (shape$kind == "polygon") {
    points <- shape_points(shape)
    return(grid::polygonGrob(grid::unit(points[, 1], "pt"), grid::unit(height - points[, 2], "pt"),
                             gp = grid::gpar(fill = shape$fill, col = shape$edge %||% NA, alpha = shape$alpha %||% 1,
                                             lwd = (shape$edge_width %||% 0) / 0.75, linejoin = "mitre")))
  }
  if (shape$kind == "line") {
    points <- shape_points(shape)
    return(grid::linesGrob(grid::unit(points[, 1], "pt"), grid::unit(height - points[, 2], "pt"),
                           gp = grid::gpar(col = shape$color, lwd = shape$width / 0.75, lineend = "butt",
                                           linejoin = "round", lty = shape_dash(shape), alpha = shape$alpha %||% 1)))
  }
  style <- role_style(settings, shape$role, shape$weight, shape$color)
  text_grob_pt(shape$text, shape$x, shape$y, style, height, shape$align, shape$rotation %||% 0)
}

shape_dash <- function(shape) {
  if (is.null(shape$dash)) "solid" else paste(sprintf("%X", as.integer(unlist(shape$dash))), collapse = "")
}

shape_points <- function(shape) {
  if (is.matrix(shape$points)) shape$points else do.call(rbind, lapply(shape$points, as.numeric))
}

drawing_shapes <- function(parts, layout) {
  if (is.null(parts$drawing)) return(list())
  box <- fitted_box(layout$panels[[1]], parts$aspect)
  style <- drawing_style(parts$settings)
  style$data_width <- style$data_width * line_scale(box[3])
  parts$drawing(box, measure_for(parts$settings), style)
}

# Runs of filled outlines at least this long are drawn as one grob: a heatmap's 22,500 cells then cost one grob
# instead of one each, and draw the same. As Python's BATCH_FROM.
batch_from <- 64

drawing_grobs <- function(shapes, height, settings) {
  if (!length(shapes)) return(list())
  polygon <- vapply(shapes, function(shape) identical(shape$kind, "polygon"), logical(1))
  runs <- rle(polygon)
  ends <- cumsum(runs$lengths)
  grobs <- list()
  for (index in seq_along(ends)) {
    members <- shapes[(ends[index] - runs$lengths[index] + 1):ends[index]]
    grobs <- c(grobs, if (runs$values[index] && length(members) >= batch_from) {
      list(polygons_grob(members, height))
    } else {
      lapply(members, shape_grob, height = height, settings = settings)
    })
  }
  grobs
}

# Polygons as shape_grob() draws them one by one, in one grob: the same fills, outlines and alpha.
polygons_grob <- function(shapes, height) {
  points <- lapply(shapes, shape_points)
  sizes <- vapply(points, nrow, integer(1))
  all <- do.call(rbind, points)
  value <- function(name, default) vapply(shapes, function(shape) shape[[name]] %||% default, default)
  grid::polygonGrob(grid::unit(all[, 1], "pt"), grid::unit(height - all[, 2], "pt"),
                    id = rep(seq_along(sizes), sizes),
                    gp = grid::gpar(fill = value("fill", ""), col = value("edge", NA_character_),
                                    alpha = value("alpha", 1), lwd = value("edge_width", 0) / 0.75, linejoin = "mitre"))
}

drawing_texts <- function(shapes) {
  lapply(Filter(function(shape) shape$kind == "text", shapes), function(shape) c(shape$x, shape$y))
}

# Lowest point the shapes reach: outlines, texts down to their descenders, and a text turned upright (rotated 90
# degrees, anchored at its end) down to its start, its length below the anchor.
content_bottom <- function(shapes, style, measure = NULL) {
  max(vapply(shapes, function(shape) {
    if (shape$kind == "text") {
      if (is.null(shape$rotation)) return(shape$y + style$descender * style$sizes[[shape$role]])
      upright <- shape$rotation == 90 && identical(shape$align, "right") && !is.null(measure)
      return(shape$y + if (upright) measure(shape$text, shape$role, shape$weight) else 0)
    }
    max(shape_points(shape)[, 2])
  }, numeric(1)))
}

# Pixels the measuring device of fitted_size_mm() may hold: 72 dpi up to about A0, a lower resolution beyond.
fit_device_megapixels <- 16

# Charts drawn from shapes that set plot@meta$hairline_fit_height get a figure height that ends where their content
# ends (shorter, or taller when it overflows), as the Python package's fit_height() does; a plot with axes gets a
# taller figure when its frame would squeeze the panels (plan_frame(grow = TRUE)), as the Python frame does on every
# draw. The device only hosts the layout pass (hairline measures text itself), so a very large figure gets a lower
# resolution, not a buffer that grows with the square of its width. The frame is planned at the final size here,
# before any file is drawn: one that cannot be laid out is a hairline_layout_error, as save() raises
# HairlineLayoutError in Python.
fitted_size_mm <- function(plot, size_mm) {
  path <- tempfile(fileext = ".png")
  res <- min(72, sqrt(fit_device_megapixels * 1e6 / prod(size_mm / 25.4)))
  ragg::agg_png(path, width = size_mm[1], height = size_mm[2], units = "mm", res = res)
  on.exit({
    grDevices::dev.off()
    unlink(path)
  })
  frame <- ggplot2::ggplotGrob(plot)
  if (!inherits(frame, "hairline_frame")) return(size_mm)
  tryCatch({
    fitted <- fitted_frame_size_mm(plot, frame, size_mm)
    check_table(frame$parts, plan_frame(frame$parts, fitted / 25.4 * 72))
    fitted
  }, error = function(error) stop(layout_error(conditionMessage(error))))
}

fitted_frame_size_mm <- function(plot, frame, size_mm) {
  if (identical(plot@meta$hairline_fit_height, "grow")) return(grown_size_mm(frame$parts, size_mm))
  if (!isTRUE(plot@meta$hairline_fit_height)) {
    return(plan_frame(frame$parts, size_mm / 25.4 * 72, grow = TRUE)$size / 72 * 25.4)
  }
  plan <- plan_frame(frame$parts, size_mm / 25.4 * 72, floor = TRUE)
  box <- fitted_box(plan$layout$panels[[1]], frame$parts$aspect)
  slack <- box[2] + box[4] - content_bottom(plan$shapes, drawing_style(frame$parts$settings),
                                            measure_for(frame$parts$settings))
  floored_size_mm(frame$parts, c(size_mm[1], (plan$size[2] - slack) / 72 * 25.4))
}

# A drawn figure's size, never so short that its frame leaves the panel less than the least panel height.
floored_size_mm <- function(parts, size_mm) plan_frame(parts, size_mm / 25.4 * 72, floor = TRUE)$size / 72 * 25.4

# Passes of a grow-only fit: a taller panel can move content (a larger donut moves its key), so it is fitted again.
grow_passes <- 4
# Overflow in pt a grow-only fit ignores: a donut's lowest arc point may sit a rounding error past its panel.
grow_slack <- 0.01

# Charts that fill their panel unless their labels need more (plot@meta$hairline_fit_height <- "grow") get a taller
# figure when their content runs past the panel, never a shorter one, as the Python package's
# fit_height(shrink=False) does.
grown_size_mm <- function(parts, size_mm) {
  for (pass in seq_len(grow_passes)) {
    plan <- plan_frame(parts, size_mm / 25.4 * 72, floor = TRUE)
    size_mm <- plan$size / 72 * 25.4
    box <- fitted_box(plan$layout$panels[[1]], parts$aspect)
    slack <- box[2] + box[4] - content_bottom(plan$shapes, drawing_style(parts$settings), measure_for(parts$settings))
    if (slack > -grow_slack) break
    size_mm <- c(size_mm[1], size_mm[2] - slack / 72 * 25.4)
  }
  size_mm
}
