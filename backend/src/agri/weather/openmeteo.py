"""Open-Meteo daily weather (the same variables the repo's data_fetch.py collected)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

import httpx

from agri.config import get_settings
from agri.domain.et0 import DailyWeather

DAILY = ("temperature_2m_max,temperature_2m_min,relative_humidity_2m_max,relative_humidity_2m_min,"
         "precipitation_sum,shortwave_radiation_sum,wind_speed_10m_mean")


class WeatherError(RuntimeError):
    pass


@dataclass(frozen=True)
class DayWeather:
    day: date
    w: DailyWeather


class WeatherProvider(Protocol):
    def daily(self, lat: float, lon: float, start: date, end: date) -> dict[date, DailyWeather]: ...


class OpenMeteo:
    def daily(self, lat: float, lon: float, start: date, end: date) -> dict[date, DailyWeather]:
        """The forecast API keeps only about 2 months of past days and the archive API lags a few days, so a crop
        season often spans both: fetch from the more suitable one, then fill missing days from the other."""
        s = get_settings()
        today = date.today()
        archive = (today - start) > timedelta(days=80) and end < today - timedelta(days=5)
        out = self._fetch(s.open_meteo_archive_url if archive else s.open_meteo_forecast_url, lat, lon, start, end)
        missing = [start + timedelta(days=i) for i in range((end - start).days + 1) if start + timedelta(days=i) not in out]
        if missing:
            if archive:
                other, a, b = s.open_meteo_forecast_url, min(missing), max(missing)
            else:  # the archive has no future days
                other, a, b = s.open_meteo_archive_url, min(missing), min(max(missing), today - timedelta(days=1))
            if a <= b:
                try:
                    for k, v in self._fetch(other, lat, lon, a, b).items():
                        out.setdefault(k, v)
                except WeatherError:
                    pass  # the caller reports the days that are still missing
        return out

    @staticmethod
    def _fetch(url: str, lat: float, lon: float, start: date, end: date) -> dict[date, DailyWeather]:
        s = get_settings()
        params = {"latitude": lat, "longitude": lon, "start_date": start.isoformat(), "end_date": end.isoformat(),
                  "daily": DAILY, "wind_speed_unit": "ms", "timezone": "Asia/Dhaka"}
        try:
            r = httpx.get(url, params=params, timeout=s.weather_timeout_s)
            r.raise_for_status()
            d = r.json()["daily"]
        except Exception as e:  # network, HTTP or shape errors all mean "no weather"
            raise WeatherError(f"Open-Meteo request failed: {e}") from e
        out: dict[date, DailyWeather] = {}
        for i, t in enumerate(d["time"]):
            vals = [d[k][i] for k in DAILY.split(",")]
            if any(v is None for v in vals):
                continue
            tx, tn, rhx, rhn, pr, rs, ws = vals
            out[date.fromisoformat(t)] = DailyWeather(tx, tn, ws, rs, rh_max=rhx, rh_min=rhn, precip=pr, wind_height_m=10.0)
        return out
