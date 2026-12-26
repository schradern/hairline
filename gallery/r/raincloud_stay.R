# Raincloud: half densities, boxes and points per unit, n under the groups, test results as brackets.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_raincloud(gallery_data("stays"), "unit", "days", title = "Length of ICU stay by unit",
                     subtitle = "Days from admission to discharge, 2025", y_title = "Days",
                     caption = "Synthetic data.", comparisons = "all")
finish(plot, "raincloud_stay", "double")
