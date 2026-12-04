from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from agri.domain.et0 import DailyWeather


class FakeWeather:
    """Same weather every day, no network."""
    def __init__(self, rain=0.0):
        self.rain = rain

    def daily(self, lat, lon, start, end):
        out, d = {}, start
        while d <= end:
            out[d] = DailyWeather(33, 25, 2.0, 18, rh_max=95, rh_min=55, precip=self.rain)
            d += timedelta(days=1)
        return out


@pytest.fixture(scope="module")
def client(db_ready):
    from agri.api.app import create_app
    from agri.api.deps import get_weather
    app = create_app()
    app.dependency_overrides[get_weather] = lambda: FakeWeather()
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth(client):
    r = client.post("/auth/register", json={"phone": "+8801711111111", "full_name": "Test Farmer", "password": "password123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_auth_flow(client, auth):
    assert client.get("/auth/me", headers=auth).json()["phone"] == "+8801711111111"
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/login", json={"phone": "+8801711111111", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"phone": "+8801711111111", "password": "password123"}).status_code == 200
    assert client.post("/auth/register", json={"phone": "+8801711111111", "full_name": "x", "password": "password123"}).status_code == 409


def test_aez_lookup(client):
    r = client.get("/reference/aez", params={"lat": 24.6, "lon": 90.4}).json()
    assert r["aez_no"] == 9 and r["status"] == "ok"


@pytest.fixture(scope="module")
def land(client, auth):
    r = client.post("/lands", headers=auth, json={"name": "Plot A", "latitude": 24.6, "longitude": 90.4, "area_decimal": 33,
                                                   "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100, "elevation_m": 14})
    assert r.status_code == 201, r.text
    assert r.json()["aez_no"] == 9
    return r.json()


def test_land_isolated_between_users(client, auth, land):
    other = client.post("/auth/register", json={"phone": "+8801722222222", "full_name": "Other", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/lands/{land['id']}", headers=h2).status_code == 404
    assert client.get("/lands", headers=h2).json() == []
    assert client.post(f"/lands/{land['id']}/irrigation-logs", headers=h2, json={"irrigated_on": "2026-01-01", "amount_mm": 5}).status_code == 404


def test_patch_land_relookups_aez(client, auth):
    r = client.post("/lands", headers=auth, json={"name": "Plot S", "latitude": 24.6, "longitude": 90.4, "area_decimal": 10}).json()
    p = client.patch(f"/lands/{r['id']}", headers=auth, json={"latitude": 25.6, "longitude": 89.3}).json()
    assert p["aez_no"] == 3


def test_irrigation_needs_cycle(client, auth, land):
    r = client.post(f"/lands/{land['id']}/advice/irrigation", headers=auth, json={})
    assert r.status_code == 422 and "crop cycle" in r.json()["detail"]


def test_cycle_validation(client, auth, land):
    bad = client.post(f"/lands/{land['id']}/cycles", headers=auth, json={"season": "Boro", "variety_id": "NOPE", "sowing_date": "2026-01-01"})
    assert bad.status_code == 422
    wrong = client.post(f"/lands/{land['id']}/cycles", headers=auth, json={"season": "Aus", "variety_id": "BRRI_028", "sowing_date": "2026-01-01"})
    assert wrong.status_code == 422


def test_full_irrigation_and_history(client, auth, land):
    start = date.today() - timedelta(days=30)
    c = client.post(f"/lands/{land['id']}/cycles", headers=auth, json={
        "season": "Boro", "variety_id": "BRRI_028", "sowing_date": str(start - timedelta(days=35)),
        "transplanting_date": str(start), "yield_goal_t_ha": 6.0})
    assert c.status_code == 201, c.text
    assert client.post(f"/lands/{land['id']}/cycles", headers=auth, json={"season": "Boro", "sowing_date": str(start)}).status_code == 409

    # 30 dry days with nothing logged: the field passed the trigger without a recorded irrigation -> state unknown, no guess
    stale = client.post(f"/lands/{land['id']}/advice/irrigation", headers=auth, json={})
    assert stale.status_code == 422 and "tube reading" in stale.text
    client.post(f"/lands/{land['id']}/water-observations", headers=auth, json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -100})
    a = client.post(f"/lands/{land['id']}/advice/irrigation", headers=auth, json={})
    assert a.status_code == 200, a.text
    j = a.json()
    assert j["s_start_mm"] == pytest.approx(-15.0) and j["irrigation_mm"] < 100  # one day of losses past the trigger, not hundreds of mm
    assert j["etc_mm"] > 0 and j["stage"] in ("initial", "development", "mid", "late")
    # yesterday's reading (-100 mm) is above the 15 cm trigger: BRRI says wait for the pipe, even if today's losses
    # would take the field past the trigger by evening
    assert j["irrigate"] is False and j["irrigation_mm"] == 0
    if j["s_provisional_mm"] <= j["s_trigger_mm"]:
        assert any(w.startswith("yesterday's tube reading is above the irrigation level") for w in j["warnings"])
    assert any("flowering" in w for w in j["warnings"])

    st = client.get(f"/lands/{land['id']}/water-state", headers=auth).json()
    assert any(r["source"] == "farmer_observation" for r in st)
    # advice is stored
    assert client.get(f"/lands/{land['id']}/advice", headers=auth, params={"kind": "irrigation"}).json()

    # a farmer tube reading overrides the simulation
    o = client.post(f"/lands/{land['id']}/water-observations", headers=auth, json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -150})
    assert o.status_code == 201 and o.json()["s_mm"] == pytest.approx(-22.5)
    j2 = client.post(f"/lands/{land['id']}/advice/irrigation", headers=auth, json={}).json()
    assert j2["s_start_mm"] == pytest.approx(-22.5)
    assert j2["irrigate"] is True

    # logging irrigation changes the state tomorrow
    lg = client.post(f"/lands/{land['id']}/irrigation-logs", headers=auth, json={"irrigated_on": str(date.today()), "amount_mm": 70})
    assert lg.status_code == 201 and lg.json()["crop_cycle_id"] == c.json()["id"]
    assert len(client.get(f"/lands/{land['id']}/irrigation-logs", headers=auth).json()) == 1


def test_fertilizer_logs_and_advice(client, auth, land):
    f = client.post(f"/lands/{land['id']}/fertilizer-logs", headers=auth, json={"applied_on": str(date.today()), "material_name": "Urea", "amount_kg": 10})
    assert f.status_code == 201
    assert float(f.json()["n_kg"]) == pytest.approx(4.6) and "p.212" in f.json()["nutrient_basis"]
    u = client.post(f"/lands/{land['id']}/fertilizer-logs", headers=auth, json={"applied_on": str(date.today()), "material_name": "Mystery mix", "amount_kg": 3})
    assert u.json()["n_kg"] is None and "unknown" in u.json()["nutrient_basis"]
    org = client.post(f"/lands/{land['id']}/fertilizer-logs", headers=auth, json={"applied_on": str(date.today()), "material_kind": "organic",
                                                                                 "material_name": "Cow dung", "amount_kg": 100, "n_kg": 0.5})
    assert float(org.json()["n_kg"]) == 0.5

    a = client.post(f"/lands/{land['id']}/advice/fertilizer", headers=auth, json={"season": "Boro"})
    assert a.status_code == 200, a.text
    assert a.json()["method"] == "zone_pattern" and a.json()["options"]
    assert a.json()["applied_so_far_kg_ha"]["N"] > 0

    s = client.post(f"/lands/{land['id']}/advice/fertilizer", headers=auth,
                    json={"season": "Boro", "yield_goal_t_ha": 7.5, "soil_test": {"N": 0.05, "P": 5, "K": 0.05, "S": 5, "Zn": 0.3}})
    assert s.status_code == 200, s.text
    assert s.json()["options"][0]["table_id"] == "boro-7.5"
    bad = client.post(f"/lands/{land['id']}/advice/fertilizer", headers=auth, json={"season": "Boro", "yield_goal_t_ha": 9, "soil_test": {"N": 0.05}})
    assert bad.status_code == 422


def test_variety_advice_endpoint(client, auth, land):
    r = client.post(f"/lands/{land['id']}/advice/variety", headers=auth, json={"season": "Boro", "on": "2026-01-05", "limit": 3})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["candidates"] >= 1 and len(j["recommended"]) <= 3
    ys = [v["yield_t_ha"] for v in j["recommended"]]
    assert ys == sorted(ys, reverse=True)
    assert all(v["reasons"] and v["rank"] for v in j["recommended"])
    # stored, listed in history
    h = client.get(f"/lands/{land['id']}/advice", headers=auth, params={"kind": "variety"}).json()
    assert h and h[0]["kind"] == "variety"
    assert all(v["window_status"] == "in_window" for v in j["recommended"])
    # July: outside every printed Boro window; only varieties without any window data can remain, and they are flagged
    r2 = client.post(f"/lands/{land['id']}/advice/variety", headers=auth, json={"season": "Boro", "on": "2026-07-01"}).json()
    assert all(v["window_status"] == "no_window_data" for v in r2["recommended"])
    assert client.post(f"/lands/{land['id']}/advice/variety", headers=auth, json={"season": "Boro", "needs": ["x"]}).status_code == 422


def test_cors_preflight_allows_frontend_origin(client):
    r = client.options("/lands", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
                                          "Access-Control-Request-Headers": "authorization"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert client.options("/lands", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}).headers.get("access-control-allow-origin") is None


def test_irrigation_replay_starts_at_transplanting(client, auth):
    """The seedbed weeks are not field days: before transplanting there is no field advice, and after it the water
    balance starts at transplanting (it used to start at seeding and report 'state unknown')."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot T", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=40)),
                                                           "transplanting_date": str(date.today() + timedelta(days=2))})
    seedbed = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={})
    assert seedbed.status_code == 422 and "seedbed" in seedbed.json()["detail"]
    later = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today() + timedelta(days=4))})
    assert later.status_code == 200, later.text
    j = later.json()
    assert j["day_of_stage_clock"] == 45  # the stage clock still counts from seeding
    assert not any("=" in w for w in j["warnings"])  # no parameter names in what the farmer may be shown


def test_logged_irrigation_ends_an_unknown_water_state(client, auth):
    """Trigger passed with nothing logged -> unknown; a later logged irrigation refills to the AWD target (BRRI ~5 cm)."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot R", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=60)),
                                                           "transplanting_date": str(date.today() - timedelta(days=20))})
    assert client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={}).status_code == 422  # unknown
    client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json={"irrigated_on": str(date.today() - timedelta(days=4)), "amount_mm": 60})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={})
    assert r.status_code == 200, r.text
    assert r.json()["s_start_mm"] > 0  # 3 dry days after the refill to +50 mm


