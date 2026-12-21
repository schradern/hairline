# Map of catchment areas: each place takes the colour of its nearest university hospital, within the states that
# hold them.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(bases = gallery_data("university_hospitals"), by = "name", title = "Nearest university hospital",
               subtitle = "Straight-line distance, Baden-Württemberg and Bavaria", caption = "Synthetic example.")
finish(plot, "map_catchments", "onehalf")
