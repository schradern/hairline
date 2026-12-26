"""Kaplan–Meier curves with confidence bands, censor ticks, medians, the log-rank test and the number at risk; the
hazard ratio comes from a Cox model of the same data (survival::coxph(Surv(months, died) ~ arm) in R)."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.kaplan_meier(data("trial"), "months", "died", by="arm", order=["Standard care", "Early mobilisation"],
                         title="Survival after ICU discharge", subtitle="Kaplan–Meier estimate with 95% bands",
                         caption="Synthetic data. Hazard ratio from a Cox model, log-rank test.",
                         x_title="Months since discharge", endpoint="Overall survival",
                         stats=[("HR", hl.format_interval(0.64, 0.46, 0.87))], size="double")
finish(figure, "km_trial")
