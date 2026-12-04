"""Research replay: the same engine on the stored 2015-2025 data, reproducibly."""
import csv
from datetime import date

import pytest
from fastapi.testclient import TestClient

from agri.paths import WEATHER_DIR
from agri.weather.openmeteo import WeatherError
from agri.weather.stored import StoredWeather


def test_matches_the_csv_exactly(db_ready):
    rows = {r["time"]: r for r in csv.DictReader(open(WEATHER_DIR / "BD-MYM-01_2015_2025_fao56.csv", encoding="utf-8-sig"))}
    got = StoredWeather().daily(24.56, 90.42, date(2019, 3, 1), date(2019, 3, 5))
    assert sorted(got) == [date(2019, 3, d) for d in range(1, 6)]
    r = rows["2019-03-03"]
    w = got[date(2019, 3, 3)]
    assert w.precip == float(r["precipitation_sum"]) and w.tmax == float(r["temperature_2m_max"]) and w.rs == float(r["shortwave_radiation_sum"])


def test_far_field_is_refused(db_ready):
    with pytest.raises(WeatherError):
        StoredWeather().daily(22.0, 89.0, date(2019, 3, 1), date(2019, 3, 2))


def test_historical_season_replay_is_deterministic(db_ready):
    from agri.api.app import create_app
    from agri.api.deps import get_weather
    app = create_app()
    app.dependency_overrides[get_weather] = lambda: StoredWeather()
    with TestClient(app) as c:
        tok = c.post("/auth/register", json={"phone": "+8801766666660", "full_name": "Replay", "password": "password123"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        land = c.post("/lands", headers=h, json={"name": "MYM replay", "latitude": 24.56, "longitude": 90.42, "area_decimal": 33,
                                                  "soil_type_id": "silt_loam", "bund_height_mm": 100}).json()
        cy = c.post(f"/lands/{land['id']}/cycles", headers=h, json={"season": "Boro", "variety_id": "BRRI_028", "sowing_date": "2019-01-01",
                                                                    "transplanting_date": "2019-01-30"})
        assert cy.status_code == 201, cy.text
        # a tube reading the day before: without it, unlogged trigger days make the state unknown (422)
        assert c.post(f"/lands/{land['id']}/water-observations", headers=h, json={"observed_on": "2019-02-28", "z_obs_mm": -50}).status_code == 201
        a = c.post(f"/lands/{land['id']}/advice/irrigation", headers=h, json={"on": "2019-03-01"})
        assert a.status_code == 200, a.text
        j = a.json()
        assert j["percolation"]["basis"] == "soil_typical" and j["percolation_mm"] == 4.18 and j["et0_mm"] > 0
        b = c.post(f"/lands/{land['id']}/advice/irrigation", headers=h, json={"on": "2019-03-01"}).json()
        assert {k: j[k] for k in ("et0_mm", "etc_mm", "s_provisional_mm", "irrigation_mm", "rain_mm")} == \
               {k: b[k] for k in ("et0_mm", "etc_mm", "s_provisional_mm", "irrigation_mm", "rain_mm")}
