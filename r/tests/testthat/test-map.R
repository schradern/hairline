map_fixture <- function() read_fixture("map.json")
map_width <- function(style) function(text, role, weight = NULL) 0.5 * style$sizes[[role]] * nchar(text)
map_flat <- function(items) unlist(lapply(items, function(shape) {
  if (shape$kind == "text") c(shape$x, shape$y) else as.numeric(t(shape_points(shape)))
}))
map_texts <- function(items) vapply(Filter(function(shape) shape$kind == "text", items), `[[`, character(1), "text")
map_frame_of <- function(columns) as.data.frame(lapply(columns, unlist), stringsAsFactors = FALSE)

map_case_spec <- function(fixture, option) {
  frames <- list(points = map_frame_of(fixture$points), grouped = map_frame_of(fixture$grouped))
  data <- if (is.null(option$points)) NULL else frames[[option$points]]
  columns <- list(lon = "lon", lat = "lat", name = "name", value = option$value, previous = option$previous,
                  group = option$group)
  map_spec(fixture$regions, points = data, columns = columns, kind = option$kind %||% "circle",
           period = option$period, center = if (is.null(option$center)) NULL else unlist(option$center),
           center_name = option$center_name, rings = unlist(option$rings), speed = option$speed,
           routes = if (isTRUE(option$routes)) map_frame_of(fixture$routes) else NULL,
           isochrones = if (isTRUE(option$isochrones)) fixture$isochrones else NULL,
           bases = if (isTRUE(option$bases)) map_frame_of(fixture$bases) else NULL, by = option$by,
           reach = option$reach, region_group = option$region_group)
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
