"""Map of distances as coloured areas: 25, 50 and 100 km around a hospital, darker the nearer, with towns for
orientation."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(center=(9.4797, 51.3127), center_name="Hospital", rings=[25, 50, 100], fill_rings=True,
                cities=data("patient_origins"), title="Distance to the hospital", subtitle="Straight-line distance",
                size="onehalf")
finish(figure, "map_distances")
