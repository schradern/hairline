# Maps for regional medical questions, mirroring the Python map(): numbers per place (circles, small bars,
# stacked columns or donuts), distances from a base (straight lines or supplied roads, reach rings, distances or driving
# times as coloured areas), and the areas several bases serve, with labels clear of each other and the sources' credits
# in the caption.

# Points of a ring that frame the map: enough that the ring's widest reach lies inside.
map_frame_steps <- 72

# The points the map frames (a matrix): everything drawn on it, or whole regions without a base.
map_frame_points <- function(spec) {
  points <- c(lapply(spec$marks, `[[`, "point"), lapply(spec$routes, `[[`, "point"))
  for (route in spec$routes) for (path in route$paths) points <- c(points, split(path, row(path)))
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
    widest <- max(c(0, vapply(c(spec$rings, spec$bands), `[[`, numeric(1), "radius")))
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

check_layers <- function(center, rings, speed, fill_rings, has_times, has_bases) {
  if (length(rings) && is.null(center)) {
    stop("hairline: map: rings are drawn around the base; give center = c(longitude, latitude)", call. = FALSE)
  }
  if (!is.null(speed) && speed <= 0) {
    stop(sprintf("hairline: map: speed is in km/h and must be above 0; got %s", speed), call. = FALSE)
  }
  if (fill_rings && !length(rings)) {
    stop("hairline: map: fill_rings colours the areas of rings; give their distances in km", call. = FALSE)
  }
  if (fill_rings && (has_times || has_bases)) {
    stop(paste("hairline: map: fill_rings, isochrones and bases each colour the land; choose one (rings without",
               "fill_rings draws outlines over the others)"), call. = FALSE)
  }
}

map_spec <- function(regions = "germany_states", points = NULL, columns, kind = "circle", period = NULL,
                     center = NULL, center_name = NULL, rings = NULL, speed = NULL, routes = NULL, isochrones = NULL,
                     isochrone_minutes = "minutes", region_name = "name", colors = NULL, bases = NULL, by = NULL,
                     reach = NULL, region_group = NULL, cities = NULL, fill_rings = FALSE, show_distances = NULL,
                     credit = NULL) {
  check_layers(center, rings, speed, fill_rings, !is.null(isochrones), !is.null(bases))
  read <- if (is.null(regions)) list() else read_collection(regions)
  center <- if (is.null(center)) NULL else as.numeric(center)[1:2]
  has_groups <- (!is.null(points) && !is.null(columns$group)) || !is.null(bases) || !is.null(region_group)
  chosen <- map_colours(colors, has_groups, !is.null(isochrones) || fill_rings)
  quiet <- quiet_colour(fill_rings || !(is.null(isochrones) && is.null(bases) && is.null(region_group)))
  look <- list(lone = chosen$lone, quiet = quiet, period = period,
               shows_zero = !is.null(cities))
  marks <- mark_parts(points, columns, kind, chosen$groups, look)
  paths <- route_parts(routes, columns, center, speed, center_name, quiet)
  has_numbers <- length(marks$marks) > 0 && marks$kind != "dot"
  shared <- share_labels(marks$marks, paths$routes, show_distances %||% !has_numbers)
  served <- base_parts(bases, columns, by, reach, speed, chosen$groups, chosen$lone)
  grouped <- region_groups(if (is.null(regions)) list() else regions_from(read$collection, region_name, "region"),
                           region_group, chosen$groups)
  times <- isochrone_parts(isochrones, isochrone_minutes, chosen$ramp)
  circles <- ring_parts(rings, speed)
  land <- land_colour()
  sources <- credit_parts(list(boundaries = if (is.null(read$attribution)) read$collection,
                               routes = paths$collection, isochrones = times$collection), credit)
  named <- c(vapply(c(shared$marks, shared$routes, served$bases), `[[`, character(1), "name"), center_name)
  spec <- list(regions = grouped$regions, region_colors = grouped$colors, land = land,
               attribution = read$attribution, credits = sources$credits, uncredited = sources$uncredited,
               center = center, center_name = center_name, kind = marks$kind, marks = shared$marks,
               groups = marks$groups, quiet = quiet,
               notes = c(places_missing(points, columns), zero_note(marks$marks, look)),
               rings = if (fill_rings) list() else circles,
               bands = if (fill_rings) band_parts(circles, chosen$ramp) else list(),
               # Beside numbers the lines step back.
               route_color = if (has_numbers) stepped_back(chosen$lone, land) else chosen$lone,
               place_color = chosen$lone, routes = shared$routes, isochrones = times$areas,
               cities = city_parts(cities, columns, named), bases = served$bases,
               reach = if (!is.null(reach) && length(served$bases)) as.numeric(reach) else NULL,
               areas = served$areas)
  spec$frame_points <- map_frame_points(spec)
  spec$origin <- map_origin(spec)
  spec
}

# "Map. Largest: Kassel (1,234). Rings at 25, 50 and 100 km around the base." As Python's map_description().
map_description <- function(spec) {
  findings <- character()
  valued <- if (spec$kind != "dot") spec$marks else list()
  if (length(valued)) {
    values <- vapply(valued, `[[`, numeric(1), "value")
    names <- vapply(valued, `[[`, character(1), "name")
    findings <- c(findings, word("map_largest", items = alt_largest(names, values, valued[[1]]$digits)))
  }
  radii <- sort(vapply(c(spec$rings, spec$bands), `[[`, numeric(1), "radius"))
  if (length(radii)) {
    distances <- alt_named(vapply(radii, function(radius) hl_format_number(radius, given_places(radius)), ""))
    findings <- c(findings, word("map_rings", distances = distances, center = spec$center_name %||% word("map_base")))
  }
  alt_described("kind_map", paste(findings, collapse = " "))
}

map_legend <- function(spec) {
  keyed <- c(spec$region_colors, spec$areas, spec$groups)
  groups <- lapply(names(keyed), function(name) list(kind = "square", colour = keyed[[name]], label = name))
  bands <- lapply(rev(spec$bands), function(band) list(kind = "square", colour = band$color, label = band$text))
  times <- lapply(rev(spec$isochrones), function(area) list(kind = "square", colour = area$color, label = area$name))
  c(groups, bands, times)
}

#' Map
#'
#' A map of numbers per place, of distances, or both; layers combine freely.
#' `points` with `value` draws circles (`kind` and `group`: small bars,
#' stacked columns or donuts). Distances from `center` come as `routes` (straight lines, or roads
#' you supply), as `rings` in km (outlines, or coloured areas with
#' `fill_rings`) or as `isochrones`, driving-time areas you supply. With
#' numbers on the map distances move to the tooltips, unless `show_distances`.
#' Labels keep clear of each other. Drawing never needs the network. The
#' projection is azimuthal equidistant around the base (or the middle of the
#' map), so distances from the base are true.
#'
#' @param regions `"germany_states"` (bundled), a GeoJSON path, a parsed GeoJSON list, an sf object or `NULL`.
#' @param points A data frame of locations: one row each, or one per location and group for the other kinds.
#' @param lon,lat,name Columns of `points` and `routes` with longitude, latitude and the location's name.
#' @param value,previous Columns of `points` with this period's and the previous period's amount (circle area, change).
#' @param group Column naming the group of each row, for `kind = "bars"`, `"stacked"` or `"donut"`.
#' @param kind `"circle"`, or for values split by `group` `"bars"` (side by side), `"stacked"` (one column, its height
#'   the total) or `"donut"`.
#' @param period Name of the previous period in tooltips ("2024").
#' @param center,center_name The base as `c(longitude, latitude)` and its label.
#' @param rings Ring radii in km around the base, drawn geodesically.
#' @param speed Cruising speed in km/h: rings and routes add straight-line times.
#' @param routes A data frame of places, each joined to the base by a great circle; or lines you supply, such as
#'   roads (GeoJSON path, list or sf object), one feature per place, with its length in the property `km` and its
#'   travel time in `minutes` where known.
#' @param isochrones Driving-time areas (GeoJSON path, list or sf object), one feature per time.
#' @param isochrone_minutes Property of each isochrone feature with its minutes.
#' @param region_name Property naming each boundary feature.
#' @param colors One colour, named colours for the groups, or a ramp's name for groups, distances or driving times.
#'   Without it the map takes the active brand's colours.
#' @param bases A data frame of several bases (columns `lon`, `lat`, `name`): the areas they serve.
#' @param by Column of `bases` naming each base's group (an operator), for a colour per group; without it and with
#'   a `reach`, one colour shows where any base reaches; without both, each base gets its own colour.
#' @param region_group Property of each boundary feature naming its group (a district's hospital from a routing
#'   analysis): the regions take that group's colour.
#' @param reach Distance in km a base serves; without it each place goes to its nearest base (catchment areas).
#' @param cities A data frame of towns for orientation (columns `lon`, `lat`, `name`): small, in grey, where there is
#'   room. They do not widen the map.
#' @param fill_rings Whether `rings` are coloured areas, darker the nearer, instead of outlines.
#' @param show_distances Whether labels state the distances of `routes`; by default only without numbers on the map.
#' @param credit Source of the boundaries, lines and areas you supply: `"osm"` for OpenStreetMap, any text, or several;
#'   `FALSE` when none is due. An attribution stated in the GeoJSON is credited by itself.
#' @param title,subtitle,caption Frame texts; the sources are added to the caption.
#' @return A ggplot with the hairline frame.
#' @examples
#' places <- data.frame(name = c("Göttingen", "Fulda"), lon = c(9.92, 9.68), lat = c(51.54, 50.56),
#'                      patients = c(46, 61))
#' hl_map(points = places, value = "patients", routes = places, center = c(9.48, 51.31), center_name = "Hospital")
#' @export
hl_map <- function(regions = "germany_states", points = NULL, lon = "lon", lat = "lat", name = "name", value = NULL,
                   previous = NULL, group = NULL, kind = "circle", period = NULL, center = NULL, center_name = NULL,
                   rings = NULL, speed = NULL, routes = NULL, isochrones = NULL, isochrone_minutes = "minutes",
                   region_name = "name", colors = NULL, bases = NULL, by = NULL, reach = NULL,
                   region_group = NULL, title = NULL, subtitle = NULL, caption = NULL, cities = NULL,
                   fill_rings = FALSE, show_distances = NULL, credit = NULL) {
  hairline_state$crowded_labels <- NULL
  columns <- list(lon = lon, lat = lat, name = name, value = value, previous = previous, group = group)
  spec <- map_spec(regions, points, columns, kind, period, center, center_name, rings, speed, routes, isochrones,
                   isochrone_minutes, region_name, colors, bases, by, reach, region_group, cities, fill_rings,
                   show_distances, credit)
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
