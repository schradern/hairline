import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest
from test_donut import fake_measure

import hairline as hl
from hairline.charts.map import map_spec
from hairline.charts.map_colors import distance_shades
from hairline.charts.map_geometry import map_drawing, smoothed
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
    shapes = drawn({"routes": "routes", "center": [10.0, 50.0], "rings": [10, 25, 50]})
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
    figure = hl.map(FIXTURE["regions"], bases=pd.DataFrame(FIXTURE["bases"]), by="operator", credit=False)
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


def road(name="North", coordinates=None, **properties):
    line = {"type": "LineString", "coordinates": coordinates or [[10.0, 50.0], [10.2, 50.2], [10.1, 50.6]]}
    return {"type": "Feature", "properties": {"name": name, **properties}, "geometry": line}


def routed(routes, value=None, **options):
    hl.use(brand=False)
    return map_spec(FIXTURE["regions"], columns={**COLUMNS, "value": value}, routes=routes, center=[10.0, 50.0],
                    **options)


def collected(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def test_supplied_lines_state_their_own_length_and_time_whichever_way_they_run():
    there = [[10.0, 50.0], [10.2, 50.2], [10.1, 50.6]]
    given = routed(collected(road(km=82, minutes=55), road("Back", there[::-1])), speed=220)["routes"]
    assert given[0]["reach"] == "82 km \u00b7 55 min"
    assert given[0]["point"] == given[1]["point"] == [10.1, 50.6]
    assert given[1]["distance"] == pytest.approx(distance_km(there[0], there[1]) + distance_km(there[1], there[2]))
    assert "min" not in given[1]["reach"]  # the flight speed says nothing about a road


def test_supplied_lines_are_framed_and_smoothed_between_their_ends():
    zigzag = [[10.0 + step / 1000, 50.0 + (step % 2) / 100] for step in range(1, 2000)]
    spec = routed(collected(road(coordinates=[[10.0, 50.0], *zigzag, [10.3, 50.3]])))
    line = next(shape for shape in map_drawing(spec, BOX, fake_measure, FIXTURE["style"])
                if shape.get("role") == "route")
    assert max(x for x, _ in line["points"]) <= BOX.x + BOX.width
    ends = [[0.0, 0.0], [100.0, 0.0]]
    bent = smoothed([ends[0], *([x, 3.0 * (-1) ** x] for x in range(1, 100)), ends[1]], 1.0, 6)
    assert [bent[0], bent[-1]] == ends and max(abs(y) for _, y in bent[6:-6]) < 1.5


def test_objects_with_lines_are_routes_and_tables_with_points_stay_tables():
    class Frame(pd.DataFrame):
        geometry_kind = "LineString"

        @property
        def __geo_interface__(self):
            line = road(km=82)
            return collected(line if self.geometry_kind == "LineString" else
                             {**line, "geometry": {"type": "Point", "coordinates": [10.1, 50.6]}})
    table = {"name": ["North"], "lon": [10.1], "lat": [50.6]}
    assert routed(Frame(table))["routes"][0]["paths"] is not None
    places = Frame(table)
    Frame.geometry_kind = "Point"
    assert routed(places)["routes"][0]["paths"] is None


def test_a_place_with_a_number_and_a_route_has_one_label_and_its_distance_in_the_tooltip():
    option = {"points": "points", "routes": "points", "value": "cases", "center": [10.0, 50.0]}
    shapes = drawn(option)
    texts = [shape["text"] for shape in shapes if shape["kind"] == "text"]
    assert sum(text.startswith("Alpha") for text in texts) == 1 and "Alpha\u00a0\u00a0420" in texts
    assert not any(text.endswith("km") for text in texts if text != "20 km")
    tip = next(shape["tip"] for shape in shapes if shape.get("role") == "symbol" and shape["name"] == "Alpha")
    assert tip.startswith("Alpha: 420 \u00b7 ") and tip.endswith("km")
    assert not [shape for shape in shapes if shape.get("role") == "destination"]
    shown = [shape["text"] for shape in drawn({**option, "show_distances": True}) if shape["kind"] == "text"]
    assert sum(text.endswith("km") for text in shown) == len(FIXTURE["points"]["name"]) + 1  # and the scale bar


def test_lines_step_back_beside_numbers_only():
    alone = fill_of("route", routes=pd.DataFrame(FIXTURE["routes"]))
    beside = fill_of("route", routes=pd.DataFrame(FIXTURE["routes"]), points=pd.DataFrame(FIXTURE["points"]),
                     value="cases")
    assert set(alone) == {hl.palette(n=1)[0]} and set(alone).isdisjoint(beside)
    assert len({shape["width"] for shape in drawn({"routes": "routes", "center": [10.0, 50.0]})
                if shape.get("role") == "route"}) == 1


@pytest.mark.parametrize(("features", "message"), [
    ([road(coordinates=[[11.0, 50.0], [11.5, 50.6]])], "neither starts nor ends at the base"),
    ([road(), road()], "more than once"),
    ([road(km="far")], "must be a number"),
    ([{**road(), "properties": {}}], "route 1 has no property 'name'"),
    ([{**road(), "geometry": {"type": "Point", "coordinates": [10.0, 50.0]}}], "has no line"),
])
def test_faulty_lines_are_named(features, message):
    with pytest.raises(ValueError, match=message):
        routed(collected(*features))


def test_numbers_belong_to_points():
    with pytest.raises(ValueError, match="give the places as points="):
        routed(collected(road(n=4)), "n")


BRAND = Path(__file__).resolve().parents[2] / "brands" / "example" / "_brand.yml"


def fill_of(role, colors=None, brand=None, **options):
    hl.use(brand=brand or False)
    spec = map_spec(FIXTURE["regions"], columns={**COLUMNS, "value": options.pop("value", None)}, colors=colors,
                    center=[10.0, 50.0], **options)
    shapes = map_drawing(spec, BOX, fake_measure, FIXTURE["style"])
    return [shape.get("fill", shape.get("color")) for shape in shapes if shape.get("role") == role]


@pytest.mark.skipif(not BRAND.exists(), reason="the example brand comes with the repository")
def test_every_layer_takes_the_brand(tmp_path):
    routes = pd.DataFrame(FIXTURE["routes"])
    plain, branded = fill_of("region"), fill_of("region", brand=BRAND)
    assert set(plain) == {hl.load_tokens()["neutral"]["band"]} and set(plain).isdisjoint(branded)
    times = fill_of("isochrone", brand=BRAND, isochrones=FIXTURE["isochrones"])
    assert times == distance_shades("brand-sequential", 2)
    assert fill_of("band", brand=BRAND, rings=[10, 25], fill_rings=True)[0] == times[0]
    assert set(fill_of("route", brand=BRAND, routes=routes)) == {hl.palette(n=1)[0]}
    own = tmp_path / "_brand.yml"
    own.write_text('color:\n  primary: "#7a1f3d"\ndefaults:\n  hairline:\n    categorical: ["#7a1f3d"]\n'
                   '    band: "#eee8e0"\n', encoding="utf-8")
    assert set(fill_of("region", brand=own)) == {"#eee8e0"}
    hl.use(brand=False)


def test_one_colour_is_for_a_map_without_groups_and_a_ramp_for_driving_times():
    routes = pd.DataFrame(FIXTURE["routes"])
    assert set(fill_of("route", "#7a1f3d", routes=routes)) == {"#7a1f3d"}
    assert set(fill_of("symbol", "#7a1f3d", points=routes, value="patients")) == {
        "#7a1f3d", FIXTURE["style"]["neutral"]["faint"]}  # grey: the place with 0
    assert fill_of("isochrone", "teals", isochrones=FIXTURE["isochrones"]) == distance_shades("teals", 2)
    with pytest.raises(ValueError, match="not a colour"):
        fill_of("route", "harbour", routes=routes)


def test_a_place_with_zero_is_a_grey_dot_and_only_the_given_routes_are_drawn():
    places = pd.DataFrame(FIXTURE["routes"])
    shapes = drawn({"points": "routes", "value": "patients", "routes": "roads", "center": [10.0, 50.0]})
    fills = {shape["name"]: shape["fill"] for shape in shapes if shape.get("role") == "symbol"}
    assert fills["South-east"] == FIXTURE["style"]["neutral"]["faint"]
    assert fills["North"] == fills["West"] != fills["South-east"]
    lined = {shape["series"] for shape in shapes if shape.get("role") == "route"}
    assert "South-east" in set(places["name"]) and "South-east" not in lined


def test_zero_is_explained_in_the_caption_or_written_where_towns_are_grey_too():
    hl.use(brand=False)
    places = pd.DataFrame(FIXTURE["routes"])
    assert hl.map(points=places, value="patients").caption.startswith("Grey dots: 0.")
    beside_towns = hl.map(points=places, value="patients", cities=pd.DataFrame(FIXTURE["bases"]))
    assert "Grey dots" not in beside_towns.caption
    beside_towns.figure.canvas.draw()
    assert "South-east\u00a0\u00a00" in [shape["text"] for shape in beside_towns.shapes if shape["kind"] == "text"]


def test_filled_rings_are_keyed_and_exclude_other_areas():
    hl.use(brand=False)
    figure = hl.map(rings=[50, 25], fill_rings=True, center=(10.0, 50.0), speed=200)
    assert [item.label for item in figure.legend_items] == ["25 km \u00b7 8 min", "50 km \u00b7 15 min"]
    assert "Rings at 25, 50 km" in figure.description
    with pytest.raises(ValueError, match="fill_rings colours the areas"):
        routed(None, fill_rings=True)
    with pytest.raises(ValueError, match="choose one"):
        routed(None, rings=[10], fill_rings=True, isochrones=FIXTURE["isochrones"])


def test_towns_give_way_and_never_widen_the_map():
    towns = pd.DataFrame({"name": ["Alpha", "Beside", "Room", "Far"], "lon": [9.3, 9.301, 10.4, 30.0],
                          "lat": [49.8, 49.801, 49.7, 60.0]})
    hl.use(brand=False)
    options = {"points": pd.DataFrame(FIXTURE["points"]), "columns": {**COLUMNS, "value": "cases"}}
    spec, bare = (map_spec(FIXTURE["regions"], cities=cities, **options) for cities in (towns, None))
    assert spec["frame_points"] == bare["frame_points"]
    shapes = map_drawing(spec, BOX, fake_measure, FIXTURE["style"])
    assert [shape["name"] for shape in shapes if shape.get("role") == "city"] == ["Room"]


def credited(credit=None, caption=None, **data):
    hl.use(brand=False)
    routes = {**collected(road(km=71)), **data}
    return hl.map(routes=routes, center=(10.0, 50.0), credit=credit, caption=caption).caption


OSM_CREDIT = "\u00a9 OpenStreetMap contributors (openstreetmap.org/copyright)."


def test_sources_are_credited_once_and_a_missing_one_is_named(recwarn):
    assert credited("osm") == f"Boundaries: Natural Earth. {OSM_CREDIT}"
    assert credited(["OSRM", "osm"]).endswith(f"OSRM. {OSM_CREDIT}")
    stated = credited(metadata={"attribution": "openrouteservice.org, OpenStreetMap contributors"})
    assert stated.endswith("openrouteservice.org, OpenStreetMap contributors (openstreetmap.org/copyright).")
    assert credited("osm", caption=OSM_CREDIT).count("OpenStreetMap") == 1
    assert credited(False) == "Boundaries: Natural Earth."
    credited(caption="Roads: \u00a9 Survey office")
    assert not recwarn.list
    with pytest.warns(UserWarning, match="no source is named for the routes"):
        credited()
    with pytest.raises(ValueError, match="credit names the source"):
        credited(True)


def test_the_credit_follows_the_language():
    hl.use(brand=False, locale="de")
    try:
        caption = hl.map(routes=collected(road(km=71)), center=(10.0, 50.0), credit="osm").caption
    finally:
        hl.use(locale="en")
    assert caption.endswith("\u00a9 OpenStreetMap-Mitwirkende (openstreetmap.org/copyright).")


def yearly(**changed):
    """Three places by year, the northernmost with the tallest column; the first lacks the first year."""
    rows = [("South", 9.7, 50.7, "2024", 5), ("North", 9.5, 51.6, "2023", 9), ("North", 9.5, 51.6, "2024", 34),
            ("South", 9.7, 50.7, "2023", 0), ("West", 8.9, 51.2, "2024", 1), ("West", 8.9, 51.2, "2024", 2)]
    return pd.DataFrame(rows, columns=["name", "lon", "lat", "year", "n"]).assign(**changed)


def yearly_spec(data, kind="stacked"):
    return map_spec(points=data, columns={**COLUMNS, "value": "n", "group": "year"}, kind=kind, center=[9.4, 51.2])


def test_stacked_columns_are_as_high_as_their_totals():
    shapes = map_drawing(yearly_spec(yearly()), BOX, fake_measure, FIXTURE["style"])
    heights = {}
    for shape in shapes:
        if shape.get("role") == "stack":
            ys = [y for _, y in shape["points"]]
            heights[shape["name"]] = heights.get(shape["name"], 0) + max(ys) - min(ys)
    assert heights["North"] / heights["South"] == pytest.approx(43 / 5)
    assert heights["North"] / heights["West"] == pytest.approx(43 / 3)
    assert {"North\u00a0\u00a043", "West\u00a0\u00a03"} <= {s["text"] for s in shapes if s["kind"] == "text"}


@pytest.mark.parametrize("kind", ["stacked", "bars"])
def test_the_map_reaches_north_to_hold_its_columns(kind):
    shapes = map_drawing(yearly_spec(yearly(), kind), BOX, fake_measure, FIXTURE["style"])
    assert min(y for shape in shapes if shape.get("role") in ("stack", "bar") for _, y in shape["points"]) > BOX.y


def test_groups_keep_one_order_at_every_place():
    ordered = pd.Categorical(yearly()["year"], ["2023", "2024"])
    spec = yearly_spec(yearly(year=ordered))
    assert list(spec["groups"]) == ["2023", "2024"]
    parts = {mark["name"]: [(part["name"], part["value"]) for part in mark["parts"]] for mark in spec["marks"]}
    assert parts == {"North": [("2023", 9), ("2024", 34)], "South": [("2023", 0), ("2024", 5)], "West": [("2024", 3)]}


@pytest.mark.parametrize("kind", ["stacked", "donut"])
def test_parts_of_a_total_are_not_negative(kind):
    with pytest.raises(ValueError, match="must be 0 or more; 'South' has -5"):
        yearly_spec(yearly(n=[-5, 9, 34, 0, 1, 2]), kind)


def test_places_without_any_keep_their_line():
    shapes = map_drawing(yearly_spec(yearly(n=0)), BOX, fake_measure, FIXTURE["style"])
    assert [shape for shape in shapes if shape.get("role") == "stack"] == []
    assert len([shape for shape in shapes if shape.get("role") == "bar_base"]) == 3
