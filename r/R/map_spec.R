# The parts of a map's spec, in longitude and latitude: charts on locations, reach rings around a base with
# their distances and times, and driving-time areas (routes: map_routes.R). Texts and colours are settled here, so
# the geometry only places them. As the Python package's map_spec.py.

map_kinds <- c("circle", "bars", "stacked", "donut")
map_wholes <- c("stacked", "donut") # parts of a total

# "50 km", or with a speed in km/h "50 km · 17 min" (straight-line flight time, whole minutes).
distance_text <- function(distance, speed, digits) {
  shown <- hl_format_number(distance, digits)
  if (is.null(speed)) return(word("distance_km", distance = shown))
  word("distance_time", distance = shown, minutes = hl_format_number(distance / speed * 60, 0))
}

# "+12 %" (whole percent, a true minus when lower); NULL without a previous value or from zero.
change_text <- function(value, previous) {
  if (is.null(previous) || is.na(previous) || previous == 0) return(NULL)
  change <- value / previous - 1
  paste0(if (round(change * 100) > 0) "+" else "", hl_format_percent(change, 0))
}

# Reach rings, the nearest first, with their distance (and flight time).
ring_parts <- function(rings, speed) {
  radii <- sort(as.numeric(rings))
  if (any(radii <= 0)) {
    stop(sprintf("hairline: map: ring radii must be above 0 km; got %s", paste(radii, collapse = ", ")), call. = FALSE)
  }
  lapply(radii, function(radius) {
    text <- distance_text(radius, speed, given_places(radius))
    list(radius = radius, text = text, tip = text)
  })
}

# The rings as coloured areas, the farthest first (drawn below), shorter distances darker.
band_parts <- function(rings, ramp_name) {
  Map(function(ring, color) c(ring, list(color = color)), rev(rings), distance_shades(ramp_name, length(rings)))
}

# Towns for orientation, without those the map already names.
city_parts <- function(cities, columns, shown) {
  if (is.null(cities)) return(list())
  check_columns(cities, c(columns$lon, columns$lat, columns$name))
  check_labels(cities, columns$name, "map")
  names <- as.character(cities[[columns$name]])
  lapply(which(!names %in% shown), function(row) {
    list(name = names[row], point = place_point(cities, row, columns, names[row]))
  })
}

# The row's c(longitude, latitude); a place without them, or beyond the globe, cannot be drawn.
place_point <- function(rows, row, columns, name) {
  for (column in c(columns$lon, columns$lat)) {
    if (is.na(rows[[column]][row])) {
      stop(sprintf("hairline: map: '%s' has no '%s'; give its coordinates or leave the row out", name, column),
           call. = FALSE)
    }
  }
  point <- c(as.numeric(rows[[columns$lon]][row]), as.numeric(rows[[columns$lat]][row]))
  if (!all(abs(point) <= c(180, 90))) {
    stop(sprintf(paste("hairline: map: '%s' lies at longitude %g, latitude %g, which is not on the globe; '%s' runs",
                       "from -180 to 180 and '%s' from -90 to 90"), name, point[1], point[2], columns$lon,
                 columns$lat), call. = FALSE)
  }
  point
}

# One entry per location (by name, in order of first appearance) with its row numbers. Rows of one name at two places
# are refused: their values would be added up and drawn at the first.
located_rows <- function(points, columns) {
  check_columns(points, unlist(columns))
  check_labels(points, c(columns$name, columns$group), "map")
  nearby <- hl_tokens()$map$same_place_degrees
  names <- as.character(points[[columns$name]])
  lapply(unique(names), function(name) {
    rows <- which(names == name)
    places <- lapply(rows, function(row) place_point(points, row, columns, name))
    apart <- Filter(function(place) any(abs(place - places[[1]]) > nearby), places)
    if (length(apart)) {
      stop(sprintf("hairline: map: '%s' has two places (%g, %g and %g, %g); give each place its own name", name,
                   places[[1]][1], places[[1]][2], apart[[1]][1], apart[[1]][2]), call. = FALSE)
    }
    list(name = name, point = places[[1]], rows = rows)
  })
}

# The sum of the values there are; NULL without any, which is not zero.
map_summed <- function(points, rows, column) {
  values <- if (is.null(column)) numeric() else as.numeric(stats::na.omit(points[[column]][rows]))
  if (length(values)) sum(values)
}

# The change on the period before, unless a value of either is missing: the sums would not compare.
map_change_there <- function(points, entry, columns) {
  if (is.null(columns$previous)) return(NULL)
  if (anyNA(points[[columns$value]][entry$rows]) || anyNA(points[[columns$previous]][entry$rows])) return(NULL)
  change_text(map_summed(points, entry$rows, columns$value), map_summed(points, entry$rows, columns$previous))
}

