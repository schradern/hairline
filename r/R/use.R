# Active settings and hl_use(), the one call that sets the style.

default_settings <- function() {
  tokens <- hl_tokens()
  name <- tokens$default_palette
  list(font = tokens$font$family, base_size = tokens$type$base_size, sizes = list(),
       palette = unname(tokens$palettes[[name]]), palette_name = name, palette_label = sprintf("palette '%s'", name),
       locale = tokens$default_locale, background = "#ffffff", neutral = tokens$neutral, brand_name = NULL,
       base_size_explicit = FALSE, accent = NULL, scheme = "light", ramps = list())
}

# The dark scheme swaps every neutral token (a brand's light neutrals do not carry over); the accent is checked as a
# hex colour.
scheme_settings <- function(settings, scheme, background, accent) {
  if (!is.null(scheme) && !scheme %in% c("light", "dark")) {
    stop(sprintf("hairline: scheme '%s' must be 'light' or 'dark'", scheme), call. = FALSE)
  }
  settings$scheme <- scheme %||% "light"
  if (!is.null(accent)) settings$accent <- validated_entity_colors(c(accent = accent))[["accent"]]
  if (identical(scheme, "dark")) {
    settings$neutral <- hl_tokens()$neutral_dark
    settings$background <- background %||% settings$neutral$surface
  }
  settings
}

#' Active hairline settings
#' @return The settings list set by the last [hl_use()], or the defaults.
#' @examples
#' hl_settings()$font
#' @export
hl_settings <- function() {
  # A host context that changed since is applied first, so the next plot already has its style.
  host_context()
  hairline_state$settings %||% default_settings()
}

role_size <- function(settings, role) {
  settings$sizes[[role]] %||% (hl_tokens()$type$roles[[role]]$factor * settings$base_size)
}

validated_sizes <- function(sizes) {
  roles <- names(hl_tokens()$type$roles)
  unknown <- setdiff(names(sizes), roles)
  if (length(unknown) > 0) {
    stop(sprintf("hairline: unknown text role '%s' in sizes; use one of %s", unknown[1],
                 paste(sort(roles), collapse = ", ")), call. = FALSE)
  }
  for (role in names(sizes)) check_positive(sizes[[role]], sprintf("sizes['%s']", role))
  as.list(sizes %||% list())
}

palette_fields <- function(palette) {
  if (is.null(palette)) return(list())
  colors <- hl_palette(palette)
  if (!length(colors)) {
    stop("hairline: palette has no colours; give a palette name (see hl_palettes()) or hex colours", call. = FALSE)
  }
  named <- is.character(palette) && length(palette) == 1 && !startsWith(palette, "#")
  list(palette = colors, palette_name = if (named) palette else "custom",
       palette_label = if (named) sprintf("palette '%s'", palette) else "custom palette")
}

#' Set hairline's style for this session
#'
#' Each call sets the whole style and replaces the one before; `hl_use()` alone returns to the brand or the
#' defaults. Precedence: these arguments > the brand (`brand =` path, or a `_brand.yml`
#' found from the working directory up to the project root; `brand = FALSE`
#' disables the lookup) > hairline's defaults.
#'
#' @param font Font family; falls back to the bundled 'Hairline Sans' with a warning when missing.
#' @param base_size Body text size in pt; every other size derives from it.
#' @param sizes Named list of role sizes in pt (`title`, `subtitle`, `panel`, `label`, `caption`).
#' @param palette Palette or purpose-set name (e.g. `"calm"`, `"pair"`; see [hl_palettes()]), or a vector of
#'   hex colours.
#' @param locale `"en"` or `"de"`.
#' @param background `"#ffffff"`-style colour or `"transparent"`.
#' @param brand Path to a `_brand.yml`, several paths as layers (institution first), `NULL` to look one up,
#'   or `FALSE`.
#' @param colors Named vector of entity colours, e.g. `c("Unit B" = "#e79d01")`; see [hl_color()].
#' @param output Export type whose brand overrides apply: `"screen"`, `"pdf"`, `"html"` or `"docx"`.
#' @param accent Colour of a lone series (charts without groups), made readable against the background.
#' @param scheme `"light"` (default) or `"dark"`: the dark neutral tokens (a brand's light neutrals do not carry over).
#' @return The active settings, invisibly.
#' @examples
#' hl_use(base_size = 10, locale = "de", accent = "#0b6e4f")
#' hl_settings()$locale
#' hl_use()
#' @export
hl_use <- function(font = NULL, base_size = NULL, sizes = NULL, palette = NULL, locale = NULL,
                   background = NULL, brand = NULL, colors = NULL, output = NULL, accent = NULL, scheme = NULL) {
  # Kept for hl_reapply() once they have been applied: a call that fails must not come back with every new context.
  arguments <- list(font = font, base_size = base_size, sizes = sizes, palette = palette, locale = locale,
                    background = background, brand = brand, colors = colors, output = output, accent = accent,
                    scheme = scheme)
  context <- host_context()
  if (!is.null(context)) {
    locale <- locale %||% context$locale
    base_size <- base_size %||% context$base_size
    if (is.null(brand) && !is.null(context$brand)) brand <- context$brand
    output <- output %||% context$output
    font <- font %||% context$design$font
    accent <- accent %||% context$design$accent
    scheme <- scheme %||% context$design$scheme
  }
  register_bundled_fonts()
  if (!is.null(locale)) locale_symbols(locale)
  check_brand_output(output)
  explicit <- validated_entity_colors(colors)
  resolved_brand <- resolve_brand(brand, output)
  settings <- brand_layer(default_settings(), resolved_brand)
  settings <- utils::modifyList(settings, palette_fields(palette))
  if (!is.null(font)) settings$font <- resolve_family(font)
  if (!is.null(sizes)) settings$sizes <- utils::modifyList(settings$sizes, validated_sizes(sizes))
  check_positive(base_size, "base_size")
  if (!is.null(base_size)) settings[c("base_size", "base_size_explicit")] <- list(as.numeric(base_size), TRUE)
  if (!is.null(locale)) settings$locale <- locale
  if (!is.null(background)) settings$background <- checked_background(background)
  settings <- scheme_settings(settings, scheme, background, accent)
  hairline_state$settings <- settings
  hairline_state$use_arguments <- arguments
  brand_colors <- resolved_brand$entity_colors %||% character()
  configure_entities(c(brand_colors[setdiff(names(brand_colors), names(explicit))], explicit))
  ggplot2::theme_set(theme_hairline_elements(settings))
  invisible(settings)
}

# Apply the last hl_use() call again (its own arguments, the current host context under them): what a new host
# context calls. A session that never called hl_use() has nothing to re-apply.
checked_background <- function(background) {
  valid <- is.character(background) && length(background) == 1 &&
    !inherits(tryCatch(grDevices::col2rgb(background), error = identity), "error")
  if (!valid) {
    stop(sprintf("hairline: background %s is not a colour; use a hex value such as '#ffffff'",
                 paste(format(background), collapse = ", ")), call. = FALSE)
  }
  background
}

hl_reapply <- function() {
  if (is.null(hairline_state$settings)) return(invisible())
  do.call(hl_use, hairline_state$use_arguments %||% list())
}
