# The parts of a map's spec, in longitude and latitude: charts on locations, reach rings and flight routes from a
# base with their distances and times, and driving-time areas. Texts and colours are settled here, so the geometry
# only places them. As the Python package's map_spec.py.

map_kinds <- c("circle", "bars", "donut")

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

ring_parts <- function(rings, speed) {
  radii <- sort(as.numeric(rings))
  if (any(radii <= 0)) {
    stop(sprintf("hairline: map: ring radii must be above 0 km; got %s", paste(radii, collapse = ", ")), call. = FALSE)
  }
  digits <- if (length(radii)) auto_digits(radii) else 0
  lapply(radii, function(radius) {
    list(radius = radius, text = distance_text(radius, speed, digits), tip = distance_text(radius, speed, digits))
  })
}

# A great-circle route from the base to each row's location, labelled with its distance (and time).
route_parts <- function(routes, columns, center, speed, center_name) {
  if (is.null(routes)) return(list())
  if (is.null(center)) {
    stop("hairline: map: routes start at the base; give center = c(longitude, latitude)", call. = FALSE)
  }
  check_columns(routes, c(columns$lon, columns$lat, columns$name))
  points <- lapply(seq_len(nrow(routes)), function(row) {
    c(as.numeric(routes[[columns$lon]][row]), as.numeric(routes[[columns$lat]][row]))
  })
  distances <- vapply(points, distance_km, numeric(1), start = center)
  digits <- auto_digits(distances)
  neutral <- hl_settings()$neutral
  lapply(seq_along(points), function(index) {
    name <- as.character(routes[[columns$name]][index])
    reach <- distance_text(distances[index], speed, digits)
    route <- if (is.null(center_name)) name else paste(center_name, "\u2013", name)
    list(name = name, point = points[[index]], distance = distances[index], tip = paste0(route, ": ", reach),
         lines = list(list(text = name, color = neutral$ink), list(text = reach, color = neutral$muted)))
  })
}

# One entry per location (by name, in order of first appearance) with its row numbers.
located_rows <- function(points, columns) {
  check_columns(points, unlist(columns))
  names <- as.character(points[[columns$name]])
  lapply(unique(names), function(name) {
    rows <- which(names == name)
    list(name = name, point = c(as.numeric(points[[columns$lon]][rows[1]]), as.numeric(points[[columns$lat]][rows[1]])),
         rows = rows)
  })
}

map_summed <- function(points, rows, column) {
  if (is.null(column)) return(NULL)
  values <- points[[column]][rows]
  if (any(is.na(values))) NULL else sum(as.numeric(values))
}

# The marks' kind ("dot" without values), the marks largest first, and the group colours.
mark_parts <- function(points, columns, kind, period, colors) {
  if (is.null(points)) return(list(kind = kind, marks = list(), groups = list()))
  if (!kind %in% map_kinds) {
    stop(sprintf("hairline: map: kind must be one of %s; got '%s'", paste(map_kinds, collapse = ", "), kind),
         call. = FALSE)
  }
  if (kind != "circle" && (is.null(columns$group) || is.null(columns$value))) {
    stop(sprintf("hairline: map: kind = '%s' needs value and group (one row per location and group)", kind),
         call. = FALSE)
  }
  located <- located_rows(points, columns)
  groups <- character()
  if (!is.null(columns$group)) {
    groups <- unique(unlist(lapply(located, function(entry) as.character(points[[columns$group]][entry$rows]))))
  }
  palette <- if (length(groups)) colours_for(groups, colors) else list()
  values <- vapply(located, function(entry) map_summed(points, entry$rows, columns$value) %||% 0, numeric(1))
  rows <- unlist(lapply(located, `[[`, "rows"))
  digits <- if (is.null(columns$value)) 0 else auto_digits(as.numeric(points[[columns$value]][rows]))
  marks <- lapply(seq_along(located), function(index) {
    location_mark(points, located[[index]], values[index], columns, digits, period, palette)
  })
  list(kind = if (is.null(columns$value)) "dot" else kind, marks = marks[order(-values)], groups = palette)
}

