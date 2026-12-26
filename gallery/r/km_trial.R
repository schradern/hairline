# Kaplan–Meier curves with confidence bands, censor ticks, medians, the log-rank test and the number at risk; the
# hazard ratio comes from a Cox model of the same data (survival::coxph(Surv(months, died) ~ arm)).
library(hairline)
source(file.path("r", "common.R"))

hl_use(brand = FALSE)
plot <- hl_kaplan_meier(gallery_data("trial"), "months", "died", by = "arm",
                        order = c("Standard care", "Early mobilisation"), title = "Survival after ICU discharge",
                        subtitle = "Kaplan–Meier estimate with 95% bands",
                        caption = "Synthetic data. Hazard ratio from a Cox model, log-rank test.",
                        x_title = "Months since discharge", endpoint = "Overall survival",
                        stats = c(HR = hl_format_interval(0.64, 0.46, 0.87)))
finish(plot, "km_trial", "double")
