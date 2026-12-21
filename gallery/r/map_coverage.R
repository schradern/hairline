# Map of where any base of an air rescue network reaches within 60 km, in one colour: the gaps stay grey.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(bases = gallery_data("air_rescue_bases"), reach = 60, speed = 220, title = "Air rescue coverage",
               subtitle = "Land within 60 km straight-line distance of a base", caption = "Synthetic bases.")
finish(plot, "map_coverage", "onehalf")
