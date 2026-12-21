"""Map of where any base of an air rescue network reaches within 60 km, in one colour: the gaps stay grey."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(bases=data("air_rescue_bases"), reach=60, speed=220, title="Air rescue coverage",
                subtitle="Land within 60 km straight-line distance of a base", caption="Synthetic bases.")
finish(figure, "map_coverage")
