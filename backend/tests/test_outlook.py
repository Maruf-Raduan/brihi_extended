from agri.services import outlook


def raw(**day):
    base = {"weather_code": 1, "temperature_2m_max": 30, "temperature_2m_min": 22, "precipitation_sum": 0,
            "precipitation_probability_max": 10, "wind_gusts_10m_max": 15}
    base.update(day)
    return {"daily": {"time": ["2026-01-01"], **{k: [v] for k, v in base.items()}},
            "current": {"temperature_2m": 27, "relative_humidity_2m": 80, "precipitation": 0, "wind_speed_10m": 9,
                        "weather_code": 1}}


def test_warnings_come_from_the_thresholds():
    assert outlook.shape(raw())["days"][0]["warnings"] == []
    rough = raw(weather_code=96, precipitation_sum=60, wind_gusts_10m_max=55)
    assert outlook.shape(rough)["days"][0]["warnings"] == ["storm", "heavy_rain", "strong_wind"]
    assert outlook.shape(raw(temperature_2m_max=38, temperature_2m_min=10))["days"][0]["warnings"] == ["heat", "cold"]


def test_a_day_with_a_missing_value_is_left_out():
    assert outlook.shape(raw(precipitation_sum=None))["days"] == []
