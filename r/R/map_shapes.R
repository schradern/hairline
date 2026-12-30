# Boundaries for maps: GeoJSON read from a bundled set, a file, a parsed list or an sf object, each feature reduced
# to its name and outer rings (matrices of longitude and latitude); polygons clipped to the map's rectangle in pt.
# As the Python package's map_shapes.py.

geojson_suffixes <- c("geojson", "json")

bundled_regions <- function() hl_tokens()$map$bundled

# The GeoJSON of `source` (a list as jsonlite reads it) and the attribution of a bundled set (NULL otherwise).
read_collection <- function(source) {
  if (is.character(source) && length(source) == 1 && source %in% names(bundled_regions())) {
    path <- system.file("geodata", paste0(source, ".geojson"), package = "hairline")
    return(list(collection = jsonlite::read_json(path, simplifyVector = FALSE),
                attribution = bundled_regions()[[source]]))
  }
  if (inherits(source, "sf") || inherits(source, "sfc")) {
    return(list(collection = sf_collection(source), attribution = NULL))
  }
  if (is.character(source) && length(source) == 1) {
    return(list(collection = read_map_file(source), attribution = NULL))
  }
  if (is.list(source) && !is.null(source$type)) return(list(collection = source, attribution = NULL))
  stop(sprintf(paste0("hairline: map: boundaries must be a bundled set (%s), a GeoJSON file, a parsed GeoJSON list ",
                      "or an sf object; got %s"), paste(names(bundled_regions()), collapse = ", "),
               class(source)[1]), call. = FALSE)
}

read_map_file <- function(path) {
  if (!file.exists(path)) stop(sprintf("hairline: map: no boundary file at %s", path), call. = FALSE)
  if (tolower(tools::file_ext(path)) %in% geojson_suffixes) {
    return(tryCatch(jsonlite::read_json(path, simplifyVector = FALSE), error = function(error) {
      stop(sprintf("hairline: map: %s is not valid GeoJSON (%s)", path, conditionMessage(error)), call. = FALSE)
    }))
  }
  if (!requireNamespace("sf", quietly = TRUE)) {
    stop(sprintf(paste0("hairline: map: reading .%s files (%s) needs the sf package; install it or convert the ",
                        "file to GeoJSON"),
                 tools::file_ext(path), basename(path)), call. = FALSE)
  }
  sf_collection(sf::st_read(path, quiet = TRUE))
}

# An sf object as GeoJSON in longitude and latitude (EPSG:4326), through a temporary file.
sf_collection <- function(frame) {
  if (!requireNamespace("sf", quietly = TRUE)) {
    stop("hairline: map: sf boundaries need the sf package installed", call. = FALSE)
  }
  crs <- sf::st_crs(frame)
  if (!is.na(crs) && !identical(crs$epsg, 4326L)) frame <- sf::st_transform(frame, 4326)
  path <- tempfile(fileext = ".geojson")
  on.exit(unlink(path))
  sf::st_write(frame, path, driver = "GeoJSON", quiet = TRUE)
  jsonlite::read_json(path, simplifyVector = FALSE)
}

features_of <- function(collection) {
  if (identical(collection$type, "FeatureCollection")) return(collection$features %||% list())
  if (identical(collection$type, "Feature")) return(list(collection))
  list(list(type = "Feature", properties = list(), geometry = collection))
}

# Each polygon's outer ring; holes are left out (a region inside another is drawn over it).
outer_rings <- function(geometry) {
  if (is.null(geometry)) return(list())
  if (identical(geometry$type, "Polygon")) {
    return(if (length(geometry$coordinates)) list(geometry$coordinates[[1]]) else list())
  }
  if (identical(geometry$type, "MultiPolygon")) {
    return(lapply(Filter(length, geometry$coordinates), function(polygon) polygon[[1]]))
  }
  if (identical(geometry$type, "GeometryCollection")) return(do.call(c, lapply(geometry$geometries, outer_rings)))
  list()
}

