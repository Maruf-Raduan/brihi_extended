import pytest

from agri.domain.et0 import DailyWeather, et0, extraterrestrial, pressure, sat_vp, wind_2m


def test_fao56_example_sat_vp():
    assert sat_vp(24.5) == pytest.approx(3.075, abs=0.005)


def test_wind_conversion():
    assert wind_2m(3.0, 10.0) == pytest.approx(3.0 * 0.748, abs=0.01)
    assert wind_2m(2.0, 2.0) == pytest.approx(2.0, abs=0.01)


def test_pressure_sea_level():
    assert pressure(0) == pytest.approx(101.3)


def test_ra_equator_march():
    assert extraterrestrial(0.0, 80) == pytest.approx(37.82, abs=0.05)


def test_et0_plausible_bangladesh_summer():
    w = DailyWeather(tmax=34, tmin=26, wind=3.0, rs=20, rh_max=95, rh_min=55)
    r = et0(w, 24.5, 10, 150)
    assert 3.5 < r.et0 < 6.5


def test_rh_mean_branch():
    w = DailyWeather(tmax=30, tmin=22, wind=2, rs=15, rh_mean=75)
    assert et0(w, 24, 10, 100).et0 > 0
    with pytest.raises(ValueError):
        et0(DailyWeather(tmax=30, tmin=22, wind=2, rs=15), 24, 10, 100)


def test_matches_repo_custom_et0_on_real_weather():
    import csv

    from agri.paths import WEATHER_DIR
    f = sorted(WEATHER_DIR.glob("BD-MYM-01*.csv"))[0]
    errs = []
    for i, r in enumerate(csv.DictReader(open(f))):
        if i % 20:
            continue
        w = DailyWeather(float(r["temperature_2m_max"]), float(r["temperature_2m_min"]), float(r["wind_speed_10m_mean"]),
                         float(r["shortwave_radiation_sum"]), rh_max=float(r["relative_humidity_2m_max"]),
                         rh_min=float(r["relative_humidity_2m_min"]))
        errs.append(abs(et0(w, float(r["latitude"]), float(r["elevation_m"]), int(r["julian_day"])).et0 - float(r["custom_et0_mm"])))
    assert sum(errs) / len(errs) < 0.03
