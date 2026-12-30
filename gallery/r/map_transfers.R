# Map of transfers to one hospital: a circle by the number of patients at each referring place, a grey dot where
# nobody came from, and lines from the places that refer most.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
places <- gallery_data("patient_origins")
plot <- hl_map(points = places, value = "patients", routes = places[places$patients >= 50, ],
               center = c(9.4797, 51.3127), center_name = "Hospital", title = "Where transferred patients come from",
               subtitle = "Patients per place; lines from 50 patients", caption = "Synthetic data.")
finish(plot, "map_transfers", "onehalf")
