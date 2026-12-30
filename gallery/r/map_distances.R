# Map of distances as coloured areas: 25, 50 and 100 km around a hospital, darker the nearer, with towns for
# orientation.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(center = c(9.4797, 51.3127), center_name = "Hospital", rings = c(25, 50, 100), fill_rings = TRUE,
               cities = gallery_data("patient_origins"), title = "Distance to the hospital",
               subtitle = "Straight-line distance")
finish(plot, "map_distances", "onehalf")
