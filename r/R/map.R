# Maps for regional medical questions, mirroring the Python map(): boundaries, reach rings and great-circle flight
# routes around a base, driving-time areas the user supplies, and charts on locations labelled without collisions.

# Points of a ring that frame the map: enough that the ring's widest reach lies inside.
map_frame_steps <- 72

# The points the map frames (a matrix): everything drawn on it, or whole regions without a base.
map_frame_points <- function(spec) {
  points <- c(lapply(spec$marks, `[[`, "point"), lapply(spec$routes, `[[`, "point"))
  for (area in spec$isochrones) for (ring in area$rings) points <- c(points, split(ring, row(ring)))
  for (base in spec$bases) {
    reached <- if (is.null(spec$reach)) {
      list(base$point)
    } else {
      split(map_circle(base$point, spec$reach, map_frame_steps), seq_len(map_frame_steps + 1))
    }
    points <- c(points, reached)
  }
  if (!is.null(spec$center)) {
    widest <- max(c(0, vapply(spec$rings, `[[`, numeric(1), "radius")))
    points <- c(points, if (widest > 0) split(map_circle(spec$center, widest, map_frame_steps),
                                              seq_len(map_frame_steps + 1)) else list(spec$center))
  } else {
    holding <- Filter(function(region) {
      any(vapply(region$rings, function(ring) any(vapply(points, map_contains, logical(1), ring = ring)), logical(1)))
    }, spec$regions)
    for (region in if (length(holding)) holding else spec$regions) {
      for (ring in region$rings) points <- c(points, split(ring, row(ring)))
    }
  }
  if (!length(points)) {
    stop("hairline: map: nothing to draw; give boundaries, points, rings, routes or isochrones", call. = FALSE)
  }
  do.call(rbind, lapply(points, unname))
}

# The projection's centre: the base, else the middle of what the map frames.
map_origin <- function(spec) {
  if (!is.null(spec$center)) return(spec$center)
  c((min(spec$frame_points[, 1]) + max(spec$frame_points[, 1])) / 2,
    (min(spec$frame_points[, 2]) + max(spec$frame_points[, 2])) / 2)
}

map_spec <- function(regions = "germany_states", points = NULL, columns, kind = "circle", period = NULL,
                     center = NULL, center_name = NULL, rings = NULL, speed = NULL, routes = NULL, isochrones = NULL,
                     isochrone_minutes = "minutes", region_name = "name", colors = NULL, bases = NULL, by = NULL,
                     reach = NULL, region_group = NULL) {
  read <- if (is.null(regions)) list(collection = list(), attribution = NULL) else read_collection(regions)
  center <- if (is.null(center)) NULL else as.numeric(center)[1:2]
  if (length(rings) && is.null(center)) {
    stop("hairline: map: rings are drawn around the base; give center = c(longitude, latitude)", call. = FALSE)
  }
  if (!is.null(speed) && speed <= 0) {
    stop(sprintf("hairline: map: speed is in km/h and must be above 0; got %s", speed), call. = FALSE)
  }
  marks <- mark_parts(points, columns, kind, period, colors)
  served <- base_parts(bases, columns, by, reach, speed, colors)
  grouped <- region_groups(if (is.null(regions)) list() else regions_from(read$collection, region_name, "region"),
                           region_group, colors)
  spec <- list(regions = grouped$regions, region_colors = grouped$colors,
               attribution = read$attribution, center = center, center_name = center_name, kind = marks$kind,
               marks = marks$marks, missing = places_missing(points, columns), groups = marks$groups,
               rings = ring_parts(rings, speed),
               route_color = lone_colour(), routes = route_parts(routes, columns, center, speed, center_name),
               isochrones = isochrone_parts(isochrones, isochrone_minutes, hl_tokens()$map$isochrone_ramp),
               bases = served$bases, reach = if (!is.null(reach) && length(served$bases)) as.numeric(reach) else NULL,
               areas = served$areas)
  spec$frame_points <- map_frame_points(spec)
  spec$origin <- map_origin(spec)
  spec
}

# "Map. Largest: Kassel (1,234). Rings at 25, 50 and 100 km around the base." As Python's map_description().
map_description <- function(spec) {
  findings <- character()
  if (length(spec$marks) && spec$kind != "dot") {
    values <- vapply(spec$marks, `[[`, numeric(1), "value")
    names <- vapply(spec$marks, `[[`, character(1), "name")
    findings <- c(findings, word("map_largest", items = alt_largest(names, values, spec$marks[[1]]$digits)))
  }
  if (length(spec$rings)) {
    radii <- vapply(spec$rings, `[[`, numeric(1), "radius")
    distances <- alt_named(vapply(radii, function(radius) hl_format_number(radius, given_places(radius)), ""))
    findings <- c(findings, word("map_rings", distances = distances, center = spec$center_name %||% word("map_base")))
  }
  alt_described("kind_map", paste(findings, collapse = " "))
}

