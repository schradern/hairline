# Donut labels: names and shares outside with leader lines, inside the rings, the centre total and the key.

# Name in ink, share in muted, aligned away from the donut. A wrapped name takes `lines`, the first centred on `y`;
# the share follows the last, or stands alone after an empty last line.
label_pair <- function(segment, x, y, side, measure, style, rules, lines = NULL) {
  lines <- lines %||% segment$name
  count <- length(lines)
  line <- line_height(style, "label")
  space <- rules$label_space * style$sizes$label
  baseline <- baseline_for(y + (count - 1) * line, style, "label")
  neutral <- style$neutral
  align <- if (side == "right") "left" else "right"
  shapes <- lapply(seq_len(count - 1), function(index) {
    shape_text(x, baseline_for(y + (index - 1) * line, style, "label"), lines[index], "label", neutral$ink, align)
  })
  last <- lines[count]
  if (!nzchar(last)) return(c(shapes, list(shape_text(x, baseline, segment$share_text, "label", neutral$muted,
                                                      align))))
  if (side == "right") {
    width <- measure(last, "label")
    return(c(shapes, list(shape_text(x, baseline, last, "label", neutral$ink),
                          shape_text(x + width + space, baseline, segment$share_text, "label", neutral$muted))))
  }
  width <- measure(segment$share_text, "label")
  c(shapes, list(shape_text(x - width - space, baseline, last, "label", neutral$ink, "right"),
                 shape_text(x, baseline, segment$share_text, "label", neutral$muted, "right")))
}

outside_width <- function(ring, measure, style, rules) {
  space <- rules$label_space * style$sizes$label
  widths <- vapply(ring, function(segment) {
    measure(segment$name, "label") + space + measure(segment$share_text, "label")
  }, numeric(1))
  (rules$leader_elbow + rules$leader_run + rules$label_gap) * style$base + max(c(0, widths))
}

# Each label's lines: one while the labels fit beside the ring, wrapped into the room beside a ring of the minimum
# radius otherwise.
outside_lines <- function(ring, box, radius, measure, style, rules, chart) {
  room <- box[3] / 2 - radius - (rules$leader_elbow + rules$leader_run + rules$label_gap) * style$base
  space <- rules$label_space * style$sizes$label
  lapply(ring, function(segment) {
    fit_lines(segment$name, room, measure, chart, "the label", measure(segment$share_text, "label"), space)
  })
}

leader_entries <- function(ring, cx, cy, radius, style, rules, spans = NULL) {
  spans <- spans %||% ring_spans(ring)
  lapply(seq_along(ring), function(index) {
    middle <- mean(spans[[index]])
    list(segment = ring[[index]], side = if (cos(middle * pi / 180) >= -1e-9) "right" else "left",
         anchor = donut_point(cx, cy, radius + rules$leader_offset * style$base, middle),
         knee = donut_point(cx, cy, radius + rules$leader_elbow * style$base, middle))
  })
}

# Each label's side, lines, height `y` and leader `points`, in the segments' own order down each side; `routed` marks
# a leader that turns beyond the ring (see leader_points()). As Python's placed_leaders().
placed_leaders <- function(ring, cx, cy, radius, box, style, rules, spans = NULL, lines = NULL) {
  line <- line_height(style, "label")
  entries <- leader_entries(ring, cx, cy, radius, style, rules, spans)
  lines <- lines %||% lapply(ring, `[[`, "name")
  for (index in seq_along(entries)) entries[[index]]$lines <- lines[[index]]
  elbow <- radius + rules$leader_elbow * style$base
  run <- rules$leader_run * style$base
  placed <- list()
  for (side in c("left", "right")) {
    direction <- if (side == "left") -1 else 1
    group <- Filter(function(entry) entry$side == side, entries)
    group <- group[order(vapply(group, function(entry) entry$knee[2], numeric(1)))]
    counts <- vapply(group, function(entry) length(entry$lines), numeric(1))
    lifts <- (counts - 1) * line / 2
    centres <- spread_blocks(vapply(group, function(entry) entry$knee[2], numeric(1)) + lifts, counts * line,
                             box[2], box[2] + box[4], in_order = TRUE)
    for (index in seq_along(group)) {
      group[[index]]$y <- centres[index] - lifts[index]
      group[[index]]$end_x <- cx + direction * (elbow + run)
      direct <- leader_points(group[[index]], c(cx, cy), radius)
      group[[index]]$routed <- is.null(direct)
      group[[index]]$points <- direct
    }
    for (turn in leader_turns(group, run)) {
      entry <- group[[turn$index]]
      turn_x <- cx + direction * (elbow + turn$run)
      group[[turn$index]]$points <- rbind(entry$anchor, entry$knee, c(turn_x, entry$knee[2]), c(turn_x, entry$y),
                                          c(entry$end_x, entry$y))
    }
    placed <- c(placed, group)
  }
  placed
}

