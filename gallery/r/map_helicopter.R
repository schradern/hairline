# Map with reach rings and great-circle flight lines around an air rescue base: 25, 50 and 100 km drawn
# geodesically, straight-line flight times at a cruising speed, and the hospitals the helicopter serves.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(routes = gallery_data("flight_destinations"), center = c(9.4797, 51.3127),
               center_name = "Air rescue base", rings = c(25, 50, 100), speed = 220,
               title = "Reach of an air rescue base", subtitle = "Straight-line distance and flight time at 220 km/h",
               caption = "Synthetic example.")
finish(plot, "map_helicopter", "onehalf")
