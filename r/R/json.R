# The interactive targets as JSON, as jsonlite::toJSON(auto_unbox = TRUE, digits = NA) writes them, but column by
# column where a list holds many records of the same fields (a series' tips and marks): jsonlite dispatches per
# element, which took seconds for a figure of 100,000 points.

json_strings <- function(texts) {
  texts <- enc2utf8(as.character(texts))
  texts <- gsub("\\", "\\\\", texts, fixed = TRUE)
  texts <- gsub("\"", "\\\"", texts, fixed = TRUE)
  texts <- gsub("\n", "\\n", texts, fixed = TRUE)
  texts <- gsub("\r", "\\r", texts, fixed = TRUE)
  texts <- gsub("\t", "\\t", texts, fixed = TRUE)
  texts <- gsub("[\001-\037]", "", texts)
  paste0("\"", texts, "\"")
}

json_numbers <- function(values) {
  texts <- sprintf("%.15g", values)
  texts[is.na(values)] <- "null"
  texts
}

json_atoms <- function(values) {
  if (is.logical(values)) return(ifelse(is.na(values), "null", ifelse(values, "true", "false")))
  if (is.numeric(values)) return(json_numbers(values))
  json_strings(values)
}

# One value: an atomic vector of length one unboxed, longer ones as arrays, named lists as objects, the rest as
# arrays.
json_value <- function(value) {
  if (is.null(value)) return("{}")
  if (is.atomic(value)) {
    if (is.matrix(value)) return(paste0("[", paste(apply(value, 1, json_value_array), collapse = ","), "]"))
    if (length(value) == 1) return(json_atoms(value))
    return(json_value_array(value))
  }
  if (!is.null(names(value)) && length(value)) {
    return(paste0("{", paste0(json_strings(names(value)), ":", vapply(value, json_value, ""), collapse = ","), "}"))
  }
  records <- json_records(value)
  if (!is.null(records)) return(records)
  paste0("[", paste(vapply(value, json_value, ""), collapse = ","), "]")
}

json_value_array <- function(values) paste0("[", paste(json_atoms(values), collapse = ","), "]")

# A list of records with the same fields, each field an atomic vector of one length throughout (or a list of
# single strings), written field by field; NULL when the list is not of that kind.
json_records <- function(records) {
  named <- vapply(records, function(record) is.list(record) && !is.null(names(record)), logical(1))
  if (length(records) < 2 || !all(named)) return(NULL)
  fields <- names(records[[1]])
  if (!all(vapply(records, function(record) identical(names(record), fields), logical(1)))) return(NULL)
  columns <- lapply(fields, function(field) json_field(lapply(records, `[[`, field)))
  if (any(vapply(columns, is.null, logical(1)))) return(NULL)
  pieces <- do.call(paste0, c(list("{"), unlist(lapply(seq_along(fields), function(index) {
    list(if (index > 1) "," else "", json_strings(fields[index]), ":", columns[[index]])
  }), recursive = FALSE), list("}")))
  paste0("[", paste(pieces, collapse = ","), "]")
}

json_field <- function(values) {
  if (all(vapply(values, is.list, logical(1)))) {
    lengths <- lengths(values)
    if (length(unique(lengths)) != 1 || lengths[1] < 1) return(NULL)
    flat <- unlist(values, recursive = FALSE)
    if (!all(vapply(flat, function(value) is.atomic(value) && length(value) == 1, logical(1)))) return(NULL)
    if (length(unique(vapply(flat, function(value) class(value)[1], ""))) != 1) return(NULL)
    return(json_rows(json_atoms(unlist(flat, use.names = FALSE)), lengths[1], TRUE))
  }
  if (!all(vapply(values, function(value) is.atomic(value) && !is.matrix(value), logical(1)))) return(NULL)
  lengths <- lengths(values)
  if (length(unique(lengths)) != 1 || lengths[1] < 1) return(NULL)
  if (length(unique(vapply(values, function(value) class(value)[1], ""))) != 1) return(NULL)
  json_rows(json_atoms(unlist(values, use.names = FALSE)), lengths[1], lengths[1] > 1)
}

# Atoms written `width` per record, as arrays when `boxed`.
json_rows <- function(atoms, width, boxed) {
  if (!boxed) return(atoms)
  rows <- matrix(atoms, ncol = width, byrow = TRUE)
  paste0("[", do.call(paste, c(lapply(seq_len(width), function(index) rows[, index]), sep = ",")), "]")
}
