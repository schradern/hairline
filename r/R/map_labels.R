# Labels on a map that never overlap each other or the marks: each label tries eight places around its mark
# (right, left, above, below, then the corners), then the same directions further out on a leader line; the first
# place clear of everything wins, else the first clear of labels and marks. As the Python package's map_labels.py.

map_directions <- list(c(1, 0), c(-1, 0), c(0, -1), c(0, 1), c(1, -1), c(1, 1), c(-1, -1), c(-1, 1))
# Between those, for a label no place in the eight directions keeps clear.
map_finer_directions <- list(c(1, -0.5), c(1, 0.5), c(-1, -0.5), c(-1, 0.5), c(0.5, -1), c(0.5, 1), c(-0.5, -1),
                             c(-0.5, 1))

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
  share <- if (isTRUE(request$round)) 1 / sqrt(sum(direction^2)) else 1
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

map_candidates <- function(request, steps, rules, base, directions = map_directions) {
  gap <- rules$label_gap * base
  step <- rules$leader_step * base
  found <- lapply(directions, function(direction) {
    list(point = map_reach(request, direction, gap), direction = direction, leader = NULL)
  })
  counts <- if (isTRUE(request$leader)) seq_len(steps) else integer()
  for (count in counts) {
    for (direction in directions) {
      end <- map_reach(request, direction, count * step)
      found[[length(found) + 1]] <- list(point = map_reach(request, direction, count * step + gap),
                                         direction = direction, leader = rbind(map_mark_edge(request, direction), end))
    }
  }
  found
}

own_rect <- function(request) c(request$center - request$half, request$center + request$half)

# Whether the mark `own` is the rectangle's or has its centre in it (a small circle on a large one).
map_holds <- function(rect, own) {
  x <- (own[1] + own[3]) / 2
  y <- (own[2] + own[4]) / 2
  identical(rect, own) || (rect[1] <= x && x <= rect[3] && rect[2] <= y && y <= rect[4])
}

map_is_free <- function(option, rect, context, strict) {
  if (!map_inside(rect, context$area)) return(FALSE)
  if (any(vapply(context$taken, map_overlaps, logical(1), first = rect))) return(FALSE)
  if (!is.null(option$leader)) {
    for (other in context$taken) {
      if (!map_holds(other, context$own) && segment_crosses(other, option$leader[1, ], option$leader[2, ])) {
        return(FALSE)
      }
    }
  }
  !strict || !map_crosses(rect, context$lines)
}

# The first place clear of everything; else, of the places clear of labels and marks, the one crossing the fewest
# drawn line segments (the first of equals); NULL when every place meets a label or mark. As in Python.
map_chosen_place <- function(options, size, context) {
  rects <- lapply(options, function(option) map_attached(option$point, option$direction, size)$rect)
  for (index in seq_along(options)) {
    if (map_is_free(options[[index]], rects[[index]], context, TRUE)) return(options[[index]])
  }
  loose <- which(vapply(seq_along(options), function(index) {
    map_is_free(options[[index]], rects[[index]], context, FALSE)
  }, logical(1)))
  if (length(loose) == 0) return(NULL)
  counts <- vapply(loose, function(index) map_crossings(rects[[index]], context$lines), numeric(1))
  options[[loose[which.min(counts)]]]
}

# A rectangle in the colour of the ground under a label that lies on lines, so the lines break behind it.
map_halo_shape <- function(rect, pad, ground) {
  box <- c(rect[1:2] - pad, rect[3:4] + pad)
  list(kind = "polygon", role = "halo", points = rbind(box[c(1, 2)], box[c(3, 2)], box[c(3, 4)], box[c(1, 4)]),
       fill = ground((box[1:2] + box[3:4]) / 2))
}

# The best place near the mark, else further out; an optional label only where nothing at all is in the way.
found_place <- function(request, size, context, rules, base) {
  near <- map_candidates(request, rules$leader_steps, rules, base)
  if (isTRUE(request$optional)) {
    if (any(vapply(context$taken, map_overlaps, logical(1), first = context$own))) return(NULL)
    free <- Filter(function(option) {
      map_is_free(option, map_attached(option$point, option$direction, size)$rect, context, TRUE)
    }, near)
    return(if (length(free)) free[[1]])
  }
  map_chosen_place(near, size, context) %||%
    map_chosen_place(map_candidates(request, rules$leader_steps_far, rules, base,
                                    c(map_directions, map_finer_directions)), size, context)
}

# The leader line, the halo where the label lies on a line, and the texts.
label_shapes <- function(request, chosen, size, context, rules, style, ground) {
  shapes <- list()
  placed <- map_attached(chosen$point, chosen$direction, size)
  if (!is.null(chosen$leader)) {
    shapes <- list(list(kind = "line", role = "leader", points = chosen$leader, color = style$neutral$axis,
                        width = style$leader_width))
  }
  if (map_crosses(placed$rect, context$lines)) {
    shapes[[length(shapes) + 1]] <- map_halo_shape(placed$rect, rules$halo_pad * style$base, ground)
  }
  c(shapes, block_texts(request$lines, placed$left, placed$top, size[1], placed$align, style))
}

# Once per map: a figure is laid out in several passes.
warn_crowded <- function(crowded) {
  if (!length(crowded) || identical(hairline_state$crowded_labels, crowded)) return(invisible())
  hairline_state$crowded_labels <- crowded
  warning(sprintf(paste("hairline: map: no free place for the label of %s, which overlaps another; draw the map",
                        "larger, or label fewer places"), listed(crowded)), call. = FALSE)
}

# Texts (and leader lines) for every request list(center, half, round, leader, lines), clear of the
# obstacles' rectangles and, where any place allows, of the drawn `lines`; one that must lie on a line gets a halo
# in the `ground` colour there. A label that finds no place at all stays beside its mark, with a warning; an
# `optional` one is left out with its `mark`.
place_labels <- function(requests, obstacles, area, measure, style, rules, lines = list(),
                         ground = function(point) style$neutral$surface) {
  taken <- obstacles
  shapes <- list()
  crowded <- character()
  for (request in requests) {
    size <- block_size(request$lines, measure, style)
    context <- list(area = area, taken = taken, lines = lines, own = own_rect(request))
    chosen <- found_place(request, size, context, rules, style$base)
    if (isTRUE(request$optional)) {
      if (is.null(chosen)) next
      shapes[[length(shapes) + 1]] <- request$mark
      taken[[length(taken) + 1]] <- context$own
    } else if (is.null(chosen)) {
      chosen <- map_candidates(request, 0, rules, style$base)[[1]]
      crowded <- c(crowded, request$lines[[1]]$text)
    }
    taken[[length(taken) + 1]] <- map_attached(chosen$point, chosen$direction, size)$rect
    shapes <- c(shapes, label_shapes(request, chosen, size, context, rules, style, ground))
  }
  warn_crowded(crowded)
  shapes
}
