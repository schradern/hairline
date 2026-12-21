import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest
from test_donut import fake_measure

import hairline as hl
from hairline.charts.map import map_spec
from hairline.charts.map_geometry import map_drawing
from hairline.charts.map_projection import destination, distance_km, project
from hairline.charts.map_shapes import clipped, contains, read_collection
from hairline.charts.map_spec import change_text
from hairline.layout.geometry import Box

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "map.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from map_fixtures import case_spec  # noqa: E402

BOX = Box(*FIXTURE["box"])
COLUMNS = {"lon": "lon", "lat": "lat", "name": "name", "value": None, "previous": None, "group": None}


def flat(shapes):
    numbers = []
    for shape in shapes:
        numbers += [shape["x"], shape["y"]] if shape["kind"] == "text" else [v for p in shape["points"] for v in p]
    return numbers


def drawn(option):
    hl.use(brand=False)
    return map_drawing(case_spec(option), BOX, fake_measure, FIXTURE["style"])


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda case: case["options"]["name"])
def test_shapes_match_the_shared_fixture(case):
    shapes = drawn(case["options"])
    assert [s["text"] for s in shapes if s["kind"] == "text"] == \
        [s["text"] for s in case["shapes"] if s["kind"] == "text"]
    assert flat(shapes) == pytest.approx(flat(case["shapes"]), abs=1e-6)


def test_projection_keeps_distances_from_its_centre():
    for pair in FIXTURE["sphere"]:
        start, end = pair["start"], pair["end"]
        assert math.hypot(*project(start, end)) == pytest.approx(distance_km(start, end), rel=1e-9)
        assert distance_km(start, destination(start, 60.0, 120.0)) == pytest.approx(120.0, rel=1e-9)
    assert distance_km([9.48, 51.31], [13.40, 52.52]) == pytest.approx(298, abs=3)


def test_rings_are_circles_and_routes_straight_on_the_page():
    shapes = drawn({"routes": True, "center": [10.0, 50.0], "rings": [10, 25, 50]})
    base = [s for s in shapes if s.get("role") == "base"][0]["points"]
    cx, cy = sum(p[0] for p in base) / len(base), sum(p[1] for p in base) / len(base)
    for ring in [s for s in shapes if s.get("role") == "ring"]:
        radii = [math.hypot(x - cx, y - cy) for x, y in ring["points"]]
        assert max(radii) - min(radii) < 1e-6
    for route in [s for s in shapes if s.get("role") == "route"]:
        (x0, y0), (x1, y1) = route["points"][0], route["points"][-1]
        for x, y in route["points"]:
            assert abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) / math.hypot(x1 - x0, y1 - y0) < 1e-6


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda case: case["options"]["name"])
def test_labels_never_overlap(case):
    style, rects = FIXTURE["style"], []
    for shape in case["shapes"]:
        if shape["kind"] == "text":
            width, size = fake_measure(shape["text"], shape["role"]), style["sizes"][shape["role"]]
            left = {"left": shape["x"], "right": shape["x"] - width, "center": shape["x"] - width / 2}[shape["align"]]
            rects.append((left, shape["y"] - style["cap_height"] * size, left + width, shape["y"]))
    for index, first in enumerate(rects):
        for second in rects[index + 1:]:
            assert not (first[0] < second[2] and second[0] < first[2] and first[1] < second[3]
                        and second[1] < first[3]), (first, second)


def test_changes_carry_their_sign():
    hl.use(brand=False)
    assert change_text(112, 100) == "+12%"
    assert change_text(95, 100) == "\u22125%"
    assert change_text(100, 100) == "0%"
    assert change_text(5, 0) is None


def test_clipping_and_containment():
    assert clipped([[0, 0], [10, 0], [10, 10], [0, 10]], [5, -1, 20, 20]) == [[5, 0], [10, 0], [10, 10], [5, 10]]
    assert clipped([[0, 0], [1, 0], [1, 1]], [5, 5, 6, 6]) == []
    assert contains([[0, 0], [2, 0], [2, 2], [0, 2]], [1, 1]) and not contains([[0, 0], [2, 0], [2, 2]], [3, 1])


@pytest.mark.parametrize(("arguments", "message"), [
    ({"rings": [10]}, "rings are drawn around the base"),
    ({"routes": pd.DataFrame({"name": ["A"], "lon": [9.0], "lat": [50.0]})}, "routes start at the base"),
    ({"points": pd.DataFrame({"name": ["A"], "lon": [9.0], "lat": [50.0], "n": [1]}), "kind": "bars"},
     "needs value= and group="),
    ({"center": [9.0, 50.0], "rings": [-5]}, "above 0 km"),
    ({"center": [9.0, 50.0], "speed": 0}, "speed is in km/h"),
])
def test_errors_name_what_is_missing(arguments, message):
    with pytest.raises(ValueError, match=message):
        map_spec(FIXTURE["regions"], columns=COLUMNS, **arguments)