def test_standing_water_phase_after_transplanting(client, auth):
    """BRRI: 2-4 cm standing water for the first 10-15 days after transplanting, then AWD."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot E", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=45)),
                                                           "transplanting_date": str(date.today() - timedelta(days=5))})
    j = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={}).json()
    assert j["water_phase"] == "establishment" and "2-4 cm" in j["farmer_rule"] and j["z_trigger_mm"] == 20
    if j["irrigate"]:
        assert j["irrigation_mm"] == pytest.approx(40 - j["s_provisional_mm"], abs=0.2)
    f = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"flowering": True}).json()
    assert f["water_phase"] == "flowering" and "2-4 cm" in f["farmer_rule"]


def test_flowering_advice_never_drains_without_limit(client, auth):
    """Flowering applies to the asked day only; a long unlogged gap is 'unknown', never a huge amount (round 3: 430 mm)."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot F", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=100)),
                                                           "transplanting_date": str(date.today() - timedelta(days=60))})
    client.post(f"/lands/{lid}/water-observations", headers=auth, json={"observed_on": str(date.today() - timedelta(days=12)), "z_obs_mm": -50})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"flowering": True})
    assert r.status_code == 422 and "unknown" in r.json()["detail"]  # 12 dry days without a log
    client.post(f"/lands/{lid}/water-observations", headers=auth, json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -100})
    j = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"flowering": True}).json()
    assert j["water_phase"] == "flowering" and j["irrigation_mm"] < 100


