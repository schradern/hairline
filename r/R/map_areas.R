# Areas served by several bases, in pt, as the Python package's map_areas.py: each base's cell (the part of the
# map nearer to it than to any other base, measured on the page), cut to its reach and to the land. In one colour
# the cells show where any base reaches (coverage); in a colour per base or group, who serves where (catchments).

# The part of a convex polygon nearer to `own` than to `other` (one half-plane).
nearer_half <- function(polygon, own, other) {
  if (is.null(polygon)) return(NULL)
  middle <- (own + other) / 2
  normal <- other - own
  side <- function(point) sum((point - middle) * normal)
  crossing <- function(start, end) start + (end - start) * side(start) / (side(start) - side(end))
  clip_edge(polygon, function(point) side(point) <= 0, crossing)
}

# The part of the map rectangle nearer to base `index` than to any other.
map_cell <- function(places, index, rect) {
  polygon <- rbind(rect[c(1, 2)], rect[c(3, 2)], rect[c(3, 4)], rect[c(1, 4)])
  for (other in seq_along(places)) {
    if (other != index && !identical(places[[other]], places[[index]])) {
      polygon <- nearer_half(polygon, places[[index]], places[[other]])
    }
  }
  polygon
}

# Twice the signed area: its sign tells which side of each edge is inside.
map_orientation <- function(polygon) {
  previous <- c(nrow(polygon), seq_len(nrow(polygon) - 1))
  sum(polygon[previous, 1] * polygon[, 2] - polygon[, 1] * polygon[previous, 2])
}

# The subject polygon (any shape) cut to a convex window (Sutherland-Hodgman); NULL when nothing is left.
convex_clipped <- function(subject, window) {
  turn <- if (map_orientation(window) >= 0) 1 else -1
  count <- nrow(window)
  for (index in seq_len(count)) {
    start <- window[if (index == 1) count else index - 1, ]
    edge <- window[index, ] - start
    side <- function(point) turn * (edge[1] * (point[2] - start[2]) - edge[2] * (point[1] - start[1]))
    crossing <- function(first, second) first + (second - first) * side(first) / (side(first) - side(second))
    if (is.null(subject)) return(NULL)
    subject <- clip_edge(subject, function(point) side(point) >= 0, crossing)
  }
  if (!is.null(subject) && nrow(subject) >= 3) subject else NULL
}

map_zone <- function(spec, page, places, index, rect, steps) {
  found <- map_cell(places, index, rect)
  if (is.null(spec$reach) || is.null(found)) return(found)
  reach <- map_page_points(map_circle(spec$bases[[index]]$point, spec$reach, steps), page)
  convex_clipped(found, reach[-nrow(reach), , drop = FALSE])
}

# The land areas may cover: every region within a reach; without one, only the regions that hold a base.
served_regions <- function(spec) {
  if (!is.null(spec$reach)) return(spec$regions)
  holding <- Filter(function(region) {
    any(vapply(region$rings, function(ring) {
      any(vapply(spec$bases, function(base) map_contains(ring, base$point), logical(1)))
    }, logical(1)))
  }, spec$regions)
  if (length(holding)) holding else spec$regions
}

# The boundaries again over coloured areas, as the white hairlines they are on the bare land.
border_lines <- function(spec, page, rect, rules, style) {
  if (!length(spec$bases) && !length(spec$isochrones) && !length(spec$bands)) return(list())
  lines <- list()
  for (region in spec$regions) {
    for (ring in region$rings) {
      points <- map_clipped(map_page_points(ring, page), rect)
      if (!is.null(points)) {
        lines[[length(lines) + 1]] <- list(kind = "line", role = "border", points = rbind(points, points[1, ]),
                                           color = style$neutral$surface, width = rules$region_edge * style$base)
      }
    }
  }
  lines
}

# Each base's zone, on the land where there are boundaries, in its colour, tagged with its series.
area_shapes <- function(spec, page, rect, rules) {
  places <- lapply(spec$bases, function(base) page(base$point))
  land <- list()
  for (region in served_regions(spec)) {
    for (ring in region$rings) land[[length(land) + 1]] <- map_clipped(map_page_points(ring, page), rect)
  }
  shapes <- list()
  for (index in seq_along(spec$bases)) {
    base <- spec$bases[[index]]
    window <- map_zone(spec, page, places, index, rect, rules$circle_steps)
    pieces <- if (!length(spec$regions)) list(window) else if (is.null(window)) list() else
      lapply(Filter(Negate(is.null), land), convex_clipped, window = window)
    for (piece in Filter(function(piece) !is.null(piece) && nrow(piece) >= 3, pieces)) {
      shape <- list(kind = "polygon", role = "area", name = base$name, points = piece, fill = base$color)
      shapes[[length(shapes) + 1]] <- tagged_shape(shape, base$series, base$tip)
    }
  }
  shapes
}

# The rings as filled discs on the land, the widest below, each step nearer the base darker.
band_shapes <- function(spec, page, rect, rules) {
  shapes <- list()
  if (!length(spec$bands)) return(shapes)
  subjects <- list()
  for (region in spec$regions) {
    for (ring in region$rings) subjects[[length(subjects) + 1]] <- map_clipped(map_page_points(ring, page), rect)
  }
  if (!length(spec$regions)) {
    subjects <- list(rbind(rect[c(1, 2)], rect[c(3, 2)], rect[c(3, 4)], rect[c(1, 4)]))
  }
  for (band in spec$bands) {
    window <- map_page_points(map_circle(spec$center, band$radius, rules$circle_steps), page)
    window <- window[-nrow(window), , drop = FALSE]
    pieces <- lapply(Filter(Negate(is.null), subjects), convex_clipped, window = window)
    for (piece in Filter(Negate(is.null), pieces)) {
      shape <- list(kind = "polygon", role = "band", points = piece, fill = band$color)
      shapes[[length(shapes) + 1]] <- tagged_shape(shape, band$text, band$tip)
    }
  }
  shapes
}