def test_boundaries_are_checked():
    projected = {"type": "Polygon", "coordinates": [[[500000, 5600000], [500100, 5600000], [500100, 5600100]]]}
    with pytest.raises(ValueError, match="EPSG:4326"):
        map_spec(projected, columns=COLUMNS)
    with pytest.raises(FileNotFoundError, match="no boundary file"):
        read_collection("missing.geojson")
    with pytest.raises(TypeError, match="bundled set"):
        read_collection(42)
    with pytest.raises(ValueError, match="property 'minutes'"):
        map_spec(None, columns=COLUMNS, isochrones={"type": "Polygon", "coordinates": [[[9, 50], [9.1, 50],
                                                                                         [9.1, 50.1]]]})


def test_objects_with_a_geo_interface_are_read():
    class Shape:
        __geo_interface__ = FIXTURE["regions"]
    collection, attribution = read_collection(Shape())
    assert attribution is None and len(collection["features"]) == 2


def test_map_credits_the_bundled_boundaries_and_keys_the_groups():
    hl.use(brand=False)
    data = pd.DataFrame(FIXTURE["grouped"])
    figure = hl.map(points=data, value="n", group="group", kind="donut", title="Admissions", caption="Synthetic.")
    assert figure.caption == "Synthetic. Boundaries: Natural Earth."
    assert [item.label for item in figure.legend_items] == ["Stroke", "Infarction"]
    assert figure.description.startswith("Map. Largest: Alpha (65).")
    figure.figure.canvas.draw()
    assert hl.check_layout(figure) == []


def fills(option, role):
    return [shape["fill"] for shape in drawn(option) if shape.get("role") == role]


def test_coverage_is_one_colour_and_catchments_one_per_group():
    assert len(set(fills({"bases": True, "reach": 40}, "area"))) == 1
    assert len(set(fills({"bases": True, "by": "operator"}, "area"))) == 2
    assert len(set(fills({"bases": True}, "area"))) == 3


def test_catchments_without_reach_stay_in_the_regions_holding_a_base():
    shapes = drawn({"bases": True, "by": "operator"})
    regions = [shape for shape in shapes if shape.get("role") == "region"]
    left = min(point[0] for shape in regions for point in shape["points"])
    assert all(point[0] >= left - 1e-6 for shape in shapes if shape.get("role") == "area" for point in shape["points"])


def test_area_tints_match_their_legend():
    hl.use(brand=False)
    figure = hl.map(FIXTURE["regions"], bases=pd.DataFrame(FIXTURE["bases"]), by="operator")
    keyed = {item.label: item.color for item in figure.legend_items}
    figure.figure.canvas.draw()
    assert {shape["fill"] for shape in figure.shapes if shape.get("role") == "area"} == set(keyed.values())


def test_region_groups_colour_the_named_regions_only():
    regions = [shape for shape in drawn({"region_group": "hospital"}) if shape.get("role") == "region"]
    assert {shape["name"] for shape in regions if shape.get("series") == "Alpha"} == {"West"}
    with pytest.raises(ValueError, match="no boundary feature has the property 'clinic'"):
        map_spec(FIXTURE["regions"], columns=COLUMNS, region_group="clinic")
    with pytest.raises(ValueError, match="reach must be above 0 km"):
        map_spec(FIXTURE["regions"], columns=COLUMNS, bases=pd.DataFrame(FIXTURE["bases"]), reach=0)


def test_a_label_no_place_keeps_off_the_lines_takes_the_fewest_crossings_on_a_halo():
    from hairline.charts.map_labels import place_labels
    style = FIXTURE["style"]
    rules = hl.load_tokens()["map"]
    request = {"center": [100.0, 100.0], "half": [2.0, 2.0], "round": True, "leader": False, "halo": False,
               "lines": [{"text": "Eisenach", "color": style["neutral"]["ink"]}]}
    # Lines every 3 pt across the whole area, plus extra ones over the right of the mark only.
    lines = [[[0.0, y], [200.0, y]] for y in range(0, 201, 3)] + [[[x, 0.0], [x, 200.0]] for x in range(104, 200, 2)]
    shapes = place_labels([request], [], [0.0, 0.0, 200.0, 200.0], fake_measure, style, rules, lines)
    assert [shape["role"] for shape in shapes if shape["kind"] == "polygon"] == ["halo"]
    label = next(shape for shape in shapes if shape["kind"] == "text")
    assert label["x"] < 100  # left of the mark, away from the extra lines
