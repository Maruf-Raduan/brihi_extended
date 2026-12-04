"""Weather from the stored 2015-2025 Open-Meteo daily data (table weather_daily) - for reproducible research replays.

The same variables and units as the live Open-Meteo provider, so the water-balance code is identical in both modes.
A field is matched to the nearest seeded location; farther than max_km it is refused rather than silently using
another place's weather.
"""
from __future__ import annotations

from datetime import date
from math import asin, cos, radians, sin, sqrt

from agri.db.pool import connection
from agri.domain.et0 import DailyWeather
from agri.weather.openmeteo import WeatherError


def _km(lat1, lon1, lat2, lon2) -> float:
    p = radians(lat2 - lat1) / 2, radians(lon2 - lon1) / 2
    a = sin(p[0]) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(p[1]) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


class StoredWeather:
    def __init__(self, max_km: float = 10.0):
        self.max_km = max_km

    def daily(self, lat: float, lon: float, start: date, end: date) -> dict[date, DailyWeather]:
        with connection() as conn:
            locs = conn.execute("select location_id, latitude, longitude from locations").fetchall()
            if not locs:
                raise WeatherError("no stored weather locations")
            best = min(locs, key=lambda r: _km(lat, lon, float(r["latitude"]), float(r["longitude"])))
            dist = _km(lat, lon, float(best["latitude"]), float(best["longitude"]))
            if dist > self.max_km:
                raise WeatherError(f"stored weather: nearest location {best['location_id']} is {dist:.1f} km away (limit {self.max_km} km)")
            rows = conn.execute(
                "select obs_date, temperature_2m_max tx, temperature_2m_min tn, relative_humidity_2m_max rhx, relative_humidity_2m_min rhn, "
                "precipitation_sum pr, shortwave_radiation_sum rs, wind_speed_10m_mean ws from weather_daily "
                "where location_id=%s and obs_date between %s and %s", (best["location_id"], start, end)).fetchall()
        out: dict[date, DailyWeather] = {}
        for r in rows:
            if any(r[k] is None for k in ("tx", "tn", "rhx", "rhn", "pr", "rs", "ws")):
                continue
            out[r["obs_date"]] = DailyWeather(float(r["tx"]), float(r["tn"]), float(r["ws"]), float(r["rs"]), rh_max=float(r["rhx"]),
                                              rh_min=float(r["rhn"]), precip=float(r["pr"]), wind_height_m=10.0)
        return out