# The caption note naming places without a value, and those that add up only some of their rows.
places_missing <- function(points, columns) {
  if (is.null(points) || is.null(columns$value)) return(NULL)
  missing_notes(missing_cells(points[[columns$value]], list(points[[columns$name]])))
}

check_kind <- function(columns, kind) {
  if (!kind %in% map_kinds) {
    stop(sprintf("hairline: map: kind must be one of %s; got '%s'", paste(map_kinds, collapse = ", "), kind),
         call. = FALSE)
  }
  if (kind != "circle" && (is.null(columns$group) || is.null(columns$value))) {
    stop(sprintf("hairline: map: kind = '%s' needs value and group (one row per location and group)", kind),
         call. = FALSE)
  }
  if (!is.null(columns$group) && is.null(columns$value)) {
    stop("hairline: map: group = splits a value into parts; give value = too", call. = FALSE)
  }
}

# Parts of a total are 0 or more; a negative one has no height in a column and no angle in a donut.
check_map_parts <- function(points, columns, kind) {
  below <- which(points[[columns$value]] < 0)
  if (kind %in% map_wholes && length(below)) {
    stop(sprintf("hairline: map: kind = '%s' shows parts of a total, so '%s' must be 0 or more; '%s' has %g", kind,
                 columns$value, points[[columns$name]][below[1]], points[[columns$value]][below[1]]), call. = FALSE)
  }
}

# The groups of the places drawn: a factor's order, otherwise that of first appearance.
shown_groups <- function(points, columns, located) {
  if (is.null(columns$group)) return(character())
  values <- points[[columns$group]]
  intersect(group_names(values), as.character(values[unlist(lapply(located, `[[`, "rows"))]))
}

# The marks' kind ("dot" without values), the marks largest first, and the group colours. `look` holds what all marks
# share: lone (colour), quiet (text colour), period, shows_zero.
mark_parts <- function(points, columns, kind, colors, look) {
  if (is.null(points)) {
    if (!is.null(columns$value)) {
      stop(paste("hairline: map: value sizes the circles of points; give the places as points (routes draws lines and",
                 "distances only)"), call. = FALSE)
    }
    return(list(kind = kind, marks = list(), groups = list()))
  }
  check_kind(columns, kind)
  located <- located_rows(points, columns)
  if (!is.null(columns$value)) {
    check_present(points, columns$value, "map")
    check_numeric(points, c(columns$value, columns$previous), "map")
    check_map_parts(points, columns, kind)
    located <- Filter(function(entry) !is.null(map_summed(points, entry$rows, columns$value)), located)
  }
  groups <- shown_groups(points, columns, located)
  look$palette <- if (length(groups)) colours_for(groups, colors) else list()
  rows <- unlist(lapply(located, `[[`, "rows"))
  look$digits <- if (is.null(columns$value)) 0 else auto_digits(as.numeric(points[[columns$value]][rows]))
  look$kind <- if (is.null(columns$value)) "dot" else kind
  marks <- lapply(located, location_mark, points = points, columns = columns, look = look)
  largest_first <- order(-vapply(marks, `[[`, numeric(1), "value"))
  list(kind = look$kind, marks = marks[largest_first], groups = look$palette)
}

# "Fulda  61" on one line, a change below it; a place with 0 has its name in grey, like its dot.
mark_lines <- function(name, shown, change, is_none, look) {
  ink <- hl_settings()$neutral$ink
  if (is.null(shown)) return(list(list(text = name, color = ink)))
  if (is_none && !look$shows_zero) return(list(list(text = name, color = look$quiet)))
  # No-break spaces, which SVG keeps apart.
  lines <- list(list(text = paste0(name, "\u00a0\u00a0", shown), color = if (is_none) look$quiet else ink))
  c(lines, if (!is.null(change)) list(list(text = change, color = look$quiet)))
}

# The place's value per group, in the order of the legend at every place; rows of one group add up.
group_parts <- function(entry, points, columns, look) {
  if (is.null(columns$group)) return(list())
  parts <- lapply(names(look$palette), function(group) {
    rows <- entry$rows[as.character(points[[columns$group]][entry$rows]) == group]
    value <- map_summed(points, rows, columns$value)
    if (is.null(value)) return(NULL)
    list(name = group, value = value, color = look$palette[[group]],
         tip = paste0(entry$name, ", ", group, ": ", hl_format_number(value, look$digits)))
  })
  Filter(Negate(is.null), parts)
}

