"""Map with reach rings and great-circle flight lines around an air rescue base: 25, 50 and 100 km drawn
geodesically, straight-line flight times at a cruising speed, and the hospitals the helicopter serves."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(routes=data("flight_destinations"), center=(9.4797, 51.3127), center_name="Air rescue base",
                rings=[25, 50, 100], speed=220, title="Reach of an air rescue base",
                subtitle="Straight-line distance and flight time at 220 km/h",
                caption="Synthetic example.", size="onehalf")
finish(figure, "map_helicopter")