# The caption, the places without a value, and the bundled boundaries' source.
map_attributed <- function(caption, spec) {
  with_caption(caption, c(spec$missing,
                          if (!is.null(spec$attribution)) word("map_attribution", source = spec$attribution)))
}

map_legend <- function(spec) {
  keyed <- c(spec$region_colors, spec$areas, spec$groups)
  groups <- lapply(names(keyed), function(name) list(kind = "square", colour = keyed[[name]], label = name))
  c(groups, lapply(rev(spec$isochrones), function(area) list(kind = "square", colour = area$color, label = area$name)))
}

#' Map
#'
#' Boundaries (the bundled Natural Earth German states, or your own GeoJSON or
#' sf object), reach rings and great-circle flight routes around a base at
#' `center`, driving-time areas you supply, and circles, bars or donuts on
#' `points` with their counts and changes, labelled without collisions. Drawing
#' never needs the network. The projection is azimuthal equidistant around the
#' base (or the middle of the map), so distances from the base are true.
#'
#' @param regions `"germany_states"` (bundled), a GeoJSON path, a parsed GeoJSON list, an sf object or `NULL`.
#' @param points A data frame of locations: one row each, or one per location and group for bars and donuts.
#' @param lon,lat,name Columns of `points` and `routes` with longitude, latitude and the location's name.
#' @param value,previous Columns with this period's and the previous period's amount (circle area, change).
#' @param group Column naming the group of each row, for `kind = "bars"` or `"donut"`.
#' @param kind `"circle"`, `"bars"` or `"donut"`.
#' @param period Name of the previous period in tooltips ("2024").
#' @param center,center_name The base as `c(longitude, latitude)` and its label.
#' @param rings Ring radii in km around the base, drawn geodesically.
#' @param speed Cruising speed in km/h: rings and routes add straight-line times.
#' @param routes A data frame of destinations; each gets a great-circle line from the base.
#' @param isochrones Driving-time areas (GeoJSON path, list or sf object), one feature per time.
#' @param isochrone_minutes Property of each isochrone feature with its minutes.
#' @param region_name Property naming each boundary feature.
#' @param colors Named colours for the groups.
#' @param bases A data frame of several bases (columns `lon`, `lat`, `name`): the areas they serve.
#' @param by Column of `bases` naming each base's group (an operator), for a colour per group; without it and with
#'   a `reach`, one colour shows where any base reaches; without both, each base gets its own colour.
#' @param region_group Property of each boundary feature naming its group (a district's hospital from a routing
#'   analysis): the regions take that group's colour.
#' @param reach Distance in km a base serves; without it each place goes to its nearest base (catchment areas).
#' @param title,subtitle,caption Frame texts; the bundled data's source is added to the caption.
#' @return A ggplot with the hairline frame.
#' @examples
#' hospitals <- data.frame(name = c("Göttingen", "Fulda"), lon = c(9.92, 9.68), lat = c(51.54, 50.56))
#' hl_map(routes = hospitals, center = c(9.48, 51.31), center_name = "Base", rings = c(25, 50, 100),
#'        speed = 220, title = "Reach of an air rescue base")
#' @export
hl_map <- function(regions = "germany_states", points = NULL, lon = "lon", lat = "lat", name = "name", value = NULL,
                   previous = NULL, group = NULL, kind = "circle", period = NULL, center = NULL, center_name = NULL,
                   rings = NULL, speed = NULL, routes = NULL, isochrones = NULL, isochrone_minutes = "minutes",
                   region_name = "name", colors = NULL, bases = NULL, by = NULL, reach = NULL,
                   region_group = NULL, title = NULL, subtitle = NULL, caption = NULL) {
  hairline_state$crowded_labels <- NULL
  columns <- list(lon = lon, lat = lat, name = name, value = value, previous = previous, group = group)
  spec <- map_spec(regions, points, columns, kind, period, center, center_name, rings, speed, routes, isochrones,
                   isochrone_minutes, region_name, colors, bases, by, reach, region_group)
  plot <- ggplot2::ggplot() + ggplot2::geom_blank() +
    ggplot2::labs(title = title %||% word("kind_map"), subtitle = subtitle,
                  caption = map_attributed(caption, spec), x = NULL, y = NULL) +
    theme_hairline(axes = FALSE)
  items <- map_legend(spec)
  if (length(items)) plot <- plot + hl_legend(items)
  plot@meta$hairline_drawing <- function(box, measure, style) map_drawing(spec, box, measure, style)
  plot@meta$hairline_fit_height <- TRUE
  # Its labels are placed for its own size: the HTML export carries no phone layout (see phone.R).
  plot@meta$hairline_keeps_layout <- TRUE
  plot@meta$hairline_description <- map_description(spec)
  plot
}
