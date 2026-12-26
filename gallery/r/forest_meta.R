# Forest plot: results table, weighted squares, pooled diamond, log axis and favours labels.
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_forest(gallery_data("meta"), "study", "or", "low", "high",
                  columns = c("Events / n" = "events"), pooled = "random",
                  favours = c("Favours early mobilisation", "Favours standard care"), effect_heading = "OR [95% CI]",
                  title = "Early mobilisation and 90-day mortality",
                  subtitle = "Odds ratios from five randomised trials", caption = "Synthetic data.")
finish(plot, "forest_meta", "double")