# How far past the elbow each routed leader of a side turns: every one on a line of its own, so that neighbours
# neither share a line nor cross. Among labels pushed down the lowest turns first, among those pushed up the highest.
# As Python's turns().
leader_turns <- function(group, run) {
  routed <- which(vapply(group, function(entry) entry$routed, logical(1)))
  down <- vapply(group[routed], function(entry) entry$y >= entry$knee[2], logical(1))
  unlist(lapply(list(rev(routed[down]), routed[!down]), function(pushed) {
    lapply(seq_along(pushed), function(rank) list(index = pushed[rank], run = run * (rank - 1) / length(pushed)))
  }), recursive = FALSE)
}

# Whether more than `most_routed` labels of one side stand away from their segments, or any does beside a ring that
# the labels have pressed to its minimum radius. As Python's tangled().
leaders_tangled <- function(leaders, radius, style, rules) {
  allowed <- if (radius > rules$min_radius * style$base) rules$most_routed else 0
  routed <- vapply(leaders, function(entry) entry$routed, logical(1))
  sides <- vapply(leaders, function(entry) entry$side, character(1))
  max(c(0, tapply(routed, sides, sum))) > allowed
}

# Labels beside the ring on leader lines that meet their first line; labels taller than the panel run on below it
# (the figure grows to hold them).
outside_labels <- function(ring, cx, cy, radius, box, measure, style, rules, spans = NULL, lines = NULL) {
  shapes <- list()
  for (entry in placed_leaders(ring, cx, cy, radius, box, style, rules, spans, lines)) {
    direction <- if (entry$side == "left") -1 else 1
    shapes[[length(shapes) + 1]] <- list(kind = "line", points = unname(entry$points), color = style$neutral$axis,
                                         width = style$leader_width)
    shapes <- c(shapes, label_pair(entry$segment, entry$end_x + direction * rules$label_gap * style$base, entry$y,
                                   entry$side, measure, style, rules, entry$lines))
  }
  shapes
}

# From the segment to its label's line: across to the label's height at the knee, then along it. A label pushed past
# its segment's height (labels spread apart near the top or bottom) would draw that across the ring: NULL, and the
# leader runs out at the knee's height and turns beyond the ring's widest point instead. As in Python.
leader_points <- function(entry, centre, radius) {
  direct <- rbind(entry$anchor, c(entry$knee[1], entry$y), c(entry$end_x, entry$y))
  if (clear_of_ring(direct, centre, radius)) direct else NULL
}

# Every point along the polyline at least `radius` from the centre.
clear_of_ring <- function(points, centre, radius) {
  steps <- (0:16) / 16
  for (index in seq_len(nrow(points) - 1)) {
    xs <- points[index, 1] + (points[index + 1, 1] - points[index, 1]) * steps
    ys <- points[index, 2] + (points[index + 1, 2] - points[index, 2]) * steps
    if (any(sqrt((xs - centre[1])^2 + (ys - centre[2])^2) < radius - wrap_tolerance)) return(FALSE)
  }
  TRUE
}

# The total's label in as few lines as the hole allows: the block of value and lines fits inside the circle.
total_lines <- function(label, hole, measure, style) {
  panel <- line_height(style, "panel")
  caption <- line_height(style, "caption")
  count <- 1
  while ((panel + count * caption) / 2 < hole) {
    room <- 2 * sqrt(hole^2 - ((panel + count * caption) / 2)^2)
    lines <- wrap_words(label, room + wrap_tolerance, measure, "caption")
    if (widest_line(lines, measure, "caption") > room + wrap_tolerance) break
    if (length(lines) <= count) return(lines)
    count <- count + 1
  }
  words <- strsplit(trimws(label), "\\s+")[[1]]
  widths <- vapply(words, measure, numeric(1), role = "caption")
  stop(sprintf(paste("hairline: donut: total_label '%s' does not fit the hole, %.0f pt across ('%s' alone needs %.0f",
                     "pt). Shorten it, leave it out, or use a wider size"), label, 2 * hole,
               words[which.max(widths)], max(widths)), call. = FALSE)
}

centre_total <- function(total, label, cx, cy, style, lines = NULL) {
  if (is.null(total)) return(list())
  caption_line <- line_height(style, "caption")
  lines <- lines %||% if (!is.null(label) && nzchar(label)) label else character()
  value_baseline <- baseline_for(cy, style, "panel") - length(lines) * caption_line / 2
  shapes <- list(shape_text(cx, value_baseline, total, "panel", style$neutral$ink, "center"))
  for (index in seq_along(lines)) {
    shapes[[index + 1]] <- shape_text(cx, value_baseline + index * caption_line, lines[index], "caption",
                                      style$neutral$muted, "center")
  }
  shapes
}
