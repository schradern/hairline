"""Map with a stacked column at each place: the height is the place's total, the steps its years, light to dark."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
figure = hl.map(points=data("patient_origins_by_year"), value="patients", group="year", kind="stacked",
                colors="blues", center=(9.4797, 51.3127), center_name="Hospital",
                title="Where transferred patients come from", subtitle="Patients per place and year, 2021 to 2025",
                caption="Synthetic data.", size="onehalf")
finish(figure, "map_years")