def test_pool_survives_a_database_restart(db_ready):
    """Pooled connections killed by the server (as when the db container restarts) are replaced, not used: login and
    register returned HTTP 500 'terminating connection due to administrator command' until the API restarted."""
    from agri.db.pool import connect, connection
    with connection() as conn:
        pid = conn.execute("select pg_backend_pid() as p").fetchone()["p"]
    with connect(db_ready, autocommit=True) as admin:
        admin.execute("select pg_terminate_backend(pid) from pg_stat_activity "
                      "where datname = current_database() and pid <> pg_backend_pid() and pid = %s", (pid,))
    with connection() as conn:
        assert conn.execute("select 1 as one").fetchone()["one"] == 1


def test_irrigation_logs_only_for_days_that_happened(client, auth):
    """An irrigation dated in the future would enter the water balance as fact (dhan2, 2026-10-21: 'advice followed'
    logged for the 23rd); 'advice followed' pressed twice for one day is one irrigation."""
    from agri.clock import bd_today
    lid = client.post("/lands", headers=auth, json={"name": "Plot L", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20}).json()["id"]
    future = client.post(f"/lands/{lid}/irrigation-logs", headers=auth,
                         json={"irrigated_on": str(bd_today() + timedelta(days=1)), "amount_mm": 22, "source": "advice_followed"})
    assert future.status_code == 422 and "future" in future.json()["detail"]
    body = {"irrigated_on": str(bd_today()), "amount_mm": 22, "source": "advice_followed"}
    a = client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json=body)
    b = client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json=body)
    assert a.status_code == b.status_code == 201 and a.json()["id"] == b.json()["id"]
    client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json={**body, "source": "farmer"})  # a real second irrigation
    assert len(client.get(f"/lands/{lid}/irrigation-logs", headers=auth).json()) == 2