location_mark <- function(entry, points, columns, look) {
  name <- entry$name
  value <- map_summed(points, entry$rows, columns$value) %||% 0
  shown <- NULL
  change <- NULL
  tip <- name
  if (!is.null(columns$value)) {
    change <- map_change_there(points, entry, columns)
    shown <- hl_format_number(value, look$digits)
    since <- if (!is.null(change) && !is.null(look$period)) {
      word("map_change", change = change, period = look$period)
    } else {
      change
    }
    tip <- paste0(name, ": ", shown, if (is.null(since)) "" else paste0(" (", since, ")"))
  }
  is_none <- look$kind == "circle" && value == 0
  list(name = name, point = entry$point, value = value, color = look$lone, tip = tip,
       lines = mark_lines(name, shown, change, is_none, look),
       parts = group_parts(entry, points, columns, look), digits = look$digits,
       is_none = is_none)
}

# What the caption says about grey dots without a number.
zero_note <- function(marks, look) {
  has_none <- any(vapply(marks, `[[`, logical(1), "is_none"))
  if (has_none && !look$shows_zero) word("map_zero")
}

# Driving-time areas, the longest first (drawn below), shorter times darker, and their GeoJSON.
isochrone_parts <- function(isochrones, minutes_property, ramp_name) {
  if (is.null(isochrones)) return(list(areas = list(), collection = NULL))
  collection <- read_collection(isochrones)$collection
  areas <- regions_from(collection, minutes_property, "isochrone")
  minutes <- vapply(areas, function(area) {
    value <- area$properties[[minutes_property]]
    if (is.null(value) || is.na(value)) {
      stop(sprintf("hairline: map: every isochrone needs the property '%s' (minutes); found properties %s",
                   minutes_property, paste(sort(names(area$properties)), collapse = ", ")), call. = FALSE)
    }
    as.numeric(value)
  }, numeric(1))
  areas <- areas[order(-minutes)]
  minutes <- minutes[order(-minutes)]
  colors <- distance_shades(ramp_name, length(areas))
  found <- lapply(seq_along(areas), function(index) {
    name <- word("drive_time", minutes = hl_format_number(minutes[index], 0))
    list(name = name, minutes = minutes[index], rings = areas[[index]]$rings, color = colors[index], tip = name)
  })
  list(areas = found, collection = collection)
}

# Several bases with the colour of their area and the legend: without `by` and with a reach, one colour for where
# any base reaches (coverage); otherwise a colour per `by` group, or per base (catchment areas).
base_parts <- function(bases, columns, by, reach, speed, colors, lone) {
  if (is.null(bases)) return(list(bases = list(), areas = list()))
  if (!is.null(reach) && reach <= 0) {
    stop(sprintf("hairline: map: reach must be above 0 km; got %s", reach), call. = FALSE)
  }
  check_columns(bases, c(columns$lon, columns$lat, columns$name, by))
  check_labels(bases, c(columns$name, by), "map")
  names <- as.character(bases[[columns$name]])
  covering <- is.null(by) && !is.null(reach)
  groups <- if (is.null(by)) names else as.character(bases[[by]])
  reach_text <- if (is.null(reach)) NULL else distance_text(reach, speed, given_places(reach))
  label <- if (covering) word("map_within", reach = reach_text) else NULL
  chosen <- if (covering) stats::setNames(list(lone), label) else colours_for(unique(groups), colors)
  palette <- lapply(chosen, area_tint)
  found <- lapply(seq_along(names), function(index) {
    series <- if (covering) label else groups[index]
    tip <- if (groups[index] == names[index]) names[index] else paste0(names[index], " (", groups[index], ")")
    list(name = names[index], point = place_point(bases, index, columns, names[index]), series = series,
         color = palette[[series]],
         tip = if (is.null(reach_text)) tip else paste0(tip, ": ", reach_text))
  })
  list(bases = found, areas = palette)
}

# Regions coloured by the group a property names (each district's hospital from a routing analysis), as opaque
# tints: the regions with their group and fill, and the legend's colours. Regions without the property stay land.
region_groups <- function(regions, group_property, colors) {
  if (is.null(group_property)) return(list(regions = regions, colors = list()))
  groups <- lapply(regions, function(region) region$properties[[group_property]])
  present <- vapply(groups, function(group) !is.null(group) && !is.na(group), logical(1))
  if (!any(present)) {
    found <- sort(unique(unlist(lapply(regions, function(region) names(region$properties)))))
    stop(sprintf("hairline: map: no boundary feature has the property '%s'; found %s", group_property,
                 paste(found, collapse = ", ")), call. = FALSE)
  }
  named <- vapply(groups[present], as.character, character(1))
  palette <- lapply(colours_for(unique(named), colors), area_tint)
  for (index in which(present)) {
    regions[[index]]$group <- as.character(groups[[index]])
    regions[[index]]$fill <- palette[[regions[[index]]$group]]
  }
  list(regions = regions, colors = palette)
}
