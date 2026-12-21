# Labels on a map that never overlap each other or the marks: each label tries eight places around its mark
# (right, left, above, below, then the corners), then the same directions further out on a leader line; the first
# place clear of everything wins, else the first clear of labels and marks. As the Python package's map_labels.py.

map_directions <- list(c(1, 0), c(-1, 0), c(0, -1), c(0, 1), c(1, -1), c(1, 1), c(-1, -1), c(-1, 1))
# A round mark's edge towards a corner direction lies at cos(45 degrees) of its radius on each axis.
map_diagonal <- 0.7071067811865476

block_size <- function(lines, measure, style) {
  widths <- vapply(lines, function(line) measure(line$text, "label", line$weight), numeric(1))
  c(max(widths), length(lines) * line_height(style, "label"))
}

block_texts <- function(lines, left, top, width, align, style) {
  x <- switch(align, left = left, right = left + width, center = left + width / 2)
  step <- line_height(style, "label")
  lapply(seq_along(lines), function(index) {
    shape_text(x, baseline_for(top + (index - 0.5) * step, style, "label"), lines[[index]]$text, "label",
               lines[[index]]$color, align, lines[[index]]$weight)
  })
}

# Left and top of a block attached at `point` on the side `direction` points to, and its text alignment.
map_attached <- function(point, direction, size) {
  left <- if (direction[1] > 0) point[1] else if (direction[1] < 0) point[1] - size[1] else point[1] - size[1] / 2
  top <- if (direction[2] > 0) point[2] else if (direction[2] < 0) point[2] - size[2] else point[2] - size[2] / 2
  align <- if (direction[1] > 0) "left" else if (direction[1] < 0) "right" else "center"
  list(left = left, top = top, align = align, rect = c(left, top, left + size[1], top + size[2]))
}

map_reach <- function(request, direction, distance) {
  request$center + direction * (request$half + distance)
}

map_mark_edge <- function(request, direction) {
  share <- if (isTRUE(request$round) && direction[1] != 0 && direction[2] != 0) map_diagonal else 1
  request$center + direction * request$half * share
}

map_overlaps <- function(first, second) {
  first[1] < second[3] && second[1] < first[3] && first[2] < second[4] && second[2] < first[4]
}

map_inside <- function(rect, area) {
  rect[1] >= area[1] && rect[2] >= area[2] && rect[3] <= area[3] && rect[4] <= area[4]
}

# Whether the segment passes through the rectangle (Liang-Barsky clipping).
segment_crosses <- function(rect, start, end) {
  low <- 0
  high <- 1
  delta <- end - start
  steps <- c(-delta[1], delta[1], -delta[2], delta[2])
  rooms <- c(start[1] - rect[1], rect[3] - start[1], start[2] - rect[2], rect[4] - start[2])
  for (index in 1:4) {
    if (steps[index] == 0) {
      if (rooms[index] < 0) return(FALSE)
      next
    }
    share <- rooms[index] / steps[index]
    if (steps[index] < 0) low <- max(low, share) else high <- min(high, share)
    if (low > high) return(FALSE)
  }
  TRUE
}

map_crosses <- function(rect, lines) {
  for (line in lines) {
    for (index in seq_len(nrow(line) - 1)) if (segment_crosses(rect, line[index, ], line[index + 1, ])) return(TRUE)
  }
  FALSE
}

# How many segments of the drawn lines pass through the rectangle.
map_crossings <- function(rect, lines) {
  count <- 0
  for (line in lines) {
    for (index in seq_len(nrow(line) - 1)) count <- count + segment_crosses(rect, line[index, ], line[index + 1, ])
  }
  count
}

map_candidates <- function(request, rules, base) {
  gap <- rules$label_gap * base
  step <- rules$leader_step * base
  found <- lapply(map_directions, function(direction) {
    list(point = map_reach(request, direction, gap), direction = direction, leader = NULL)
  })
  counts <- if (isTRUE(request$leader)) seq_len(rules$leader_steps) else integer()
  for (count in counts) {
    for (direction in map_directions) {
      end <- map_reach(request, direction, count * step)
      found[[length(found) + 1]] <- list(point = map_reach(request, direction, count * step + gap),
                                         direction = direction, leader = rbind(map_mark_edge(request, direction), end))
    }
  }
  found
}

own_rect <- function(request) c(request$center - request$half, request$center + request$half)

map_is_free <- function(option, rect, context, strict) {
  if (!map_inside(rect, context$area)) return(FALSE)
  if (any(vapply(context$taken, map_overlaps, logical(1), first = rect))) return(FALSE)
  if (!is.null(option$leader)) {
    for (other in context$taken) {
      if (!identical(other, context$own) && segment_crosses(other, option$leader[1, ], option$leader[2, ])) {
        return(FALSE)
      }
    }
  }
  !strict || context$halo || !map_crosses(rect, context$lines)
}

# The first place clear of everything; else, of the places clear of labels and marks, the one crossing the fewest
# drawn line segments (the first of equals); else the first. As in Python.
map_chosen_place <- function(options, size, context) {
  rects <- lapply(options, function(option) map_attached(option$point, option$direction, size)$rect)
  for (index in seq_along(options)) {
    if (map_is_free(options[[index]], rects[[index]], context, TRUE)) return(options[[index]])
  }
  loose <- which(vapply(seq_along(options), function(index) {
    map_is_free(options[[index]], rects[[index]], context, FALSE)
  }, logical(1)))
  if (length(loose) == 0) return(options[[1]])
  counts <- vapply(loose, function(index) map_crossings(rects[[index]], context$lines), numeric(1))
  options[[loose[which.min(counts)]]]
}

map_halo_shape <- function(rect, pad, style) {
  box <- c(rect[1:2] - pad, rect[3:4] + pad)
  list(kind = "polygon", role = "halo", points = rbind(box[c(1, 2)], box[c(3, 2)], box[c(3, 4)], box[c(1, 4)]),
       fill = style$neutral$surface)
}

# Texts (and leader lines) for every request list(center, half, round, leader, lines, halo), clear of the
# obstacles' rectangles and, where any place allows, of the drawn `lines`.
place_labels <- function(requests, obstacles, area, measure, style, rules, lines = list()) {
  taken <- obstacles
  shapes <- list()
  for (request in requests) {
    size <- block_size(request$lines, measure, style)
    context <- list(area = area, taken = taken, lines = lines, own = own_rect(request), halo = isTRUE(request$halo))
    chosen <- map_chosen_place(map_candidates(request, rules, style$base), size, context)
    placed <- map_attached(chosen$point, chosen$direction, size)
    taken[[length(taken) + 1]] <- placed$rect
    if (!is.null(chosen$leader)) {
      shapes[[length(shapes) + 1]] <- list(kind = "line", role = "leader", points = chosen$leader,
                                           color = style$neutral$axis, width = style$leader_width)
    }
    # A label left on a line (no place clear of the rings and routes) gets a halo, so the line breaks behind it.
    if (context$halo || map_crosses(placed$rect, lines)) {
      shapes[[length(shapes) + 1]] <- map_halo_shape(placed$rect, rules$halo_pad * style$base, style)
    }
    shapes <- c(shapes, block_texts(request$lines, placed$left, placed$top, size[1], placed$align, style))
  }
  shapes
}