# The lines of a LineString or MultiLineString, also inside a collection; none for other geometries.
lines_of <- function(geometry) {
  if (identical(geometry$type, "LineString")) return(list(geometry$coordinates))
  if (identical(geometry$type, "MultiLineString")) return(geometry$coordinates)
  if (identical(geometry$type, "GeometryCollection")) return(do.call(c, lapply(geometry$geometries, lines_of)))
  list()
}

# A route's lines as checked points; a line needs two.
line_parts <- function(geometry, where) {
  lapply(Filter(function(line) length(line) > 1, lines_of(geometry)), checked_ring, where = where)
}

checked_ring <- function(ring, where) {
  points <- do.call(rbind, lapply(ring, function(point) as.numeric(unlist(point))[1:2]))
  outside <- which(abs(points[, 1]) > 180 | abs(points[, 2]) > 90)
  if (length(outside)) {
    stop(sprintf(paste0("hairline: map: %s has the coordinate (%g, %g), outside longitude and latitude; give ",
                        "coordinates in EPSG:4326"), where, points[outside[1], 1], points[outside[1], 2]),
         call. = FALSE)
  }
  points
}

# list(name, properties, rings) per feature with polygons, in input order.
regions_from <- function(collection, name_property, what) {
  regions <- list()
  features <- features_of(collection)
  for (index in seq_along(features)) {
    properties <- features[[index]]$properties %||% list()
    name <- as.character(properties[[name_property]] %||% paste(what, index))
    rings <- lapply(outer_rings(features[[index]]$geometry), checked_ring,
                    where = sprintf("%s '%s'", what, name))
    if (length(rings)) regions[[length(regions) + 1]] <- list(name = name, properties = properties, rings = rings)
  }
  regions
}

# Whether the point lies inside the ring (even-odd ray casting in longitude and latitude).
map_contains <- function(ring, point) {
  found <- FALSE
  count <- nrow(ring)
  for (index in seq_len(count)) {
    previous <- if (index == 1) count else index - 1
    y1 <- ring[index, 2]
    y2 <- ring[previous, 2]
    crosses <- (y1 > point[2]) != (y2 > point[2])
    if (crosses && point[1] < (ring[previous, 1] - ring[index, 1]) * (point[2] - y1) / (y2 - y1) + ring[index, 1]) {
      found <- !found
    }
  }
  found
}

# One step of Sutherland-Hodgman: the polygon on the kept side of one edge.
clip_edge <- function(points, inside, crossing) {
  found <- list()
  count <- nrow(points)
  for (index in seq_len(count)) {
    current <- points[index, ]
    previous <- points[if (index == 1) count else index - 1, ]
    if (inside(current)) {
      if (!inside(previous)) found[[length(found) + 1]] <- crossing(previous, current)
      found[[length(found) + 1]] <- current
    } else if (inside(previous)) {
      found[[length(found) + 1]] <- crossing(previous, current)
    }
  }
  if (length(found)) do.call(rbind, found) else NULL
}

# The polygon (a matrix) cut to the rectangle c(left, top, right, bottom); NULL when it lies outside.
map_clipped <- function(points, rect) {
  at_x <- function(x) function(a, b) c(x, a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1]))
  at_y <- function(y) function(a, b) c(a[1] + (b[1] - a[1]) * (y - a[2]) / (b[2] - a[2]), y)
  edges <- list(list(function(p) p[1] >= rect[1], at_x(rect[1])), list(function(p) p[1] <= rect[3], at_x(rect[3])),
                list(function(p) p[2] >= rect[2], at_y(rect[2])), list(function(p) p[2] <= rect[4], at_y(rect[4])))
  for (edge in edges) {
    if (is.null(points)) return(NULL)
    points <- clip_edge(points, edge[[1]], edge[[2]])
  }
  if (!is.null(points) && nrow(points) >= 3) points else NULL
}
