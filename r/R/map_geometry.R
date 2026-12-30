# Map geometry in pt, as the Python package's map_geometry.py: the spec projected (azimuthal equidistant around its
# origin) and fitted to the panel's width, north up. Bottom to top: boundaries clipped to the map, driving-time
# areas, reach rings with their labels on a halo, routes, the charts on locations, the base, a
# scale bar when no ring gives the distances, and labels placed clear of each other (map_labels.R).

map_page_points <- function(points, page) t(apply(points, 1, page))

region_shapes <- function(spec, page, rect, rules, style) {
  shapes <- list()
  for (region in spec$regions) {
    for (ring in region$rings) {
      points <- map_clipped(map_page_points(ring, page), rect)
      if (!is.null(points)) {
        shape <- list(kind = "polygon", role = "region", name = region$name, points = points,
                      fill = region$fill %||% spec$land, edge = style$neutral$surface,
                      edge_width = rules$region_edge * style$base)
        if (!is.null(region$group)) {
          shape <- tagged_shape(shape, region$group, paste0(region$name, ": ", region$group))
        }
        shapes[[length(shapes) + 1]] <- shape
      }
    }
  }
  shapes
}

isochrone_shapes <- function(spec, page, rect, rules) {
  shapes <- list()
  for (area in spec$isochrones) {
    for (ring in area$rings) {
      points <- map_clipped(map_page_points(ring, page), rect)
      if (!is.null(points)) {
        shape <- list(kind = "polygon", role = "isochrone", points = points, fill = area$color,
                      alpha = rules$isochrone_opacity)
        shapes[[length(shapes) + 1]] <- tagged_shape(shape, area$name, area$tip)
      }
    }
  }
  shapes
}

ring_shapes <- function(spec, page, rules, style) {
  lapply(spec$rings, function(ring) {
    line <- list(kind = "line", role = "ring",
                 points = map_page_points(map_circle(spec$center, ring$radius, rules$circle_steps), page),
                 color = style$neutral$muted, width = rules$ring_width * style$base,
                 dash = as.list(unlist(rules$ring_dash) * style$base))
    tagged_shape(line, ring$text, ring$tip)
  })
}

# The colour drawn last at a point: what a halo there must match.
ground_colour <- function(point, shapes, surface) {
  for (shape in rev(shapes)) {
    if (shape$kind == "polygon" && map_contains(shape$points, point)) return(shape$fill)
  }
  surface
}

# c(left, top, right, bottom) around a label centred at x on baseline y.
halo_box <- function(x, y, width, style, pad) {
  size <- style$sizes$label
  c(x - width / 2 - pad, y - style$cap_height * size - pad, x + width / 2 + pad, y + style$descender * size + pad)
}

# Each ring's distance on a halo where the ring meets the first free bearing; the halos are obstacles.
map_ring_labels <- function(spec, page, measure, rules, style, ground) {
  shapes <- list()
  halos <- list()
  pad <- rules$halo_pad * style$base
  for (ring in spec$rings) {
    width <- measure(ring$text, "label")
    options <- lapply(unlist(rules$ring_label_bearings), function(bearing) {
      at <- page(map_destination(spec$center, bearing, ring$radius))
      y <- baseline_for(at[2], style, "label")
      list(x = at[1], y = y, halo = halo_box(at[1], y, width, style, pad))
    })
    free <- Filter(function(option) !any(vapply(halos, map_overlaps, logical(1), first = option$halo)), options)
    chosen <- if (length(free)) free[[1]] else options[[1]]
    halos[[length(halos) + 1]] <- chosen$halo
    box <- chosen$halo
    shapes <- c(shapes, list(list(kind = "polygon", role = "halo", fill = ground(c(chosen$x, (box[2] + box[4]) / 2)),
                                  points = rbind(box[c(1, 2)], box[c(3, 2)], box[c(3, 4)], box[c(1, 4)])),
                             shape_text(chosen$x, chosen$y, ring$text, "label", spec$quiet, "center")))
  }
  list(shapes = shapes, halos = halos)
}

