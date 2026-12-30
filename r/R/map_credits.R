# Credits of a map's sources: what the data states about itself, what the user names with `credit`, and a warning
# for supplied boundaries, lines or areas that nobody credits. As the Python package's map_credits.py.

# OpenStreetMap asks for its name and, where a link is not possible (print, PDF), this page written out.
osm_name <- "openstreetmap"
osm_page <- "openstreetmap.org/copyright"

# The attribution a GeoJSON carries, at its top or in its metadata (as openrouteservice writes it).
stated_credit <- function(collection) {
  metadata <- collection$metadata
  given <- collection$attribution %||% (if (is.list(metadata)) metadata$attribution)
  if (length(given) && nzchar(given[[1]])) as.character(given[[1]])
}

# A credit as a sentence; "osm" is OpenStreetMap's, and any text naming OpenStreetMap gets its licence page.
credit_text <- function(credit) {
  text <- if (tolower(credit) == "osm") word("map_osm") else trimws(credit)
  if (grepl(osm_name, tolower(text), fixed = TRUE) && !grepl(osm_page, tolower(text), fixed = TRUE)) {
    text <- sprintf("%s (%s)", sub("\\.+$", "", text), osm_page)
  }
  if (endsWith(text, ".")) text else paste0(text, ".")
}

# The credits of the supplied `layers` (GeoJSON by what it is, NULL when absent), and those nobody credits.
credit_parts <- function(layers, credit) {
  if (isTRUE(credit)) {
    stop("hairline: map: credit names the source (\"osm\" or any text), or is FALSE when none is due", call. = FALSE)
  }
  stated <- lapply(Filter(Negate(is.null), layers), stated_credit)
  is_stated <- !vapply(stated, is.null, logical(1))
  texts <- c(if (is.character(credit)) credit, unlist(stated[is_stated], use.names = FALSE))
  list(credits = unique(vapply(texts, credit_text, character(1), USE.NAMES = FALSE)),
       uncredited = if (is.null(credit)) names(stated)[!is_stated] else character())
}

# The caption with hairline's notes and every credit it does not hold yet; warns about sources without one.
map_attributed <- function(caption, spec) {
  given <- tolower(caption %||% "")
  holds <- function(text) grepl(text, given, fixed = TRUE)
  if (length(spec$uncredited) && !holds("\u00a9") && !holds(osm_name)) {
    warning(sprintf(paste("hairline: map: no source is named for the %s; give credit = \"osm\" for data from",
                          "OpenStreetMap (also by way of a routing engine), credit = \"...\" for another source, or",
                          "credit = FALSE when none is due"), listed(spec$uncredited)), call. = FALSE)
  }
  credits <- Filter(function(text) !holds(tolower(sub("\\.+$", "", text))), spec$credits)
  with_caption(caption, c(spec$notes,
                          if (!is.null(spec$attribution)) word("map_attribution", source = spec$attribution),
                          unlist(credits)))
}
