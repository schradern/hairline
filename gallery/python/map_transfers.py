"""Map of transfers to one hospital: a circle by the number of patients at each referring place, a grey dot where
nobody came from, and lines from the places that refer most."""

import hairline as hl

from common import data, finish

hl.use(brand=False)
places = data("patient_origins")
figure = hl.map(points=places, value="patients", routes=places[places["patients"] >= 50], center=(9.4797, 51.3127),
                center_name="Hospital", title="Where transferred patients come from",
                subtitle="Patients per place; lines from 50 patients", caption="Synthetic data.", size="onehalf")
finish(figure, "map_transfers")
