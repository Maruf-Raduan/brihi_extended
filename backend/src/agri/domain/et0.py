"""FAO-56 Penman-Monteith reference evapotranspiration (ET0, mm/day), daily time step.

Equations as written in the project's FAO56_ET0_Implementation_Guide (see docs/irrigation_equations.md).
One addition from FAO-56 itself, not in the guide: Rs/Rso is capped at 1.0 (clear-sky limit). This is
why results differ by up to ~0.3 mm/day from the repository's older `custom_et0_mm` column on very clear days.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

G_SC = 0.0820            # solar constant, MJ m-2 min-1
SIGMA = 4.903e-9         # Stefan-Boltzmann, MJ K-4 m-2 day-1
ALBEDO = 0.23            # grass reference crop


@dataclass(frozen=True)
class DailyWeather:
    tmax: float                  # degC
    tmin: float                  # degC
    wind: float                  # m/s at `wind_height_m`
    rs: float                    # incoming solar radiation, MJ m-2 day-1
    rh_max: float | None = None  # %
    rh_min: float | None = None  # %
    rh_mean: float | None = None # %
    precip: float = 0.0          # mm
    wind_height_m: float = 10.0  # Open-Meteo reports wind at 10 m


@dataclass(frozen=True)
class Et0Result:
    et0: float
    rn: float
    ra: float
    rso: float
    es: float
    ea: float
    delta: float
    gamma: float
    u2: float


def sat_vp(t: float) -> float:
    """e0(T), kPa."""
    return 0.6108 * math.exp(17.27 * t / (t + 237.3))


def slope_svp(t: float) -> float:
    """Delta, kPa/degC."""
    return 4098.0 * sat_vp(t) / (t + 237.3) ** 2


def pressure(z: float) -> float:
    """Atmospheric pressure at elevation z (m), kPa."""
    return 101.3 * ((293.0 - 0.0065 * z) / 293.0) ** 5.26


def psychrometric(z: float) -> float:
    return 0.000665 * pressure(z)


def wind_2m(uz: float, z: float = 10.0) -> float:
    return uz * 4.87 / math.log(67.8 * z - 5.42)


def extraterrestrial(lat_deg: float, doy: int) -> float:
    phi = math.radians(lat_deg)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * doy / 365.0)
    delta = 0.409 * math.sin(2.0 * math.pi * doy / 365.0 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    return (24 * 60 / math.pi) * G_SC * dr * (ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws))


def actual_vp(w: DailyWeather) -> float:
    e_tmax, e_tmin = sat_vp(w.tmax), sat_vp(w.tmin)
    if w.rh_max is not None and w.rh_min is not None:
        return (e_tmin * w.rh_max / 100.0 + e_tmax * w.rh_min / 100.0) / 2.0
    if w.rh_mean is not None:
        return w.rh_mean / 100.0 * (e_tmax + e_tmin) / 2.0
    raise ValueError("need rh_max and rh_min, or rh_mean")


def et0(w: DailyWeather, lat_deg: float, elevation_m: float, doy: int) -> Et0Result:
    tmean = (w.tmax + w.tmin) / 2.0
    es = (sat_vp(w.tmax) + sat_vp(w.tmin)) / 2.0
    ea = actual_vp(w)
    delta = slope_svp(tmean)
    gamma = psychrometric(elevation_m)
    u2 = wind_2m(w.wind, w.wind_height_m)

    ra = extraterrestrial(lat_deg, doy)
    rso = (0.75 + 2e-5 * elevation_m) * ra
    rns = (1.0 - ALBEDO) * w.rs
    ratio = min(w.rs / rso, 1.0) if rso > 0 else 1.0
    rnl = SIGMA * (((w.tmax + 273.16) ** 4 + (w.tmin + 273.16) ** 4) / 2.0) * (0.34 - 0.14 * math.sqrt(max(ea, 0.0))) * (1.35 * ratio - 0.35)
    rn = rns - rnl
    g = 0.0  # daily soil heat flux

    num = 0.408 * delta * (rn - g) + gamma * (900.0 / (tmean + 273.0)) * u2 * (es - ea)
    den = delta + gamma * (1.0 + 0.34 * u2)
    return Et0Result(et0=max(num / den, 0.0), rn=rn, ra=ra, rso=rso, es=es, ea=ea, delta=delta, gamma=gamma, u2=u2)
