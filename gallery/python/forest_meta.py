"""Forest plot: results table, weighted squares, pooled diamond, log axis and favours labels."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.forest(data("meta"), "study", "or", "low", "high", columns={"Events / n": "events"}, pooled="random",
                   favours=("Favours early mobilisation", "Favours standard care"), effect_heading="OR [95% CI]",
                   title="Early mobilisation and 90-day mortality", subtitle="Odds ratios from five randomised trials",
                   caption="Synthetic data.", size="double")
finish(figure, "forest_meta")
