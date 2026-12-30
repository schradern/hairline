# Routes between a map's base and its places, in longitude and latitude: a table of places, each on a great circle,
# or lines the user supplies (roads from a routing engine). They show distances; numbers belong to `points`. Texts are
# settled here, so the geometry only places them. As the Python package's map_routes.py.

# The GeoJSON of `routes` when it holds lines; NULL for a table of places (also one with point geometries).
supplied_lines <- function(routes) {
  if (is.data.frame(routes) && !inherits(routes, "sf")) return(NULL)
  collection <- read_collection(routes)$collection
  has_lines <- any(vapply(features_of(collection), function(feature) length(lines_of(feature$geometry)) > 0,
                          logical(1)))
  if (is.data.frame(routes) && !has_lines) NULL else collection
}

# One route per row, along the great circle.
table_routes <- function(routes, columns, center) {
  check_columns(routes, c(columns$lon, columns$lat, columns$name))
  lapply(seq_len(nrow(routes)), function(row) {
    name <- as.character(routes[[columns$name]][row])
    point <- place_point(routes, row, columns, name)
    list(name = name, point = point, distance = distance_km(center, point))
  })
}

# A line's number under `key`; NULL where it has none.
property_number <- function(properties, key, name) {
  given <- properties[[key]]
  if (is.null(given) || is.na(given)) return(NULL)
  if (!is.numeric(given)) {
    stop(sprintf("hairline: map: '%s' of the route '%s' must be a number; got '%s'", key, name, given), call. = FALSE)
  }
  as.numeric(given)
}

line_length <- function(paths) {
  sum(vapply(paths, function(path) {
    sum(vapply(seq_len(nrow(path) - 1), function(row) distance_km(path[row, ], path[row + 1, ]), numeric(1)))
  }, numeric(1)))
}

# The place a line leads to: its end away from the base, whichever way it was drawn.
far_end <- function(paths, center, name) {
  last <- paths[[length(paths)]]
  ends <- list(paths[[1]][1, ], last[nrow(last), ])
  distances <- vapply(ends, distance_km, numeric(1), start = center)
  allowed <- hl_tokens()$map$route_base_km
  if (min(distances) > allowed) {
    stop(sprintf(paste("hairline: map: the route '%s' neither starts nor ends at the base; its nearest end is %s km",
                       "away (at most %s)"), name, hl_format_number(min(distances), 0), allowed), call. = FALSE)
  }
  ends[[order(distances)[2]]]
}

line_route <- function(feature, index, columns, center) {
  properties <- feature$properties %||% list()
  found <- paste(sort(names(properties)), collapse = ", ")
  given <- properties[[columns$name]]
  if (is.null(given) || is.na(given)) {
    stop(sprintf("hairline: map: route %d has no property '%s'; found %s", index, columns$name,
                 if (nzchar(found)) found else "none"), call. = FALSE)
  }
  name <- as.character(given)
  paths <- line_parts(feature$geometry, sprintf("route '%s'", name))
  if (!length(paths)) {
    stop(sprintf("hairline: map: the route '%s' has no line; give a LineString or MultiLineString", name),
         call. = FALSE)
  }
  list(name = name, point = far_end(paths, center, name), paths = paths,
       minutes = property_number(properties, "minutes", name),
       distance = property_number(properties, "km", name) %||% line_length(paths))
}

line_routes <- function(collection, columns, center) {
  features <- features_of(collection)
  found <- lapply(seq_along(features), function(index) line_route(features[[index]], index, columns, center))
  names <- vapply(found, `[[`, character(1), "name")
  if (anyDuplicated(names)) {
    stop(sprintf("hairline: map: the route '%s' is given more than once; give one line per place",
                 names[anyDuplicated(names)]), call. = FALSE)
  }
  found
}

# "82 km", with the line's own travel time "82 km · 55 min"; a great circle takes its time from the speed.
reach_text <- function(route, speed, digits) {
  if (is.null(route$paths)) return(distance_text(route$distance, speed, digits))
  if (is.null(route$minutes)) return(distance_text(route$distance, NULL, digits))
  word("distance_time", distance = hl_format_number(route$distance, digits),
       minutes = hl_format_number(route$minutes, 0))
}

# The routes with their labels ("Fulda" over "82 km", in the colour `quiet`), and the GeoJSON of supplied lines.
route_parts <- function(routes, columns, center, speed, center_name, quiet) {
  if (is.null(routes)) return(list(routes = list(), collection = NULL))
  if (is.null(center)) {
    stop("hairline: map: routes start at the base; give center = c(longitude, latitude)", call. = FALSE)
  }
  collection <- supplied_lines(routes)
  found <- if (is.null(collection)) table_routes(routes, columns, center) else line_routes(collection, columns, center)
  digits <- auto_digits(vapply(found, `[[`, numeric(1), "distance"), coarse = TRUE)
  ink <- hl_settings()$neutral$ink
  labelled <- lapply(found, function(route) {
    reach <- reach_text(route, speed, digits)
    full <- if (is.null(center_name)) route$name else paste(center_name, "\u2013", route$name)
    c(route, list(reach = reach, tip = paste0(full, ": ", reach),
                  lines = list(list(text = route$name, color = ink), list(text = reach, color = quiet))))
  })
  list(routes = labelled, collection = collection)
}

# One label for a place that has both a chart and a route: the chart's, the distance in its tooltip and, when
# `shows_distances`, below its name.
share_labels <- function(marks, routes, shows_distances) {
  charted <- vapply(marks, `[[`, character(1), "name")
  for (index in seq_along(routes)) {
    route <- routes[[index]]
    distance <- if (shows_distances) route$lines[2] else list()
    mark <- match(route$name, charted)
    if (is.na(mark)) {
      routes[[index]]$lines <- c(route$lines[1], distance)
      next
    }
    marks[[mark]]$lines <- c(marks[[mark]]$lines, distance)
    tip <- marks[[mark]]$tip
    marks[[mark]]$tip <- paste0(tip, if (tip == route$name) ": " else " \u00b7 ", route$reach)
    routes[[index]]$lines <- list()
  }
  list(marks = marks, routes = routes)
}
