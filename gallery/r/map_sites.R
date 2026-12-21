# Map with proportional circles on locations: cases per centre this year and the change since last year, labels
# placed clear of each other (on leader lines where a centre's neighbours leave no room).
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(points = gallery_data("stroke_units"), value = "cases", previous = "previous", period = "2024",
               title = "Stroke unit admissions by centre", subtitle = "2025; circle area by cases, change since 2024",
               caption = "Synthetic data.")
finish(plot, "map_sites", "onehalf")