# The line at equal steps, each point the mean of `window` neighbours on both sides (fewer towards the ends, which
# stay): a routed road has more bends than a map can show.
smoothed <- function(points, step, window) {
  along <- c(0, cumsum(sqrt(rowSums(diff(points)^2))))
  length <- along[length(along)]
  marks <- seq_len(max(0, ceiling(length / step) - 1)) * step
  index <- findInterval(marks, along)
  share <- (marks - along[index]) / (along[index + 1] - along[index])
  even <- rbind(points[1, ], points[index, , drop = FALSE] +
                  (points[index + 1, , drop = FALSE] - points[index, , drop = FALSE]) * share, points[nrow(points), ])
  count <- nrow(even)
  t(vapply(seq_len(count), function(row) {
    half <- min(window, row - 1, count - row)
    colMeans(even[(row - half):(row + half), , drop = FALSE])
  }, numeric(2)))
}

# The line between the base and each place (a great circle, or the line supplied, smoothed), above all lines a dot at
# each place, and the places' label requests. A place with its own chart has no dot.
route_shapes <- function(spec, page, rules, style) {
  lines <- list()
  places <- list()
  requests <- list()
  radius <- rules$dot_radius * style$base
  for (route in spec$routes) {
    end <- page(route$point)
    for (path in route$paths %||% list(great_circle(spec$center, route$point, rules$route_steps))) {
      line <- map_page_points(path, page)
      if (!is.null(route$paths)) line <- smoothed(line, rules$path_step * style$base, rules$path_window)
      lines[[length(lines) + 1]] <- tagged_shape(list(kind = "line", role = "route", points = line,
                                                      color = spec$route_color, width = rules$route_width * style$base),
                                                 route$name, route$tip)
    }
    if (length(route$lines)) {
      places[[length(places) + 1]] <- tagged_shape(list(kind = "polygon", role = "destination",
                                                        points = map_disc(end[1], end[2], radius),
                                                        fill = spec$place_color), route$name, route$tip)
      requests[[length(requests) + 1]] <- list(center = end, half = c(radius, radius), round = TRUE, leader = TRUE,
                                               lines = route$lines)
    }
  }
  list(shapes = c(lines, places), requests = requests)
}

# The towns for orientation that lie on the map: small grey dots with their names, drawn where there is room.
city_requests <- function(spec, page, rect, rules, style) {
  radius <- rules$quiet_radius * style$base
  requests <- list()
  for (city in spec$cities) {
    at <- page(city$point)
    if (rect[1] > at[1] || at[1] > rect[3] || rect[2] > at[2] || at[2] > rect[4]) next
    mark <- list(kind = "polygon", role = "city", name = city$name, points = map_disc(at[1], at[2], radius),
                 fill = spec$quiet)
    requests[[length(requests) + 1]] <- list(center = at, half = c(radius, radius), round = TRUE, leader = FALSE,
                                             optional = TRUE, mark = mark,
                                             lines = list(list(text = city$name, color = spec$quiet)))
  }
  requests
}

base_shapes <- function(spec, page, rules, style) {
  if (is.null(spec$center)) return(list(shapes = list(), requests = list()))
  at <- page(spec$center)
  radius <- rules$base_radius * style$base
  shape <- list(kind = "polygon", role = "base", points = map_disc(at[1], at[2], radius), fill = style$neutral$ink,
                edge = style$neutral$surface, edge_width = rules$edge_width * style$base)
  lines <- if (is.null(spec$center_name)) list() else list(list(text = spec$center_name, color = style$neutral$ink))
  list(shapes = list(shape), requests = list(list(center = at, half = c(radius, radius), round = TRUE,
                                                  leader = FALSE, lines = lines)))
}

# A dot for each of several bases, and its name to place.
served_shapes <- function(spec, page, rules, style) {
  radius <- rules$dot_radius * style$base
  shapes <- list()
  requests <- list()
  for (base in spec$bases) {
    at <- page(base$point)
    shapes[[length(shapes) + 1]] <- list(kind = "polygon", role = "served_base",
                                         points = map_disc(at[1], at[2], radius), fill = style$neutral$ink)
    requests[[length(requests) + 1]] <- list(center = at, half = c(radius, radius), round = TRUE, leader = TRUE,
                                             lines = list(list(text = base$name, color = style$neutral$ink)))
  }
  list(shapes = shapes, requests = requests)
}