location_mark <- function(points, entry, value, columns, digits, period, palette) {
  neutral <- hl_settings()$neutral
  name <- entry$name
  lines <- list(list(text = name, color = neutral$ink))
  tip <- name
  if (!is.null(columns$value)) {
    change <- change_text(value, map_summed(points, entry$rows, columns$previous))
    value_text <- hl_format_number(value, digits)
    lines[[2]] <- list(text = paste(c(value_text, change), collapse = " \u00b7 "), color = neutral$muted)
    since <- if (!is.null(change) && !is.null(period)) word("map_change", change = change, period = period) else change
    tip <- paste0(name, ": ", value_text, if (is.null(since)) "" else paste0(" (", since, ")"))
  }
  parts <- if (is.null(columns$group)) list() else lapply(entry$rows, function(row) {
    group <- as.character(points[[columns$group]][row])
    amount <- as.numeric(points[[columns$value]][row])
    list(name = group, value = amount, color = palette[[group]],
         tip = paste0(name, ", ", group, ": ", hl_format_number(amount, digits)))
  })
  list(name = name, point = entry$point, value = value, color = lone_colour(), tip = tip, lines = lines,
       parts = parts)
}

# Driving-time areas, the longest first (drawn below), shorter times darker.
isochrone_parts <- function(isochrones, minutes_property, ramp_name) {
  if (is.null(isochrones)) return(list())
  areas <- regions_from(read_collection(isochrones)$collection, minutes_property, "isochrone")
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
  colors <- hl_ramp(ramp_name, length(areas) + 1)[-1]
  lapply(seq_along(areas), function(index) {
    name <- word("drive_time", minutes = hl_format_number(minutes[index], 0))
    list(name = name, minutes = minutes[index], rings = areas[[index]]$rings, color = colors[index], tip = name)
  })
}

# The colour laid over the land at map$area_share, as one opaque colour: the area and its legend square match, and
# neighbouring areas never mix.
area_tint <- function(colour) {
  share <- hl_tokens()$map$area_share
  land <- hl_settings()$neutral$band
  channels <- vapply(c(2, 4, 6), function(start) {
    round(strtoi(substr(colour, start, start + 1), 16L) * share + strtoi(substr(land, start, start + 1), 16L) *
            (1 - share))
  }, numeric(1))
  sprintf("#%02x%02x%02x", channels[1], channels[2], channels[3])
}

# Several bases with the colour of their area and the legend: without `by` and with a reach, one colour for where
# any base reaches (coverage); otherwise a colour per `by` group, or per base (catchment areas).
base_parts <- function(bases, columns, by, reach, speed, colors) {
  if (is.null(bases)) return(list(bases = list(), areas = list()))
  if (!is.null(reach) && reach <= 0) {
    stop(sprintf("hairline: map: reach must be above 0 km; got %s", reach), call. = FALSE)
  }
  check_columns(bases, c(columns$lon, columns$lat, columns$name, by))
  names <- as.character(bases[[columns$name]])
  covering <- is.null(by) && !is.null(reach)
  groups <- if (is.null(by)) names else as.character(bases[[by]])
  reach_text <- if (is.null(reach)) NULL else distance_text(reach, speed, auto_digits(reach))
  label <- if (covering) word("map_within", reach = reach_text) else NULL
  chosen <- if (covering) stats::setNames(list(lone_colour()), label) else colours_for(unique(groups), colors)
  palette <- lapply(chosen, area_tint)
  found <- lapply(seq_along(names), function(index) {
    series <- if (covering) label else groups[index]
    tip <- if (groups[index] == names[index]) names[index] else paste0(names[index], " (", groups[index], ")")
    point <- c(as.numeric(bases[[columns$lon]][index]), as.numeric(bases[[columns$lat]][index]))
    list(name = names[index], point = point, series = series, color = palette[[series]],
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
