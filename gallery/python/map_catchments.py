"""Map of catchment areas: each place takes the colour of its nearest university hospital, within the states that
hold them."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(bases=data("university_hospitals"), by="name", title="Nearest university hospital",
                subtitle="Straight-line distance, Baden-Württemberg and Bavaria", caption="Synthetic example.")
finish(figure, "map_catchments")