# The longest 1, 2 or 5 times a power of ten that is at most `most`.
nice_length <- function(most) {
  power <- 10^floor(log10(most))
  steps <- c(1, 2, 5) * power
  max(steps[steps <= most])
}

# A bar of a round number of km at the map's lower left, its length written after it.
scale_bar <- function(frame, rules, style) {
  base <- style$base
  rect <- frame$rect
  length <- nice_length(rules$scale_share * (rect[3] - rect[1]) / frame$scale)
  left <- rect[1] + rules$scale_inset * base
  y <- rect[4] - rules$scale_inset * base
  right <- left + length * frame$scale
  tick <- rules$scale_tick * base
  label <- word("distance_km", distance = hl_format_number(length, 0))
  shapes <- list(list(kind = "line", role = "scale", points = rbind(c(left, y - tick), c(left, y), c(right, y),
                                                                    c(right, y - tick)),
                      color = style$neutral$ink, width = style$axis_width),
                 shape_text(right + rules$label_gap * base, baseline_for(y - tick / 2, style, "label"), label, "label",
                            style$neutral$muted))
  list(shapes = shapes, rect = c(left, y - tick, right + rules$label_gap * base, y))
}

frame_passes <- 3 # the scale shrinks a little as the frame grows, so its height is settled in steps

# The frame around all places, reaching further north where a column would stand out of it.
map_frame <- function(spec, box, rules, style) {
  km <- t(apply(spec$frame_points, 1, function(point) map_project(spec$origin, point)))
  extent <- map_padded(map_bounds(km), rules$pad, rules$least_km)
  frame <- map_frame_for(extent, box, rules$most_tall)
  heights <- mark_heights(spec, rules, style)
  feet <- vapply(spec$marks, function(mark) map_project(spec$origin, mark$point)[2], numeric(1))[heights > 0]
  heights <- heights[heights > 0] + rules$label_gap * style$base
  for (pass in seq_len(frame_passes)) {
    extent[4] <- max(extent[4], feet + heights / frame$scale)
    frame <- map_frame_for(extent, box, rules$most_tall)
  }
  frame
}

# All shapes and texts of one map inside `box` (pt from the figure's top-left corner).
map_drawing <- function(spec, box, measure, style) {
  rules <- hl_tokens()$map
  frame <- map_frame(spec, box, rules, style)
  page <- function(point) map_to_page(frame, map_project(spec$origin, point))
  rect <- frame$rect
  shapes <- c(region_shapes(spec, page, rect, rules, style), area_shapes(spec, page, rect, rules),
              band_shapes(spec, page, rect, rules), isochrone_shapes(spec, page, rect, rules))
  grounds <- shapes
  ground <- function(point) ground_colour(point, grounds, style$neutral$surface)
  shapes <- c(shapes, border_lines(spec, page, rect, rules, style))
  if (!is.null(spec$center)) shapes <- c(shapes, ring_shapes(spec, page, rules, style))
  routes <- route_shapes(spec, page, rules, style)
  marks <- mark_shapes(spec, lapply(spec$marks, function(mark) page(mark$point)), rules, style)
  base <- base_shapes(spec, page, rules, style)
  served <- served_shapes(spec, page, rules, style)
  rings <- map_ring_labels(spec, page, measure, rules, style, ground)
  labels <- rings$shapes
  obstacles <- rings$halos
  if (!length(spec$rings)) {
    bar <- scale_bar(frame, rules, style)
    labels <- c(labels, bar$shapes)
    obstacles <- c(obstacles, list(bar$rect))
  }
  everything <- c(base$requests, served$requests, marks$requests, routes$requests)
  obstacles <- c(obstacles, lapply(everything, own_rect))
  area <- c(box[1], rect[2], box[1] + box[3], rect[4])
  drawn <- lapply(Filter(function(shape) shape$kind == "line" && shape$role != "border",
                         c(shapes, routes$shapes)), shape_points)
  labelled <- c(Filter(function(request) length(request$lines) > 0, everything),
                city_requests(spec, page, rect, rules, style))
  placed <- place_labels(labelled, obstacles, area, measure, style, rules, drawn, ground)
  c(shapes, routes$shapes, marks$shapes, base$shapes, served$shapes, labels, placed)
}
