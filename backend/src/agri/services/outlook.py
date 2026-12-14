"""The coming week at a land, for the home screen: rain, temperature, wind and storms from Open-Meteo.

The warnings are our own simple thresholds on a forecast model. They are not official warnings: for cyclones and
floods the farmer must follow the Bangladesh Meteorological Department.
"""
from __future__ import annotations

import time

import httpx

from agri import cache
from agri.config import get_settings

DAYS = 7
CACHE_S = 30 * 60
HEAVY_RAIN_MM, STRONG_GUST_KMH, HOT_C, COLD_C = 44.0, 40.0, 36.0, 12.0  # our choices
_DAILY = ("weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,"
          "wind_gusts_10m_max")
_CURRENT = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code"
_cache: dict[tuple[float, float], tuple[float, dict]] = {}


def warnings(day: dict) -> list[str]:
    checks = (("storm", day["code"] >= 95), ("heavy_rain", day["rain_mm"] >= HEAVY_RAIN_MM),
              ("strong_wind", day["gust_kmh"] >= STRONG_GUST_KMH), ("heat", day["t_max"] >= HOT_C),
              ("cold", day["t_min"] <= COLD_C))
    return [name for name, hit in checks if hit]


def shape(raw: dict) -> dict:
    """Open-Meteo's columns into one record per day. A day with a missing value is left out, not guessed."""
    d, c = raw["daily"], raw["current"]
    days = []
    for i, date in enumerate(d["time"]):
        values = [d[k][i] for k in _DAILY.split(",")]
        if any(v is None for v in values):
            continue
        code, t_max, t_min, rain, chance, gust = values
        day = {"date": date, "code": code, "t_max": t_max, "t_min": t_min, "rain_mm": rain, "rain_chance": chance,
               "gust_kmh": gust}
        days.append({**day, "warnings": warnings(day)})
    now = {"temperature": c["temperature_2m"], "humidity": c["relative_humidity_2m"], "rain_mm": c["precipitation"],
           "wind_kmh": c["wind_speed_10m"], "code": c["weather_code"]}
    return {"now": now, "days": days}


def outlook(lat: float, lon: float) -> dict:
    """Raises httpx.HTTPError when the weather service cannot be reached."""
    key = (round(lat, 2), round(lon, 2))  # about a kilometre: neighbouring lands share one request
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]
    shared = cache.get_json(f"outlook:{key[0]}:{key[1]}")  # filled by an earlier process, e.g. before a deploy
    if shared is not None:
        _cache[key] = (time.monotonic(), shared)
        return shared
    s = get_settings()
    r = httpx.get(s.open_meteo_forecast_url, timeout=s.weather_timeout_s,
                  params={"latitude": key[0], "longitude": key[1], "daily": _DAILY, "current": _CURRENT,
                          "forecast_days": DAYS, "timezone": "Asia/Dhaka"})
    r.raise_for_status()
    out = shape(r.json())
    _cache[key] = (time.monotonic(), out)
    cache.put_json(f"outlook:{key[0]}:{key[1]}", out, CACHE_S)
    return out
