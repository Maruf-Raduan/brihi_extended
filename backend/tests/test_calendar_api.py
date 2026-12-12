import pytest
from fastapi.testclient import TestClient

SOIL = {"N": 0.12, "P": 8, "K": 0.15, "S": 12, "Zn": 0.7}


@pytest.fixture(scope="module")
def client(db_ready):
    from agri.api.app import create_app
    with TestClient(create_app()) as c:
        yield c


def _register(client, phone):
    r = client.post("/auth/register", json={"phone": phone, "full_name": "Calendar Farmer", "password": "password123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def auth(client):
    return _register(client, "+8801722222201")


def _land(client, auth, name):
    r = client.post("/lands", headers=auth, json={"name": name, "latitude": 24.6, "longitude": 90.4, "area_decimal": 33})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _cycle(client, auth, land, **kw):
    body = {"season": "Boro", "sowing_date": "2026-01-01", "transplanting_date": "2026-02-10",
            "expected_harvest_date": "2026-05-21", **kw}
    r = client.post(f"/lands/{land}/cycles", headers=auth, json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _get(client, auth, land, on="2026-02-20"):
    return client.get(f"/lands/{land}/calendar", headers=auth, params={"on": on})


def _by_key(body):
    return {e["key"]: e for e in body["events"]}


def test_no_active_cycle(client, auth):
    land = _land(client, auth, "Empty")
    body = _get(client, auth, land).json()
    assert body["cycle"] is None and body["events"] == []


def test_dates_and_no_amounts_when_the_zone_prints_several_options(client, auth):
    land = _land(client, auth, "Zone")
    _cycle(client, auth, land)
    body = _get(client, auth, land).json()
    assert body["cycle"]["season"] == "Boro" and body["crop_day"] == 51
    assert _by_key(body)["urea_3"]["date_from"] == "2026-03-10"
    assert body["notes"] == ["see_fertilizer_tab"]
    assert all(e["products"] == [] for e in body["events"])
    assert client.get(f"/lands/{land}/advice", headers=auth).json() == []


def test_urea_is_split_equally_from_the_soil_test(client, auth):
    land = _land(client, auth, "Soil")
    _cycle(client, auth, land, yield_goal_t_ha=7.5)
    r = client.post(f"/lands/{land}/advice/fertilizer", headers=auth,
                    json={"season": "Boro", "yield_goal_t_ha": 7.5, "soil_test": SOIL})
    assert r.status_code == 200, r.text
    total = next(d for d in r.json()["options"][0]["doses"] if d["nutrient"] == "N")
    e = _by_key(_get(client, auth, land).json())
    urea = {k: next(p for p in e[k]["products"] if p["product"] == "Urea") for k in ("basal", "urea_2", "urea_3")}
    assert urea["basal"] == urea["urea_2"] == urea["urea_3"]
    assert urea["basal"]["kg_max"] == round(total["for_land_product_kg_max"] / 3, 2)
    assert {p["product"] for p in e["basal"]["products"]} == {"Urea", "TSP or DAP", "MOP", "Gypsum", "ZnSO4.H2O"}
    assert len(client.get(f"/lands/{land}/advice", headers=auth).json()) == 1


def test_harvested_cycle_is_not_shown(client, auth):
    land = _land(client, auth, "Done")
    cycle = _cycle(client, auth, land)
    client.post(f"/lands/{land}/cycles/{cycle}/harvest", headers=auth, json={"harvested_on": "2026-05-21"})
    assert _get(client, auth, land).json()["cycle"] is None


def test_wrong_dates_are_refused(client, auth):
    land = _land(client, auth, "Wrong")
    _cycle(client, auth, land, expected_harvest_date="2026-02-01")
    r = _get(client, auth, land)
    assert r.status_code == 422 and r.json()["detail"] == "harvest_before_start"


def test_other_farmers_land_is_not_found(client, auth):
    land = _land(client, auth, "Mine")
    other = _register(client, "+8801722222202")
    assert _get(client, other, land).status_code == 404


def test_chat_tool_returns_the_calendar_of_own_land_only(client, auth):
    import json

    from agri.agent.tools import get_crop_calendar

    land = _land(client, auth, "Chat")
    _cycle(client, auth, land)
    me = client.get("/auth/me", headers=auth).json()["id"]
    cfg = {"configurable": {"user_id": me, "land_id": land, "today": "2026-02-20"}}
    out = json.loads(get_crop_calendar.invoke({}, config=cfg))
    assert {e["key"]: e["estimated"] for e in out["events"]}["urea_3"] is True
    other = client.get("/auth/me", headers=_register(client, "+8801722222203")).json()["id"]
    denied = json.loads(get_crop_calendar.invoke({}, config={"configurable": {"user_id": other, "land_id": land}}))
    assert "error" in denied and "events" not in denied


def test_direct_seeded_aman_is_given_its_urea(client, auth):
    land = _land(client, auth, "BAman")
    _cycle(client, auth, land, season="Aman", establishment="direct_seeded", transplanting_date=None,
           sowing_date="2026-04-01", expected_harvest_date="2026-11-20", yield_goal_t_ha=2.5)
    r = client.post(f"/lands/{land}/advice/fertilizer", headers=auth,
                    json={"season": "Aman", "aman_type": "B.Aman", "yield_goal_t_ha": 2.5, "soil_test": SOIL})
    assert r.status_code == 200, r.text
    total = next(d for d in r.json()["options"][0]["doses"] if d["nutrient"] == "N")
    e = _by_key(_get(client, auth, land, on="2026-04-10").json())
    for key in ("basal", "urea_2"):
        urea = next(p for p in e[key]["products"] if p["product"] == "Urea")
        assert urea["kg_max"] == round(total["for_land_product_kg_max"] / 2, 2)


def _advise(client, auth, land, **body):
    r = client.post(f"/lands/{land}/advice/fertilizer", headers=auth,
                    json={"season": "Boro", "yield_goal_t_ha": 7.5, **body})
    assert r.status_code == 200, r.text


def test_partial_soil_test_says_amounts_are_missing(client, auth):
    land = _land(client, auth, "Partial")
    _cycle(client, auth, land, yield_goal_t_ha=7.5)
    _advise(client, auth, land, soil_test={"N": 0.12})
    assert "partial_soil_test" in _get(client, auth, land).json()["notes"]


def test_later_question_without_soil_values_keeps_the_soil_test_doses(client, auth):
    land = _land(client, auth, "Keep")
    _cycle(client, auth, land, yield_goal_t_ha=7.5)
    _advise(client, auth, land, soil_test=SOIL)
    before = _get(client, auth, land).json()["events"]
    _advise(client, auth, land)
    assert _get(client, auth, land).json()["events"] == before


def test_calendar_has_the_bangla_variety_name_and_no_day_before_sowing(client, auth):
    land = _land(client, auth, "Name")
    v = next(v for v in client.get("/reference/varieties", params={"season": "Boro"}).json() if v["variety_name_bn"])
    _cycle(client, auth, land, variety_id=v["variety_id"])
    body = _get(client, auth, land, on="2025-12-01").json()
    assert body["cycle"]["variety_name_bn"] == v["variety_name_bn"]
    assert body["crop_day"] is None


def test_chat_tool_day_is_the_bangladesh_day(monkeypatch):
    from datetime import date

    from agri.agent import tools as T

    monkeypatch.setattr(T, "bd_today", lambda: date(2031, 1, 2))
    assert T._today({}) == date(2031, 1, 2)
