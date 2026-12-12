import math
from datetime import date

from fastapi.testclient import TestClient

from agri.services import satellite as sat


def test_the_square_has_the_area_of_the_land():
    ring = sat.field_square(24.6, 90.4, 100)["geometry"]["coordinates"][0]
    width = (ring[1][0] - ring[0][0]) * 111_320 * math.cos(math.radians(24.6))
    height = (ring[2][1] - ring[1][1]) * 111_320
    assert round(width * height / 40.4686) == 100


def test_a_cloudy_field_is_left_out():
    stats = {"a": {"mean": 0.6}, "b": {"mean": -0.5}, "c": {"mean": 0.0}}
    assert sat.observation("2026-03-01T04:30:00Z", stats) == {"date": "2026-03-01", "ndvi": 0.6, "ndwi": -0.5}
    assert sat.observation("2026-03-01", {**stats, "c": {"mean": 0.5}}) is None


def test_an_image_with_no_data_over_the_field_is_left_out():
    assert sat.observation("2026-03-01", {"a": {"mean": None}, "b": {"mean": None}, "c": {"mean": None}}) is None


def _points(*ndvi):
    return [{"date": f"2026-03-{i + 1:02d}", "ndvi": v, "ndwi": 0.0} for i, v in enumerate(ndvi)]


def _obs(*rows):
    """(day of 2026, ndvi, under water)"""
    return [{"date": date.fromordinal(date(2026, 1, 1).toordinal() + day).isoformat(), "ndvi": v, "ndwi": 0.4 if wet else -0.4}
            for day, v, wet in rows]


def _risks(points, harvest=None):
    return [p["risks"] for p in sat.with_risks(points, harvest)]


def test_water_over_plants_is_a_possible_flood_and_staying_is_waterlogging():
    got = _risks(_obs((0, 0.6, False), (5, -0.2, True), (10, -0.3, True), (20, -0.3, True), (90, -0.3, True)))
    assert got == [[], ["flood"], ["flood"], ["flood", "waterlogging"], ["waterlogging"]]


def test_water_on_an_empty_field_is_not_a_flood():
    assert _risks(_obs((0, 0.1, False), (5, -0.2, True))) == [[], []]


def test_decline_needs_two_low_images_and_is_expected_before_harvest():
    falling = _obs((0, 0.7, False), (5, 0.45, False), (10, 0.44, False))
    assert _risks(falling) == [[], [], ["decline"]]
    assert _risks(falling, harvest=date(2026, 2, 1)) == [[], [], []]
    assert _risks(_obs((0, 0.7, False), (5, 0.45, False), (10, 0.7, False))) == [[], [], []]  # one hazy image


def test_status_says_when_there_is_nothing_recent():
    assert sat.freshness([], date(2026, 3, 10)) == "no_data"
    assert sat.freshness(_obs((0, 0.5, False)), date(2026, 1, 20)) == "ok"
    assert sat.freshness(_obs((0, 0.5, False)), date(2026, 6, 1)) == "old"


def test_endpoint_is_for_the_owner_only(db_ready, monkeypatch):
    from agri.api.app import create_app

    monkeypatch.setattr(sat, "fetch_points", lambda lat, lon, area, today: tuple(_obs((0, 0.7, False), (5, 0.65, False))))
    with TestClient(create_app()) as client:
        def register(phone):
            r = client.post("/auth/register", json={"phone": phone, "full_name": "Sky Farmer", "password": "password123"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        auth = register("+8801722222401")
        land = client.post("/lands", headers=auth, json={"name": "Sky", "latitude": 24.6, "longitude": 90.4, "area_decimal": 33}).json()["id"]
        body = client.get(f"/lands/{land}/satellite", headers=auth).json()
        assert len(body["points"]) == 2 and body["side_m"] == 37 and body["risks"] == []
        assert client.get(f"/lands/{land}/satellite", headers=register("+8801722222402")).status_code == 404


def test_images_are_of_the_land_and_its_surroundings():
    urls = sat.images(24.6, 90.4, "ITEM1", 450)
    for url in urls.values():
        assert url.startswith(sat.API) and "item=ITEM1" in url
        west, south, east, north = map(float, url.split("/bbox/")[1].split("/")[0].split(","))
        assert west < 90.4 < east and south < 24.6 < north
        assert round((north - south) * 111_320) == 450
    assert "colormap_name" in urls["ndvi_image"]


def _series(*ndvi, water=()):
    return [{"date": f"2026-{i + 1:02d}-01", "ndvi": v, "ndwi": 0.4 if i in water else -0.4} for i, v in enumerate(ndvi)]


def test_each_image_gets_a_state_in_plain_words():
    points = _series(0.25, 0.35, 0.5, 0.7, 0.72, 0.7, 0.45, 0.25, -0.2, -0.3, -0.3, water=(8, 9, 10))
    states = [p["state"] for p in sat.with_states(points)]
    assert states == ["growing", "growing", "growing", "dense", "dense", "dense", "falling", "falling", "water", "water", "water"]
    assert [p["state"] for p in sat.with_states(_series(0.1, 0.12, 0.1))] == ["bare"] * 3
    assert [p["state"] for p in sat.with_states(_series(0.35, 0.36, 0.35))] == ["some"] * 3


def test_one_odd_image_does_not_make_a_period():
    points = sat.with_states(_series(0.7, 0.72, 0.1, 0.71, 0.7))
    assert sat.periods(points) == [{"state": "dense", "from": "2026-01-01", "to": "2026-05-01"}]
    assert sat.periods([]) == []


def test_a_few_days_are_not_a_period_of_their_own():
    days = [("01-01", "water"), ("02-01", "bare"), ("02-06", "some"), ("02-09", "bare"), ("03-01", "growing")]
    points = [{"date": f"2026-{day}", "state": state} for day, state in days]
    assert [(p["state"], p["from"], p["to"]) for p in sat.periods(points)] == [
        ("water", "2026-01-01", "2026-01-01"), ("bare", "2026-02-01", "2026-02-09"), ("growing", "2026-03-01", "2026-03-01")]


def test_behind_means_thinner_than_growing_neighbours():
    dry = {"ndvi": 0.4, "ndwi": -0.4}
    assert sat.is_behind(dry, 0.55) is True
    assert sat.is_behind(dry, 0.45) is False            # close to the neighbours
    assert sat.is_behind({"ndvi": 0.1, "ndwi": -0.4}, 0.3) is False   # nothing much is growing around
    assert sat.is_behind({"ndvi": -0.2, "ndwi": 0.4}, 0.6) is False   # under water is the flood flag's job
    assert sat.is_behind(dry, None) is None
