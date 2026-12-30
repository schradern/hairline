# Map with a stacked column at each place: the height is the place's total, the steps its years, light to dark.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_map(points = gallery_data("patient_origins_by_year"), value = "patients", group = "year", kind = "stacked",
               colors = "blues", center = c(9.4797, 51.3127), center_name = "Hospital",
               title = "Where transferred patients come from", subtitle = "Patients per place and year, 2021 to 2025",
               caption = "Synthetic data.")
finish(plot, "map_years", "onehalf")
