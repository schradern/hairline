"""Map with proportional circles on locations: cases per centre this year and the change since last year, labels
placed clear of each other (on leader lines where a centre's neighbours leave no room)."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(points=data("stroke_units"), value="cases", previous="previous", period="2024",
                title="Stroke unit admissions by centre", subtitle="2025; circle area by cases, change since 2024",
                caption="Synthetic data.", size="onehalf")
finish(figure, "map_sites")