def test_advice_for_a_later_day_does_not_store_forecast_states(client, auth):
    from agri.clock import bd_today
    lid = client.post("/lands", headers=auth, json={"name": "Plot G", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=45)),
                                                           "transplanting_date": str(date.today() - timedelta(days=5))})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(bd_today() + timedelta(days=3))})
    assert r.status_code == 200, r.text
    states = client.get(f"/lands/{lid}/water-state", headers=auth).json()
    assert states and all(date.fromisoformat(s["state_date"]) < bd_today() for s in states)


def test_late_log_or_reading_reaches_later_advice(client, auth):
    """An irrigation logged after the advice for that period was already computed must still count (dhan2: the 18th's
    log never reached the 19th's advice because the 18th's state had been stored before the log)."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot H", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=50)),
                                                           "transplanting_date": str(date.today() - timedelta(days=10))})
    day = str(date.today() - timedelta(days=1))
    before = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={}).json()  # stores the states up to yesterday
    log = client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json={"irrigated_on": day, "amount_mm": 40}).json()
    after = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={}).json()
    assert after["s_start_mm"] > before["s_start_mm"]  # yesterday's irrigation is now in today's starting state
    client.delete(f"/lands/{lid}/irrigation-logs/{log['id']}", headers=auth)
    again = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={}).json()
    assert again["s_start_mm"] == pytest.approx(before["s_start_mm"])  # and removing it takes it out again


def _new_plot(client, auth, name, transplanted_days_ago):
    lid = client.post("/lands", headers=auth, json={"name": name, "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=transplanted_days_ago + 35)),
                                                           "transplanting_date": str(date.today() - timedelta(days=transplanted_days_ago))})
    return lid


def test_forecast_assumes_the_advice_is_followed(client, auth):
    """Advice for a later day: future trigger days cannot be logged yet, so the forecast assumes the advised irrigation is
    applied (it used to say 'water state unknown' for 25 Oct because the 24th was not logged)."""
    from agri.clock import bd_today
    lid = _new_plot(client, auth, "Plot F1", transplanted_days_ago=1)
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(bd_today() + timedelta(days=25))})
    assert r.status_code == 200, r.text
    j = r.json()
    assumed = [w for w in j["warnings"] if w.startswith("forecast: assumes you irrigate")]
    assert assumed, j["warnings"]
    assert j["irrigation_mm"] <= 50 + 22.5 + 15  # never more than one irrigation can be


def test_impossible_replayed_state_is_refused(client, auth):
    """A stored state far below anything AWD allows (e.g. left by an older engine) must not turn into an impossible
    amount (AWS 2026-10-23: 373 mm advised for one day); the farmer is asked for a tube reading instead."""
    from agri.db.pool import connect
    lid = _new_plot(client, auth, "Plot F2", transplanted_days_ago=30)
    with connect() as conn:
        conn.execute("insert into field_water_state(land_id,state_date,s_mm,source) values (%s,%s,%s,'engine')",
                     (lid, date.today() - timedelta(days=1), -320))
        conn.commit()
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())})
    assert r.status_code == 422 and "more than one irrigation can be" in r.json()["detail"], r.text


def test_deep_tube_reading_still_gives_its_amount(client, auth):
    """A measured reading below the trigger is real: the refill from it may exceed the usual amount and is allowed."""
    lid = _new_plot(client, auth, "Plot F3", transplanted_days_ago=30)
    client.post(f"/lands/{lid}/water-observations", headers=auth,
                json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -300})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())})
    assert r.status_code == 200, r.text
    assert r.json()["irrigation_mm"] > 50 + 22.5  # -300 mm x 0.15 = -45 mm, refilled to +50 plus the day's loss


def test_transplanted_crop_without_transplanting_date_asks_for_it(client, auth):
    """The seedbed must not be replayed as the field: a transplanted crop with no transplanting date gets a clear 422."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot F4", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                    "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=10))})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={})
    assert r.status_code == 422 and r.json()["detail"].startswith("no transplanting date"), r.text
    # direct-seeded rice has no transplanting: its field starts at sowing
    lid2 = client.post("/lands", headers=auth, json={"name": "Plot F5", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20,
                                                     "soil_type_id": "clay_loam", "percolation_mm_day": 2.5, "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid2}/cycles", headers=auth, json={"season": "Aus", "variety_id": "BRRI_048", "establishment": "direct_seeded",
                                                            "sowing_date": str(date.today() - timedelta(days=3))})
    assert client.post(f"/lands/{lid2}/advice/irrigation", headers=auth, json={}).status_code == 200


def test_fertilizer_advice_shows_what_is_still_needed(client, auth):
    """The guide dose is a season total: after a logged application the advice gives the remaining amount (never below 0)."""
    lid = client.post("/lands", headers=auth, json={"name": "Plot N1", "latitude": 24.6, "longitude": 90.4, "area_decimal": 33,
                                                    "soil_type_id": "silt_loam", "bund_height_mm": 100}).json()["id"]
    client.post(f"/lands/{lid}/cycles", headers=auth, json={"season": "Boro", "variety_id": "BRRI_028",
                                                           "sowing_date": str(date.today() - timedelta(days=40)),
                                                           "transplanting_date": str(date.today() - timedelta(days=5))})
    before = client.post(f"/lands/{lid}/advice/fertilizer", headers=auth, json={"season": "Boro"}).json()
    n0 = next(d for d in before["options"][0]["doses"] if d["nutrient"] == "N")
    assert "still_needed_kg_ha_min" not in n0 or n0.get("applied_kg_ha") == 0

    # 1 kg urea on 33 decimal = 0.46 kg N on 0.1336 ha = about 3.4 kg N/ha
    client.post(f"/lands/{lid}/fertilizer-logs", headers=auth, json={"applied_on": str(date.today()), "material_name": "Urea", "amount_kg": 1})
    after = client.post(f"/lands/{lid}/advice/fertilizer", headers=auth, json={"season": "Boro"}).json()
    n = next(d for d in after["options"][0]["doses"] if d["nutrient"] == "N")
    assert n["applied_kg_ha"] == pytest.approx(3.4, abs=0.1)
    assert n["still_needed_kg_ha_min"] == pytest.approx(n["min_kg_ha"] - n["applied_kg_ha"], abs=0.11)
    assert n["for_land_still_needed_product_kg_min"] < n["for_land_product_kg_min"] and not n["enough_applied"]
    b = next((d for d in after["options"][0]["doses"] if d["nutrient"] == "B"), None)
    assert b is None or b["applied_tracked"] is False  # boron is not recorded by the logs: no remaining amount

    # far more urea than the season dose: nothing more is needed
    client.post(f"/lands/{lid}/fertilizer-logs", headers=auth, json={"applied_on": str(date.today()), "material_name": "Urea", "amount_kg": 60})
    over = client.post(f"/lands/{lid}/advice/fertilizer", headers=auth, json={"season": "Boro"}).json()
    n2 = next(d for d in over["options"][0]["doses"] if d["nutrient"] == "N")
    assert n2["enough_applied"] and n2["still_needed_kg_ha_max"] == 0 and n2["for_land_still_needed_product_kg_max"] == 0


def test_organic_log_fills_nutrients_from_appendix_6(client, auth, land):
    """Cow dung with no N/P/K entered: the guide's Appendix 6 supply per tonne is used (500 kg -> N 2.5, P 0.75, K 1.15)."""
    r = client.post(f"/lands/{land['id']}/fertilizer-logs", headers=auth, json={
        "applied_on": str(date.today()), "material_kind": "organic", "material_name": "Cowdung (decomposed)", "amount_kg": 500})
    assert r.status_code == 201, r.text
    j = r.json()
    assert float(j["n_kg"]) == pytest.approx(2.5) and float(j["p_kg"]) == pytest.approx(0.75) and float(j["k_kg"]) == pytest.approx(1.15)
    assert "Appendix 6" in j["nutrient_basis"]
    # values the farmer enters still win
    own = client.post(f"/lands/{land['id']}/fertilizer-logs", headers=auth, json={
        "applied_on": str(date.today()), "material_kind": "organic", "material_name": "Cowdung (decomposed)", "amount_kg": 500, "n_kg": 1})
    assert float(own.json()["n_kg"]) == 1 and own.json()["nutrient_basis"] == "supplied by user"


def test_no_irrigation_in_the_last_weeks_before_harvest(client, auth):
    """BRRI p.7.6: stop irrigating 15 days before a Boro harvest and let the field dry; a dry field then is expected,
    so it is neither irrigated nor reported as 'water state unknown'."""
    lid = _new_plot(client, auth, "Plot H1", transplanted_days_ago=90)
    cid = client.get(f"/lands/{lid}/cycles", headers=auth).json()[0]["id"]
    with __import__("agri.db.pool", fromlist=["connect"]).connect() as conn:
        conn.execute("update crop_cycles set expected_harvest_date=%s where id=%s", (date.today() + timedelta(days=5), cid))
        conn.commit()
    # dry pipe reading 3 days ago (inside the stop period), nothing logged since
    client.post(f"/lands/{lid}/water-observations", headers=auth,
                json={"observed_on": str(date.today() - timedelta(days=3)), "z_obs_mm": -200})
    r = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["irrigate"] is False and j["irrigation_mm"] == 0 and j["water_phase"] == "harvest_drain"
    assert any(w.startswith("last weeks before harvest: stop irrigating from") for w in j["warnings"])
    assert j["s_trigger_mm"] == pytest.approx(-22.5)  # the normal AWD trigger is reported, not an internal sentinel


def test_irrigation_logged_today_counts_before_advising(client, auth):
    """dhan2, 2026-10-23: 30 mm logged today, yet the advice said 62 mm (as if nothing was given) while the tube line
    already counted the 30 mm. Now the advice is what is still needed and the tube line is the level after both."""
    lid = _new_plot(client, auth, "Plot T1", transplanted_days_ago=8)  # establishment: keep 2-4 cm (target +40)
    full = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())}).json()
    assert full["water_phase"] == "establishment" and full["irrigate"], full
    client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json={"irrigated_on": str(date.today()), "amount_mm": 10})
    j = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())}).json()
    assert j["irrigation_mm"] == pytest.approx(full["irrigation_mm"] - 10, abs=0.2)  # only the rest
    assert j["expected_tube_level_after_mm"] == pytest.approx(40, abs=0.2)  # the target, after both amounts
    assert any(w.startswith("already logged 10 mm of irrigation") for w in j["warnings"])
    # enough logged: nothing more today
    client.post(f"/lands/{lid}/irrigation-logs", headers=auth, json={"irrigated_on": str(date.today()), "amount_mm": 200,
                                                                    "source": "farmer"})
    k = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())}).json()
    assert k["irrigate"] is False and k["irrigation_mm"] == 0
    assert any(w.endswith("no more is needed today") for w in k["warnings"])


