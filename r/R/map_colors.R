# Colours of a map: the land, tinted in an active brand's colour, areas laid over it as opaque tints, and what
# `colors` means for a map with and without groups. As the Python package's map_colors.py.

# `colour` at `share` over `ground`, as one opaque colour.
laid_over <- function(colour, ground, share) {
  channels <- vapply(c(2, 4, 6), function(start) {
    round(strtoi(substr(colour, start, start + 1), 16L) * share + strtoi(substr(ground, start, start + 1), 16L) *
            (1 - share))
  }, numeric(1))
  sprintf("#%02x%02x%02x", channels[1], channels[2], channels[3])
}

# The neutral band; under a brand a light tint of its first colour, unless the brand file sets `band` itself.
land_colour <- function() {
  settings <- hl_settings()
  tokens <- hl_tokens()
  band <- settings$neutral$band
  if (is.null(settings$brand_name) || !band %in% c(tokens$neutral$band, tokens$neutral_dark$band)) return(band)
  laid_over(lone_colour(settings), settings$neutral$surface, tokens$map$land_share)
}

# The colour laid over the land at map$area_share, as one opaque colour: the area and its legend square match, and
# neighbouring areas never mix.
area_tint <- function(colour) laid_over(colour, land_colour(), hl_tokens()$map$area_share)

# The colour of routes, circles and coverage, the groups' colours, and the driving times' ramp. One colour
# ("#0b3d6e") is for the first, named colours for the groups, a ramp's name for groups or driving times.
map_colours <- function(colors, has_groups, has_times) {
  if (is.null(colors) || !is.null(names(colors))) {
    return(list(lone = lone_colour(), groups = colors, ramp = default_ramp()))
  }
  if (is_colour(colors) || !(has_groups || has_times)) {
    return(list(lone = single_colour(colors, "map"), groups = NULL, ramp = default_ramp()))
  }
  list(lone = lone_colour(), groups = colors, ramp = if (has_times) colors else default_ramp())
}

# `count` steps of a ramp's lighter half, light to dark, thinned so that names stay readable on the darkest (the dark
# half would thin to grey).
distance_shades <- function(ramp_name, count) {
  if (count == 0) return(character())
  colours <- hl_ramp(ramp_name, 2 * count + 1)[seq_len(count) + 1]
  vapply(colours, laid_over, character(1), ground = hl_settings()$neutral$surface,
         share = hl_tokens()$map$shade_share, USE.NAMES = FALSE)
}

# Colour of what steps back (distances, towns for orientation): grey, which reads on bare land only.
quiet_colour <- function(is_on_colour) {
  neutral <- hl_settings()$neutral
  if (is_on_colour) neutral$ink else neutral$muted
}

# The colour of lines beside numbers: laid over the land at map$route_share.
stepped_back <- function(colour, land) laid_over(colour, land, hl_tokens()$map$route_share)
