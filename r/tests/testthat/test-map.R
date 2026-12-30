map_fixture <- function() read_fixture("map.json")
map_width <- function(style) function(text, role, weight = NULL) 0.5 * style$sizes[[role]] * nchar(text)
map_flat <- function(items) unlist(lapply(items, function(shape) {
  if (shape$kind == "text") c(shape$x, shape$y) else as.numeric(t(shape_points(shape)))
}))
map_texts <- function(items) vapply(Filter(function(shape) shape$kind == "text", items), `[[`, character(1), "text")
map_frame_of <- function(columns) as.data.frame(lapply(columns, unlist), stringsAsFactors = FALSE)

map_case_spec <- function(fixture, option) {
  frames <- list(points = map_frame_of(fixture$points), grouped = map_frame_of(fixture$grouped),
                 routes = map_frame_of(fixture$routes), roads = fixture$roads,
                 bases = map_frame_of(fixture$bases))
  data <- if (is.null(option$points)) NULL else frames[[option$points]]
  columns <- list(lon = "lon", lat = "lat", name = "name", value = option$value, previous = option$previous,
                  group = option$group)
  map_spec(fixture$regions, points = data, columns = columns, kind = option$kind %||% "circle",
           period = option$period, center = if (is.null(option$center)) NULL else unlist(option$center),
           center_name = option$center_name, rings = unlist(option$rings), speed = option$speed,
           routes = if (is.null(option$routes)) NULL else frames[[option$routes]],
           isochrones = if (isTRUE(option$isochrones)) fixture$isochrones else NULL,
           bases = if (isTRUE(option$bases)) map_frame_of(fixture$bases) else NULL, by = option$by,
           reach = option$reach, region_group = option$region_group,
           cities = if (is.null(option$cities)) NULL else frames[[option$cities]],
           fill_rings = isTRUE(option$fill_rings), show_distances = option$show_distances)
}

test_that("map geometry matches the shared fixture in every case", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  for (case in fixture$cases) {
    spec <- map_case_spec(fixture, case$options)
    expect_equal(nrow(spec$frame_points), case$frame_points, info = case$options$name)
    shapes <- map_drawing(spec, as.numeric(unlist(fixture$box)), map_width(fixture$style), fixture$style)
    expect_equal(map_texts(shapes), map_texts(case$shapes), info = case$options$name)
    expect_equal(map_flat(shapes), map_flat(case$shapes), tolerance = 1e-6, info = case$options$name)
  }
})

test_that("sphere maths match the shared fixture", {
  for (pair in map_fixture()$sphere) {
    start <- unlist(pair$start)
    end <- unlist(pair$end)
    expect_equal(distance_km(start, end), pair$distance, tolerance = 1e-9)
    expect_equal(map_project(start, end), unlist(pair$projected), tolerance = 1e-9)
    expect_equal(map_destination(start, 60, 120), unlist(pair$destination), tolerance = 1e-9)
    expect_equal(as.numeric(t(great_circle(start, end, 8))), unlist(pair$great_circle), tolerance = 1e-9)
  }
})

test_that("changes carry their sign", {
  hl_use(brand = FALSE)
  expect_equal(change_text(112, 100), "+12%")
  expect_equal(change_text(95, 100), "\u22125%")
  expect_null(change_text(5, 0))
})

test_that("map errors name what is missing", {
  fixture <- map_fixture()
  columns <- list(lon = "lon", lat = "lat", name = "name")
  expect_error(map_spec(fixture$regions, columns = columns, rings = 10), "rings are drawn around the base")
  expect_error(map_spec(fixture$regions, columns = columns, routes = data.frame(name = "A", lon = 9, lat = 50)),
               "routes start at the base")
  expect_error(map_spec(fixture$regions, columns = columns, center = c(9, 50), speed = 0), "speed is in km/h")
  expect_error(read_collection("missing.geojson"), "no boundary file")
  expect_error(read_collection(42), "bundled set")
  projected <- list(type = "Polygon", coordinates = list(list(list(5e5, 5.6e6), list(5.1e5, 5.6e6),
                                                              list(5.1e5, 5.61e6))))
  expect_error(map_spec(projected, columns = columns), "EPSG:4326")
})

