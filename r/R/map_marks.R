# Charts on map locations, in pt: dots, proportional circles (area by value), small bars per group standing on the
# location, or small donuts (area by total, segments by group); each with the extent its label keeps clear of. As
# the Python package's map_marks.py.

disc_steps <- 48

map_disc <- function(cx, cy, radius) {
  angles <- 2 * pi * (seq_len(disc_steps) - 1) / disc_steps
  cbind(cx + radius * cos(angles), cy + radius * sin(angles))
}

# Radius whose area is proportional to the value, the largest at `most`, none below `least_radius`.
scaled_radius <- function(value, largest, most, rules, base) {
  share <- if (largest > 0 && value > 0) sqrt(value / largest) else 0
  max(most * share, rules$least_radius) * base
}

round_extent <- function(at, radius) list(center = at, half = c(radius, radius), round = TRUE)

dot_mark <- function(mark, at, largest, rules, style) {
  radius <- rules$dot_radius * style$base
  shape <- list(kind = "polygon", role = "dot", name = mark$name, points = map_disc(at[1], at[2], radius),
                fill = mark$color)
  list(shapes = list(tagged_shape(shape, mark$name, mark$tip)), extent = round_extent(at, radius))
}

# Radius and colour of a place's circle; a place with 0 is a small grey dot, there but without any.
valued_disc <- function(value, color, largest, rules, style) {
  if (value == 0) return(list(radius = rules$quiet_radius * style$base, fill = style$neutral$faint))
  list(radius = scaled_radius(value, largest, rules$symbol_radius, rules, style$base), fill = color)
}

circle_mark <- function(mark, at, largest, rules, style) {
  disc <- valued_disc(mark$value, mark$color, largest, rules, style)
  radius <- disc$radius
  shape <- list(kind = "polygon", role = "symbol", name = mark$name, radius = radius,
                points = map_disc(at[1], at[2], radius), fill = disc$fill, alpha = rules$symbol_opacity,
                edge = style$neutral$surface, edge_width = rules$edge_width * style$base)
  list(shapes = list(tagged_shape(shape, mark$name, mark$tip)), extent = round_extent(at, radius))
}

# Bars side by side, centred on the location and standing on it; height by value on one scale for the map.
bar_marks <- function(mark, at, largest, rules, style) {
  base <- style$base
  width <- rules$bar_width * base
  gap <- rules$bar_gap * base
  count <- length(mark$parts)
  left <- at[1] - (count * width + (count - 1) * gap) / 2
  shapes <- list()
  top <- at[2]
  for (index in seq_len(count)) {
    part <- mark$parts[[index]]
    x <- left + (index - 1) * (width + gap)
    height <- if (largest > 0) rules$bar_height * base * part$value / largest else 0
    top <- min(top, at[2] - height)
    bar <- list(kind = "polygon", role = "bar", name = mark$name, fill = part$color,
                points = rbind(c(x, at[2]), c(x + width, at[2]), c(x + width, at[2] - height), c(x, at[2] - height)))
    shapes[[index]] <- tagged_shape(bar, part$name, part$tip)
  }
  right <- left + count * width + (count - 1) * gap
  base_line <- rbind(c(left - gap, at[2]), c(right + gap, at[2]))
  shapes[[count + 1]] <- list(kind = "line", role = "bar_base", points = base_line, color = style$neutral$ink,
                              width = style$axis_width)
  list(shapes = shapes, extent = list(center = c(at[1], (at[2] + top) / 2),
                                      half = c((right - left) / 2 + gap, (at[2] - top) / 2), round = FALSE))
}

# A small donut with its area by the location's total, segments clockwise from the top in group order.
donut_marks <- function(mark, at, largest, rules, style) {
  radius <- scaled_radius(mark$value, largest, rules$donut_radius, rules, style$base)
  inner <- radius * rules$donut_hole
  start <- 90
  shapes <- list()
  for (part in mark$parts) {
    end <- if (mark$value > 0) start - 360 * part$value / mark$value else start
    if (start - end > 0) {
      outline <- rbind(donut_arc(at[1], at[2], radius, start, end, rules$arc_step),
                       donut_arc(at[1], at[2], inner, end, start, rules$arc_step))
      segment <- list(kind = "polygon", role = "segment", name = mark$name, fill = part$color, points = outline,
                      edge = style$neutral$surface, edge_width = rules$edge_width * style$base)
      shapes[[length(shapes) + 1]] <- tagged_shape(segment, part$name, part$tip)
    }
    start <- end
  }
  list(shapes = shapes, extent = round_extent(at, radius))
}

map_drawers <- list(dot = dot_mark, circle = circle_mark, bars = bar_marks, donut = donut_marks)

largest_value <- function(spec) {
  values <- if (spec$kind == "bars") {
    unlist(lapply(spec$marks, function(mark) vapply(mark$parts, function(part) part$value, numeric(1))))
  } else {
    vapply(spec$marks, function(mark) mark$value, numeric(1))
  }
  if (length(values)) max(values) else 0
}

# Every location's mark, and per location the label request with its mark's extent.
mark_shapes <- function(spec, places, rules, style) {
  largest <- largest_value(spec)
  shapes <- list()
  requests <- list()
  for (index in seq_along(spec$marks)) {
    drawn <- map_drawers[[spec$kind]](spec$marks[[index]], places[[index]], largest, rules, style)
    shapes <- c(shapes, drawn$shapes)
    requests[[index]] <- c(drawn$extent, list(leader = TRUE, lines = spec$marks[[index]]$lines))
  }
  list(shapes = shapes, requests = requests)
}
