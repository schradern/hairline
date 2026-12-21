# Map geometry in pt, as the Python package's map_geometry.py: the spec projected (azimuthal equidistant around its
# origin) and fitted to the panel's width, north up. Bottom to top: boundaries clipped to the map, driving-time
# areas, reach rings with their labels on a surface halo, great-circle routes, the charts on locations, the base, a
# scale bar when no ring gives the distances, and labels placed clear of each other (map_labels.R).

map_page_points <- function(points, page) t(apply(points, 1, page))

region_shapes <- function(spec, page, rect, rules, style) {
  shapes <- list()
  for (region in spec$regions) {
    for (ring in region$rings) {
      points <- map_clipped(map_page_points(ring, page), rect)
      if (!is.null(points)) {
        shape <- list(kind = "polygon", role = "region", name = region$name, points = points,
                      fill = region$fill %||% style$neutral$band, edge = style$neutral$surface,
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

# c(left, top, right, bottom) around a label centred at x on baseline y.
halo_box <- function(x, y, width, style, pad) {
  size <- style$sizes$label
  c(x - width / 2 - pad, y - style$cap_height * size - pad, x + width / 2 + pad, y + style$descender * size + pad)
}

# Each ring's distance on a surface halo where the ring meets the first free bearing; the halos are obstacles.
map_ring_labels <- function(spec, page, measure, rules, style) {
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
    shapes <- c(shapes, list(list(kind = "polygon", role = "halo", fill = style$neutral$surface,
                                  points = rbind(box[c(1, 2)], box[c(3, 2)], box[c(3, 4)], box[c(1, 4)])),
                             shape_text(chosen$x, chosen$y, ring$text, "label", style$neutral$muted, "center")))
  }
  list(shapes = shapes, halos = halos)
}

# Great-circle lines from the base to each destination, a dot at the end, and the destinations' label requests.
route_shapes <- function(spec, page, rules, style) {
  shapes <- list()
  requests <- list()
  radius <- rules$dot_radius * style$base
  for (route in spec$routes) {
    line <- map_page_points(great_circle(spec$center, route$point, rules$route_steps), page)
    end <- line[nrow(line), ]
    shapes <- c(shapes, list(tagged_shape(list(kind = "line", role = "route", points = line, color = spec$route_color,
                                               width = rules$route_width * style$base), route$name, route$tip),
                             list(kind = "polygon", role = "destination", points = map_disc(end[1], end[2], radius),
                                  fill = spec$route_color)))
    requests[[length(requests) + 1]] <- list(center = end, half = c(radius, radius), round = TRUE, leader = TRUE,
                                             lines = route$lines)
  }
  list(shapes = shapes, requests = requests)
}

base_shapes <- function(spec, page, rules, style) {
  if (is.null(spec$center)) return(list(shapes = list(), requests = list()))
  at <- page(spec$center)
  radius <- rules$base_radius * style$base
  shape <- list(kind = "polygon", role = "base", points = map_disc(at[1], at[2], radius), fill = style$neutral$ink,
                edge = style$neutral$surface, edge_width = rules$edge_width * style$base)
  lines <- if (is.null(spec$center_name)) list() else list(list(text = spec$center_name, color = style$neutral$ink))
  list(shapes = list(shape), requests = list(list(center = at, half = c(radius, radius), round = TRUE,
                                                  leader = FALSE, lines = lines, halo = TRUE)))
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

map_frame <- function(spec, box, rules) {
  km <- t(apply(spec$frame_points, 1, function(point) map_project(spec$origin, point)))
  map_frame_for(map_padded(map_bounds(km), rules$pad, rules$least_km), box, rules$most_tall)
}

# All shapes and texts of one map inside `box` (pt from the figure's top-left corner).
map_drawing <- function(spec, box, measure, style) {
  rules <- hl_tokens()$map
  frame <- map_frame(spec, box, rules)
  page <- function(point) map_to_page(frame, map_project(spec$origin, point))
  rect <- frame$rect
  shapes <- c(region_shapes(spec, page, rect, rules, style), area_shapes(spec, page, rect, rules),
              border_lines(spec, page, rect, rules, style), isochrone_shapes(spec, page, rect, rules))
  if (!is.null(spec$center)) shapes <- c(shapes, ring_shapes(spec, page, rules, style))
  routes <- route_shapes(spec, page, rules, style)
  marks <- mark_shapes(spec, lapply(spec$marks, function(mark) page(mark$point)), rules, style)
  base <- base_shapes(spec, page, rules, style)
  served <- served_shapes(spec, page, rules, style)
  rings <- if (is.null(spec$center)) list(shapes = list(), halos = list()) else
    map_ring_labels(spec, page, measure, rules, style)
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
  drawn <- lapply(Filter(function(shape) shape$kind == "line", c(shapes, routes$shapes)), shape_points)
  placed <- place_labels(Filter(function(request) length(request$lines) > 0, everything), obstacles, area, measure,
                         style, rules, drawn)
  c(shapes, routes$shapes, marks$shapes, base$shapes, served$shapes, labels, placed)
}