test_that("hl_map credits the bundled boundaries and keys the groups", {
  hl_use(brand = FALSE)
  data <- map_frame_of(map_fixture()$grouped)
  plot <- hl_map(points = data, value = "n", group = "group", kind = "donut", title = "Admissions",
                 caption = "Synthetic.")
  expect_equal(plot$labels$caption, "Synthetic. Boundaries: Natural Earth.")
  expect_equal(vapply(plot@meta$hairline_legend, `[[`, character(1), "label"), c("Stroke", "Infarction"))
  expect_match(plot@meta$hairline_description, "^Map\\. Largest: Alpha \\(65\\)\\.")
  expect_length(hl_check_layout(plot, size = "onehalf"), 0)
})

test_that("coverage is one colour, catchments one per group, region groups colour their regions", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  fills <- function(option, role) {
    shapes <- map_drawing(map_case_spec(fixture, option), as.numeric(unlist(fixture$box)), map_width(fixture$style),
                          fixture$style)
    vapply(Filter(function(shape) identical(shape$role, role), shapes), `[[`, character(1), "fill")
  }
  expect_length(unique(fills(list(bases = TRUE, reach = 40), "area")), 1)
  expect_length(unique(fills(list(bases = TRUE, by = "operator"), "area")), 2)
  expect_length(unique(fills(list(bases = TRUE), "area")), 3)
  columns <- list(lon = "lon", lat = "lat", name = "name")
  expect_error(map_spec(fixture$regions, columns = columns, region_group = "clinic"),
               "no boundary feature has the property 'clinic'")
  expect_error(map_spec(fixture$regions, columns = columns, bases = map_frame_of(fixture$bases), reach = 0),
               "reach must be above 0 km")
})

test_that("a label no place keeps off the lines takes the fewest crossings, on a halo", {
  style <- map_fixture()$style
  rules <- hl_tokens()$map
  request <- list(center = c(100, 100), half = c(2, 2), round = TRUE, leader = FALSE, halo = FALSE,
                  lines = list(list(text = "Eisenach", color = style$neutral$ink)))
  # Lines every 3 pt across the whole area, plus extra ones over the right of the mark only.
  lines <- c(lapply(seq(0, 200, 3), function(y) rbind(c(0, y), c(200, y))),
             lapply(seq(104, 199, 2), function(x) rbind(c(x, 0), c(x, 200))))
  shapes <- place_labels(list(request), list(), c(0, 0, 200, 200), map_width(style), style, rules, lines)
  polygons <- Filter(function(shape) shape$kind == "polygon", shapes)
  expect_equal(vapply(polygons, `[[`, character(1), "role"), "halo")
  label <- Filter(function(shape) shape$kind == "text", shapes)[[1]]
  expect_lt(label$x, 100)
})

road <- function(name = "North", coordinates = list(list(10, 50), list(10.2, 50.2), list(10.1, 50.6)), ...) {
  list(type = "Feature", properties = list(name = name, ...),
       geometry = list(type = "LineString", coordinates = coordinates))
}
collected <- function(...) list(type = "FeatureCollection", features = list(...))
routed <- function(routes, value = NULL, ...) {
  map_spec(map_fixture()$regions, columns = list(lon = "lon", lat = "lat", name = "name", value = value),
           routes = routes, center = c(10, 50), ...)
}

test_that("supplied lines state their own length and time, whichever way they run", {
  hl_use(brand = FALSE)
  back <- list(list(10.1, 50.6), list(10.2, 50.2), list(10, 50))
  given <- routed(collected(road(km = 82, minutes = 55), road("Back", back)), speed = 220)$routes
  expect_equal(given[[1]]$reach, "82 km \u00b7 55 min")
  expect_equal(given[[1]]$point, given[[2]]$point)
  expect_equal(given[[2]]$distance, distance_km(c(10, 50), c(10.2, 50.2)) + distance_km(c(10.2, 50.2), c(10.1, 50.6)))
  expect_no_match(given[[2]]$reach, "min")
})

test_that("sf lines are routes and sf points stay a table", {
  skip_if_not_installed("sf")
  hl_use(brand = FALSE)
  line <- sf::st_linestring(rbind(c(10, 50), c(10.1, 50.6)))
  lines <- sf::st_sf(name = "North", n = 4L, geometry = sf::st_sfc(line, crs = 4326))
  route <- routed(lines)$routes[[1]]
  expect_length(route$paths, 1)
  places <- sf::st_sf(name = "North", lon = 10.1, lat = 50.6,
                      geometry = sf::st_sfc(sf::st_point(c(10.1, 50.6)), crs = 4326))
  expect_null(routed(places)$routes[[1]]$paths)
})

