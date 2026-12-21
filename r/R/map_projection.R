# Sphere maths for maps, in km and degrees (longitude, latitude): great-circle distance, the point at a bearing and
# distance, sampled circles and great circles, and the azimuthal equidistant projection. As the Python package's
# map_projection.py: the earth is a sphere of the mean radius (tokens map$earth_radius_km), within 0.5 % of WGS84
# over a few hundred km; the projection keeps distances and bearings from its centre true, so reach rings around a
# base are exact circles and great-circle lines from it are straight.

earth_radius <- function() hl_tokens()$map$earth_radius_km

radians <- function(value) value * pi / 180

# Angle at the earth's centre between two points, in radians (haversine).
central_angle <- function(start, end) {
  lon1 <- radians(start[1])
  lat1 <- radians(start[2])
  lon2 <- radians(end[1])
  lat2 <- radians(end[2])
  half <- sin((lat2 - lat1) / 2)^2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2)^2
  2 * asin(min(1, sqrt(half)))
}

distance_km <- function(start, end) earth_radius() * central_angle(start, end)

# The point `distance` km from `origin` at `bearing` degrees clockwise from north.
map_destination <- function(origin, bearing, distance) {
  lon <- radians(origin[1])
  lat <- radians(origin[2])
  angle <- distance / earth_radius()
  heading <- radians(bearing)
  end_lat <- asin(sin(lat) * cos(angle) + cos(lat) * sin(angle) * cos(heading))
  end_lon <- lon + atan2(sin(heading) * sin(angle) * cos(lat), cos(angle) - sin(lat) * sin(end_lat))
  c(degrees(end_lon), degrees(end_lat))
}

# A closed geodesic circle as a matrix: `steps` points at equal bearings, the first repeated at the end.
map_circle <- function(center, radius, steps) {
  points <- t(vapply(seq_len(steps) - 1, function(step) map_destination(center, 360 * step / steps, radius),
                     numeric(2)))
  rbind(points, points[1, ])
}

unit_vector <- function(point) {
  lon <- radians(point[1])
  lat <- radians(point[2])
  c(cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat))
}

# `steps` + 1 points along the shorter great circle from start to end (spherical interpolation).
great_circle <- function(start, end, steps) {
  angle <- central_angle(start, end)
  if (angle == 0) return(rbind(start, end, deparse.level = 0))
  first <- unit_vector(start)
  second <- unit_vector(end)
  t(vapply(0:steps, function(step) {
    share <- step / steps
    point <- sin((1 - share) * angle) / sin(angle) * first + sin(share * angle) / sin(angle) * second
    c(degrees(atan2(point[2], point[1])), degrees(atan2(point[3], sqrt(point[1]^2 + point[2]^2))))
  }, numeric(2)))
}

# Azimuthal equidistant position of `point` around `center`, in km east and north of it.
map_project <- function(center, point) {
  angle <- central_angle(center, point)
  lon0 <- radians(center[1])
  lat0 <- radians(center[2])
  lon <- radians(point[1])
  lat <- radians(point[2])
  scale <- if (angle < 1e-12) 1 else angle / sin(angle)
  radius <- earth_radius()
  c(radius * scale * cos(lat) * sin(lon - lon0),
    radius * scale * (cos(lat0) * sin(lat) - sin(lat0) * cos(lat) * cos(lon - lon0)))
}

# [west, south, east, north] of km positions (a matrix, one row each).
map_bounds <- function(points) c(min(points[, 1]), min(points[, 2]), max(points[, 1]), max(points[, 2]))

# The extent grown by `share` of its larger side on every side, and to at least `least` km across.
map_padded <- function(extent, share, least) {
  pad <- share * max(extent[3] - extent[1], extent[4] - extent[2], least)
  middle <- c((extent[1] + extent[3]) / 2, (extent[2] + extent[4]) / 2)
  half <- c(max((extent[3] - extent[1]) / 2, least / 2), max((extent[4] - extent[2]) / 2, least / 2)) + pad
  c(middle - half, middle + half)
}

# Scale (pt per km) and origin that fit the km extent to the box's width, north up, at the box's top; a tall extent
# is capped at `most_tall` times the box width and centred.
map_frame_for <- function(extent, box, most_tall) {
  across <- extent[3] - extent[1]
  up <- extent[4] - extent[2]
  scale <- min(box[3] / across, most_tall * box[3] / up)
  left <- box[1] + (box[3] - across * scale) / 2
  list(scale = scale, west = extent[1], north = extent[4], left = left, top = box[2],
       rect = c(left, box[2], left + across * scale, box[2] + up * scale))
}

# A km position as pt from the figure's top-left corner.
map_to_page <- function(frame, position) {
  c(frame$left + (position[1] - frame$west) * frame$scale, frame$top + (frame$north - position[2]) * frame$scale)
}