def test_reading_above_trigger_yesterday_means_wait(client, auth):
    """Farmer-question eval 2026-10-23: the pipe read 12 cm yesterday (trigger 15 cm); BRRI says not yet, but the
    engine anticipated today's losses and said 'irrigate now'. It now waits for the pipe; at or past 15 cm it irrigates."""
    lid = _new_plot(client, auth, "Plot W1", transplanted_days_ago=40)
    client.post(f"/lands/{lid}/water-observations", headers=auth,
                json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -140})
    j = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())}).json()
    assert j["s_provisional_mm"] <= j["s_trigger_mm"]  # the look-ahead would have said irrigate
    assert j["irrigate"] is False and j["irrigation_mm"] == 0
    assert any(w.startswith("yesterday's tube reading is above the irrigation level") for w in j["warnings"])
    # pipe at the trigger depth: irrigate to the target
    client.post(f"/lands/{lid}/water-observations", headers=auth,
                json={"observed_on": str(date.today() - timedelta(days=1)), "z_obs_mm": -160})
    k = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": str(date.today())}).json()
    assert k["irrigate"] is True and k["irrigation_mm"] == pytest.approx(50 - k["s_provisional_mm"], abs=0.2)


def test_reading_on_the_asked_day_decides_the_advice(client, auth):
    """AWS 2026-10-23: weeks without records -> 'enter a tube reading'; after a reading dated the asked day the advice
    was 175 mm, from the replayed (drained) start of the day, with the safety limit switched off by the reading. The
    asked day's reading now decides: at or past 15 cm irrigate to the target, above it wait."""
    lid = _new_plot(client, auth, "Plot S1", transplanted_days_ago=40)
    on = str(date.today() - timedelta(days=3))
    assert client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": on}).status_code == 422  # unknown
    client.post(f"/lands/{lid}/water-observations", headers=auth, json={"observed_on": on, "z_obs_mm": -50})
    j = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": on}).json()
    assert j["irrigate"] is False and j["irrigation_mm"] == 0
    assert j["s_start_mm"] == pytest.approx(-7.5)  # the reading (clay loam, phi 0.15), not the replay
    client.post(f"/lands/{lid}/water-observations", headers=auth, json={"observed_on": on, "z_obs_mm": -160})
    k = client.post(f"/lands/{lid}/advice/irrigation", headers=auth, json={"on": on}).json()
    assert k["irrigate"] is True and k["irrigation_mm"] == pytest.approx(50 + 24.0, abs=0.1)  # target - reading