test_that("faulty lines are named, and numbers belong to points", {
  hl_use(brand = FALSE)
  unnamed <- road()
  unnamed$properties <- list()
  pointed <- road()
  pointed$geometry <- list(type = "Point", coordinates = list(10, 50))
  expect_error(routed(collected(road(coordinates = list(list(11, 50), list(11.5, 50.6))))),
               "neither starts nor ends at the base")
  expect_error(routed(collected(road(), road())), "more than once")
  expect_error(routed(collected(road(km = "far"))), "must be a number")
  expect_error(routed(collected(unnamed)), "route 1 has no property 'name'")
  expect_error(routed(collected(pointed)), "has no line")
  expect_error(routed(collected(road(cases = 4)), "cases"), "give the places as points")
})

map_fills <- function(role, colors = NULL, value = NULL, ...) {
  fixture <- map_fixture()
  spec <- map_spec(fixture$regions, columns = list(lon = "lon", lat = "lat", name = "name", value = value),
                   colors = colors, center = c(10, 50), ...)
  shapes <- map_drawing(spec, as.numeric(unlist(fixture$box)), map_width(fixture$style), fixture$style)
  found <- Filter(function(shape) identical(shape$role, role), shapes)
  vapply(found, function(shape) shape$fill %||% shape$color, character(1))
}

test_that("every layer of a map takes the brand", {
  withr::defer(hl_use(brand = FALSE))
  fixture <- map_fixture()
  hl_use(brand = FALSE)
  expect_equal(unique(map_fills("region")), hl_tokens()$neutral$band)
  hl_use(brand = test_path("fixtures", "example_brand.yml"))
  expect_false(hl_tokens()$neutral$band %in% map_fills("region"))
  expect_equal(map_fills("isochrone", isochrones = fixture$isochrones), distance_shades("brand-sequential", 2))
  expect_equal(map_fills("band", rings = c(10, 25), fill_rings = TRUE)[1], distance_shades("brand-sequential", 2)[1])
  expect_equal(unique(map_fills("route", routes = map_frame_of(fixture$routes))), hl_settings()$palette[1])
})

test_that("one colour is for a map without groups, a ramp for driving times", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  routes <- map_frame_of(fixture$routes)
  expect_equal(unique(map_fills("route", "#7a1f3d", routes = routes)), "#7a1f3d")
  expect_setequal(map_fills("symbol", "#7a1f3d", value = "patients", points = routes),
                  c("#7a1f3d", fixture$style$neutral$faint)) # grey: the place with 0
  expect_equal(map_fills("isochrone", "teals", isochrones = fixture$isochrones), distance_shades("teals", 2))
  expect_error(map_fills("route", "harbour", routes = routes), "not a colour")
})

test_that("a place with 0 is a grey dot", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  fills <- map_fills("symbol", value = "patients", points = map_frame_of(fixture$routes))
  expect_equal(sum(fills == fixture$style$neutral$faint), 1)
  expect_length(unique(fills), 2)
})

test_that("a place with a number and a route has one label, its distance in the tooltip", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  option <- list(points = "points", routes = "points", value = "cases", center = list(10, 50))
  shapes <- map_drawing(map_case_spec(fixture, option), as.numeric(unlist(fixture$box)), map_width(fixture$style),
                        fixture$style)
  expect_false("destination" %in% vapply(shapes, function(shape) shape$role %||% "", character(1)))
  expect_equal(sum(startsWith(map_texts(shapes), "Alpha")), 1)
  symbols <- Filter(function(shape) identical(shape$role, "symbol"), shapes)
  expect_match(symbols[[1]]$tip, "^Alpha: 420 \u00b7 .* km$")
})

test_that("filled rings are keyed and exclude other areas, towns never widen the map", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  plot <- hl_map(rings = c(50, 25), fill_rings = TRUE, center = c(10, 50), speed = 200)
  expect_equal(vapply(plot@meta$hairline_legend, `[[`, character(1), "label"),
               c("25 km \u00b7 8 min", "50 km \u00b7 15 min"))
  expect_error(routed(NULL, fill_rings = TRUE), "fill_rings colours the areas")
  expect_error(routed(NULL, rings = 10, fill_rings = TRUE, isochrones = fixture$isochrones), "choose one")
  far <- data.frame(name = "Far", lon = 30, lat = 60)
  expect_equal(routed(NULL, rings = 10, cities = far)$frame_points, routed(NULL, rings = 10)$frame_points)
  places <- map_frame_of(fixture$routes)
  expect_match(hl_map(points = places, value = "patients")$labels$caption, "^Grey dots: 0\\.")
  expect_no_match(hl_map(points = places, value = "patients", cities = far)$labels$caption, "Grey dots")
})

test_that("sources are credited once and a missing one is named", {
  hl_use(brand = FALSE)
  osm <- "\u00a9 OpenStreetMap contributors (openstreetmap.org/copyright)."
  credited <- function(credit = NULL, caption = NULL, ...) {
    hl_map(routes = c(collected(road(km = 71)), list(...)), center = c(10, 50), credit = credit,
           caption = caption)$labels$caption
  }
  expect_no_warning({
    expect_equal(credited("osm"), paste("Boundaries: Natural Earth.", osm))
    expect_true(endsWith(credited(c("OSRM", "osm")), paste("OSRM.", osm)))
    expect_true(endsWith(credited(metadata = list(attribution = "openrouteservice.org, OpenStreetMap contributors")),
                         "openrouteservice.org, OpenStreetMap contributors (openstreetmap.org/copyright)."))
    expect_equal(credited("osm", caption = osm), paste(osm, "Boundaries: Natural Earth."))
    expect_equal(credited(FALSE), "Boundaries: Natural Earth.")
  })
  expect_warning(credited(), "no source is named for the routes")
  expect_error(credited(TRUE), "credit names the source")
})

test_that("stacked columns are as high as their totals, in one order, inside the map", {
  hl_use(brand = FALSE)
  fixture <- map_fixture()
  yearly <- data.frame(name = c("South", "North", "North", "South", "West", "West"),
                       lon = c(9.7, 9.5, 9.5, 9.7, 8.9, 8.9), lat = c(50.7, 51.6, 51.6, 50.7, 51.2, 51.2),
                       year = factor(c(2024, 2023, 2024, 2023, 2024, 2024), c(2023, 2024)), n = c(5, 9, 34, 0, 1, 2))
  columns <- list(lon = "lon", lat = "lat", name = "name", value = "n", group = "year")
  spec_of <- function(data, kind = "stacked") {
    map_spec(points = data, columns = columns, kind = kind, center = c(9.4, 51.2))
  }
  box <- as.numeric(unlist(fixture$box))
  shapes_of <- function(spec, role) {
    Filter(function(shape) identical(shape$role, role), map_drawing(spec, box, map_width(fixture$style), fixture$style))
  }
  spec <- spec_of(yearly)
  expect_equal(names(spec$groups), c("2023", "2024"))
  expect_equal(vapply(spec$marks, `[[`, numeric(1), "value"), c(43, 5, 3))
  expect_equal(vapply(spec$marks[[1]]$parts, `[[`, character(1), "name"), c("2023", "2024"))
  expect_length(spec$marks[[3]]$parts, 1)
  stacks <- shapes_of(spec, "stack")
  tall <- vapply(stacks, function(shape) diff(range(shape$points[, 2])), numeric(1))
  totals <- tapply(tall, vapply(stacks, `[[`, character(1), "name"), sum)
  expect_equal(totals[["North"]] / totals[["South"]], 43 / 5)
  expect_gt(min(vapply(stacks, function(shape) min(shape$points[, 2]), numeric(1))), box[2])
  bars <- shapes_of(spec_of(yearly, "bars"), "bar")
  expect_gt(min(vapply(bars, function(shape) min(shape$points[, 2]), numeric(1))), box[2])
  none <- spec_of(transform(yearly, n = 0))
  expect_length(shapes_of(none, "stack"), 0)
  expect_length(shapes_of(none, "bar_base"), 3)
  for (kind in c("stacked", "donut")) {
    expect_error(spec_of(transform(yearly, n = c(-5, 9, 34, 0, 1, 2)), kind), "must be 0 or more; 'South' has -5")
  }
})
